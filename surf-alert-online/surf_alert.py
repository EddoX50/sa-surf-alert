#!/usr/bin/env python3
"""Personal SA surf opportunity watcher. Python 3.9+, standard library only.
Uses Open-Meteo non-commercial APIs; ntfy push optional. Model wave heights
are NOT breaking surf heights. Edit locations/thresholds after calibration.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import urlencode
from urllib.request import Request, urlopen

TZ = ZoneInfo("Australia/Adelaide")
# Approximate offshore sampling locations, NOT surveyed break coordinates.
SPOTS = [
    dict(name='Mid Coast (Seaford)', lat=-35.18, lon=138.46, wind=(45, 145), swell=(235, 290), priority=0),
    dict(name='Goolwa-Middleton', lat=-35.52, lon=138.72, wind=(315, 60), swell=(165, 225), priority=1),
]
STATE = Path(__file__).with_name('surf_alert_state.json')

def get_json(base, params):
    req = Request(base + '?' + urlencode(params), headers={'User-Agent':'PersonalSurfAlert/0.1'})
    with urlopen(req, timeout=25) as r:
        return json.load(r)

def in_sector(angle, bounds):
    if angle is None: return False
    low, high = bounds
    return low <= angle <= high if low <= high else angle >= low or angle <= high

def fetch(spot):
    common = dict(latitude=spot['lat'], longitude=spot['lon'], timezone='Australia/Adelaide', forecast_days=5)
    marine = get_json('https://marine-api.open-meteo.com/v1/marine',
                      dict(common, hourly='swell_wave_height,swell_wave_direction,swell_wave_period,wave_height'))['hourly']
    weather = get_json('https://api.open-meteo.com/v1/forecast',
                       dict(common, hourly='wind_speed_10m,wind_direction_10m'))['hourly']
    wind = {t: (weather['wind_speed_10m'][i], weather['wind_direction_10m'][i]) for i,t in enumerate(weather['time'])}
    return marine, wind

def evaluate(spot, marine, wind, now):
    matches=[]
    for i,t in enumerate(marine['time']):
        when=dt.datetime.fromisoformat(t).replace(tzinfo=TZ)
        hours=(when-now).total_seconds()/3600
        if not 48 <= hours <= 84 or not 5 <= when.hour <= 13: continue
        speed, direction=wind.get(t,(None,None))
        swell=marine['swell_wave_height'][i]
        period=marine['swell_wave_period'][i]
        swell_dir=marine['swell_wave_direction'][i]
        if any(x is None for x in (speed,direction,swell,period,swell_dir)): continue
        # Offshore swell height is a proxy only, not a predicted 1-3 ft breaking wave.
        if (speed <= 15 and period >= 10 and 0.3 <= swell <= 1.8
            and in_sector(direction,spot['wind']) and in_sector(swell_dir,spot['swell'])):
            matches.append(dict(time=t, speed=speed, wind_dir=direction, swell=swell,
                                swell_dir=swell_dir, period=period))
    return matches

def notify(topic, text):
    req=Request('https://ntfy.sh/'+topic, data=text.encode('utf-8'), method='POST',
                headers={'Title':'SA surf opportunity','Content-Type':'text/plain; charset=utf-8'})
    with urlopen(req,timeout=25) as r: r.read()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--notify',action='store_true',help='send ntfy push if NTFY_TOPIC is set')
    args=ap.parse_args()
    now=dt.datetime.now(TZ)
    previous=json.loads(STATE.read_text()) if STATE.exists() else {}
    for spot in SPOTS:
        try:
            marine,wind=fetch(spot)
            matches=evaluate(spot,marine,wind,now)
            if not matches:
                print(spot['name']+': no qualifying model windows')
                continue
            first=matches[0]
            day=first['time'][:10]
            key=spot['name']+'|'+day
            msg=(f"{spot['name']}: possible clean surf {day}, around {first['time'][11:16]} local time. "
                 f"Model swell {first['swell']:.1f} m from {first['swell_dir']:.0f} deg / "
                 f"{first['period']:.0f}s; wind {first['speed']:.0f} km/h from {first['wind_dir']:.0f} deg. "
                 'Offshore swell is NOT breaking-wave height; check local reports before travelling.')
            print(msg)
            if args.notify and os.getenv('NTFY_TOPIC') and key not in previous:
                notify(os.environ['NTFY_TOPIC'],msg)
                previous[key]=now.isoformat()
        except Exception as exc:
            print(f"{spot['name']}: data unavailable ({exc})")
    if args.notify and os.getenv('NTFY_TOPIC'):
        STATE.write_text(json.dumps(previous,indent=2))

if __name__=='__main__': main()
