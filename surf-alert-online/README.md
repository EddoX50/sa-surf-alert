# SA Surf Alert - personal prototype

Checks modelled offshore swell and local winds for the Mid Coast (Seaford) and Goolwa-Middleton, then sends Android push alerts via ntfy. **It is not yet a calibrated 1-3 ft breaking-wave prediction.** Do not use for marine safety decisions.

## Setup (no server needed)

1. Create a free GitHub account and a **public** repository, e.g. `sa-surf-alert` (GitHub Actions standard runners are free for public repositories). Upload `surf_alert.py` and `.github/workflows/surf-alert.yml` keeping the folder structure. A public repository makes the code and coordinates visible; never put personal information or secrets in files.
2. Install **ntfy** on Android from Google Play, allow notifications, and subscribe to a **long, random, unguessable topic** you choose. Topics on the public ntfy service are not private. Never put confidential information in alerts.
3. In the GitHub repository open **Settings > Secrets and variables > Actions > New repository secret**. Name: `NTFY_TOPIC`. Value: the exact topic name from ntfy. Never publish it in source code.
4. In **Actions**, select **SA Surf Alert > Run workflow** to test. Look at run logs for forecasts/errors. A notification is sent only when a qualifying window is found. For an end-to-end notification test, temporarily use ntfy's built-in Send test notification feature on Android.
5. GitHub will attempt to run the workflow daily around 21:23 UTC, which is approximately 07:53 during SA daylight saving or 06:53 during standard time. Scheduled jobs may be delayed or skipped; public repo schedules can be disabled after prolonged inactivity. Check the Actions tab occasionally.

## Important limitations

- The script reads Open-Meteo weather and marine APIs, **not MetEye**. BOM disallows unauthorised scraping. Only add a BOM connector once authorised data access is established.
- The swell-height filter (`0.3-1.8 m` offshore modelled swell) is a *placeholder proxy*, not a 1-3 ft beach-break height. It will require calibration with observed conditions and spot forecasts. Coastal model grid cells can be missing or inaccurate.
- The program looks 48-84 hours ahead (approximately 2-3.5 days), mornings 05:00-13:00 local time, with wind <=15 km/h and swell period >=10 s. Directions and thresholds are editable in `surf_alert.py`.
- As scheduled workflow jobs start with a clean filesystem, `surf_alert_state.json` does **not** persist between scheduled runs. With one scheduled run per day, a day may trigger alerts on successive days. A durable state store and confidence scoring are future improvements.
- The script uses Australia/Adelaide time including daylight saving; the GitHub UTC schedule shifts local run time seasonally.
- Free Open-Meteo APIs are for non-commercial use under their terms. ntfy's public topic should be unguessable and does not provide confidentiality.

Sources: https://open-meteo.com/en/docs ; https://open-meteo.com/en/docs/marine-weather-api ; https://www.bom.gov.au/copyright ; https://docs.ntfy.sh/ ; https://docs.github.com/en/actions
