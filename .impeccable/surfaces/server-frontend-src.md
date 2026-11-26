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
Constraints: no brand binding; free hand on layout; phone width first; dark phosphor palette with WCAG AA contrast; no web fonts (the setup page runs on a LAN device); behaviour of data, routes and API unchanged.
Replaces the printed-plate direction (user request: complete change; pain: bookish, hard to read at a glance, pages disconnected).

## Direction contract

THESIS: The interface acts like a digital electricity meter: the live image becomes a green ordered-dither signal, and consumption remains in lit seven-segment digits.
OWN-WORLD: Deep green-black cabinet surfaces use OKLCH canvas `oklch(14% .025 152)`, raised glass `oklch(20% .032 151)`, phosphor foreground `oklch(88% .14 145)`, and signal `oklch(83% .19 144)`. All interface text uses the locally bundled VT323 terminal face, including body copy; readings use the authored seven-segment display. Meter artwork is rendered only as one-bit Bayer dither, animated through four matrix phases every 260 ms. Dot pitch is subtle and confined to the cabinet surface. Amber marks suggested digit zones; cyan identifies the setup anchor. The visual language must stand apart from general energy-analysis dashboards through its meter-specific image, segment numerals, and panel framing.
STORY: The visitor recognizes an instrument before reading the device register, then scans status and consumption directly from real meters. Each screen feels like a calibrated meter face, not a generic analytics template.
FIRST VIEWPORT: Bezel masthead; oversized retro terminal headline beside the animated dithered instrument study. Keep the hero free of explanatory helper text; zoom inspects the face. The device register follows immediately. Device details keep the seven-segment total prominent beside usage history.
FORM: Digital Meter / Phosphor Dither, requested by the user on 2026-11-26.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
