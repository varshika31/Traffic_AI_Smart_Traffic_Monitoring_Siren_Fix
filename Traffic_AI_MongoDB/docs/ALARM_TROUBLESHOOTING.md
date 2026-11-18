# High-risk siren: setup and troubleshooting

## Enable and test sound
1. Open the dashboard using the same computer that runs the browser.
2. Start the Flask application and MongoDB.
3. Open the dashboard in the latest Chrome or Edge.
4. Click **Enable & test siren** once. This click grants the browser permission to start Web Audio and plays a short confirmation tone.
5. Keep the dashboard tab open. The page checks the alerts API every five seconds.

## Alert behaviour
- LOW: no sound.
- MEDIUM: visual warning only.
- HIGH: one short warning tone for a newly created alert.
- CRITICAL: repeating siren while the alert is New; acknowledging or muting stops the sound.
- Muting affects sound only; visual warnings and stored alerts remain.

## If there is still no sound
- Check the browser tab is not muted (right-click the tab and choose Unmute site).
- Check Windows volume mixer and the selected output device.
- Allow sound for the dashboard site in browser site settings.
- Click **Enable & test siren** again after changing permissions.
- Open Developer Tools (F12) → Console and look for `Web Audio`, `AudioContext`, or `/api/alerts` errors.
- If `/api/alerts` returns 401/503, fix API-key/local-access or MongoDB availability first; the browser cannot sound an alert it cannot retrieve.
- Hard refresh with Ctrl+F5 after replacing project files so the updated JavaScript is loaded.

The siren is an operator warning for a traffic-risk assessment. It does not confirm that a collision occurred.
