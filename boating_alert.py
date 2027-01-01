#!/usr/bin/env python3
"""Adelaide boating opportunity alerts (not a safety clearance).
Personal, non-commercial Open-Meteo forecast prototype for a 5.2 m trailer powerboat.
Python 3.11+; standard library only. See README before use.
"""
import datetime as dt
import json
import os
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

LOCAL = ZoneInfo('Australia/Adelaide')
# Sourced ramp positions; API selects nearest sea grid cell, not the launch ramp itself.
SITES = [
    ('O\'Sullivan Beach', -35.119313, 138.467277),
    ('West Beach (Adelaide Shores)', -34.958308, 138.504454),
    ('Wirrina Cove', -35.50015, 138.24335),
]
# Conservative COMFORT SCREEN only. No automated marine warnings, tide or ramp check.
MAX_WIND_KN = 12.0
MAX_GUST_KN = 15.0
MAX_WAVE_M = 0.9
MAX_RAIN_MM_H = 0.1
MIN_HOURS = 4
START_HOUR = 6
END_HOUR = 16  # window must finish by 16:00

def request_json(url, params):
    req = Request(url + '?' + urlencode(params), headers={'User-Agent': 'PersonalAdelaideBoatingAlert/1.0'})
    with urlopen(req, timeout=30) as response:
        return json.load(response)

def get_hourly(lat, lon):
    common = dict(latitude=lat, longitude=lon, timezone='Australia/Adelaide', forecast_days=6)
    weather = request_json('https://api.open-meteo.com/v1/forecast', dict(
        common, wind_speed_unit='kn', hourly='wind_speed_10m,wind_gusts_10m,precipitation,weather_code'))['hourly']
    marine = request_json('https://marine-api.open-meteo.com/v1/marine', dict(
        common, cell_selection='sea', hourly='wave_height'))['hourly']
    waves = dict(zip(marine['time'], marine['wave_height']))
    rows = []
    for i, stamp in enumerate(weather['time']):
        rows.append(dict(time=stamp, wind=weather['wind_speed_10m'][i],
                         gust=weather['wind_gusts_10m'][i], rain=weather['precipitation'][i],
                         code=weather['weather_code'][i], wave=waves.get(stamp)))
    return rows

def qualifies(row):
    if any(row.get(k) is None for k in ('wind', 'gust', 'rain', 'code', 'wave')):
        return False
    # Exclude fog, drizzle/rain/snow, showers and thunderstorms by WMO code.
    code = int(row['code'])
    return (code not in (45, 48) and code < 50 and
            row['wind'] <= MAX_WIND_KN and row['gust'] <= MAX_GUST_KN and
            row['wave'] <= MAX_WAVE_M and row['rain'] <= MAX_RAIN_MM_H)

def windows(rows, target_date):
    """Return four-or-more consecutive hourly forecast points on target date."""
    candidates = []
    for row in rows:
        when = dt.datetime.fromisoformat(row['time'])
        if when.date() == target_date and START_HOUR <= when.hour < END_HOUR and qualifies(row):
            candidates.append((when, row))
    groups = []
    group = []
    for when, row in candidates:
        if group and when - group[-1][0] != dt.timedelta(hours=1):
            if len(group) >= MIN_HOURS:
                groups.append(group)
            group = []
        group.append((when, row))
    if len(group) >= MIN_HOURS:
        groups.append(group)
    return groups

def notification(site, group):
    start = group[0][0].strftime('%a %d %b, %I:%M %p')
    end = (group[-1][0] + dt.timedelta(hours=1)).strftime('%I:%M %p')
    peak_wind = max(row['wind'] for _, row in group)
    peak_gust = max(row['gust'] for _, row in group)
    peak_wave = max(row['wave'] for _, row in group)
    return (f'{site}: possible calmer boating window {start} to {end} Adelaide time. '
            f'Model max wind {peak_wind:.0f} kn, gust {peak_gust:.0f} kn, '
            f'combined waves {peak_wave:.1f} m. PRELIMINARY ONLY: check BOM marine warnings, '
            'seas/swell, tides, ramp and return forecast before deciding. Not a safe-to-go approval.')

def publish(topic, message):
    if not topic or '/' in topic or len(topic) > 64:
        raise ValueError('Invalid NTFY_TOPIC; enter only your ntfy topic name')
    req = Request('https://ntfy.sh/' + topic, data=message.encode('utf-8'), method='POST',
                  headers={'Title': 'Adelaide Boating Alert', 'Priority': 'default',
                           'Content-Type': 'text/plain; charset=utf-8'})
    with urlopen(req, timeout=30) as response:
        response.read()

def main():
    target = dt.datetime.now(LOCAL).date() + dt.timedelta(days=3)
    topic = os.getenv('NTFY_TOPIC', '')
    if not topic:
        print('NTFY_TOPIC secret is missing; alerts cannot be sent', file=sys.stderr)
        return 2
    errors = 0
    for name, lat, lon in SITES:
        try:
            rows = get_hourly(lat, lon)
            if not any(row['wave'] is not None for row in rows if row['time'].startswith(target.isoformat())):
                print(f'{name}: no marine wave data for {target}; no alert')
                continue
            matches = windows(rows, target)
            if not matches:
                print(f'{name}: no qualifying 4-hour window on {target}')
                continue
            best = max(matches, key=lambda g: (len(g), -max(r['wave'] for _, r in g), -max(r['wind'] for _, r in g)))
            msg = notification(name, best)
            publish(topic, msg)
            print('Sent boating opportunity alert: ' + msg)
        except Exception as exc:
            errors += 1
            print(f'{name}: forecast or notification error: {exc}', file=sys.stderr)
    return 1 if errors else 0

if __name__ == '__main__':
    raise SystemExit(main())
