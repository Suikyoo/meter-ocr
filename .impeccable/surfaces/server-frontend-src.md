---
version: 1
slug: "server-frontend-src"
primary_target: "server/frontend/src"
related_targets: ["firmware/main/setup.html"]
---

# Meters webapp and device setup page: surface brief

Scope: device list (`#/`), device page with Usage and Suggested zones tabs (`#/device/<id>`) in server/frontend/src, plus the device's own setup page `firmware/main/setup.html` so the two read as one product.
Visitor mode: Operate. Regular consumers check usage and whether a meter is online, in short glances on a phone. Setup page: an installer draws boxes and checks the model's per-digit values.
Task: find the current total and trend within seconds; see online state; switch period; step through time windows; see suggested zones and read per-digit values while setting up.
Constraints: no brand binding; free hand on layout; phone width first; WCAG AA in both themes; no web fonts (the setup page runs on a LAN device); behaviour of data, routes and API unchanged.
Replaces the printed-plate direction (user request: complete change; pain: bookish, hard to read at a glance, pages disconnected).

## Direction contract

THESIS: The app wears the display it reads. Every figure is set in lit seven-segment digits over ghost segments on LCD glass; it refuses the rounded-card energy dashboard.
OWN-WORLD: Daylight is reflective grey-green glass (#c6d2ad) with near-black segment ink (#1b2316) and ghost segments (#b3c099). Night is a backlit pane (#131c14) with pale lime segments (#d6e8a8). A dark bezel strip holds the name, status and tab keys. Period and window controls are physical keys. One amber (#ffcf2e) marks zone boxes on photos only. System sans for text, authored SVG segments for numbers, no glow, no shadows beyond a soft key lift.
STORY: The visitor sees the total as the meter itself would show it, reads ONLINE or OFFLINE as an annunciator with its word, presses a key to change period, and trusts it because it looks like the device on the wall.
FIRST VIEWPORT: Bezel head with back key, device name and status annunciator, then a row of two tab keys. On the glass, the period total in 7-segment digits at near full width with unlit ghost cells to its left, the unit and "used today" beneath. Five period keys in one row, window arrows around the date, then the bar chart in segment ink.
FORM: LCD Glass, position 1 of the ordered list (model-pick), seed key 8a683b7d.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
