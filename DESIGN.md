---
name: Meter OCR
description: An LCD glass display. Every figure is lit seven-segment digits over ghost segments, framed by a dark bezel with physical keys.
colors:
  glass: "#c6d2ad"
  segment-ink: "#1b2316"
  ghost-segment: "#b3c099"
  ink-soft: "#3b4630"
  rule: "#a3b189"
  bezel: "#262d21"
  bezel-ink: "#e8efd8"
  key: "#38412f"
  key-edge: "#1a2016"
  zone-amber: "#ffcf2e"
  anchor-cyan: "#4fd1ff"
typography:
  body:
    fontFamily: "system-ui, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.45
  title:
    fontFamily: "system-ui, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 700
    lineHeight: 1.2
  row-title:
    fontFamily: "system-ui, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 700
  unit:
    fontFamily: "system-ui, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 700
  label:
    fontFamily: "system-ui, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 700
    letterSpacing: "0.06em"
rounded:
  key: "4px"
spacing:
  xs: "6px"
  sm: "12px"
  md: "20px"
  lg: "28px"
components:
  key:
    backgroundColor: "{colors.key}"
    textColor: "{colors.bezel-ink}"
    rounded: "{rounded.key}"
    height: "44px"
  key-pressed:
    backgroundColor: "{colors.glass}"
    textColor: "{colors.segment-ink}"
    rounded: "{rounded.key}"
  bezel:
    backgroundColor: "{colors.bezel}"
    textColor: "{colors.bezel-ink}"
    padding: "10px 20px"
  notice:
    backgroundColor: "{colors.segment-ink}"
    textColor: "{colors.glass}"
    padding: "14px 16px"
  photo-plate:
    backgroundColor: "{colors.bezel}"
    padding: "6px"
---

# Design System: Meter OCR

Scope: the meter web app in `server/frontend/src` (device list, device page with Usage and Suggested zones tabs) and the device's own setup page `firmware/main/setup.html`, which share one palette and one segment drawing. Mode: Operate. Source of truth for tokens: the frontmatter above and `server/frontend/src/app.css`; extensions in `.impeccable/design.json`.

## Overview

**Creative North Star: "LCD Glass"**

The app wears the display it reads. Daylight is reflective grey-green glass with near-black segment ink; night is a backlit pane with pale lime segments. A dark bezel strip frames the glass and holds the device name, the status and the section keys. Numbers are authored SVG seven-segment digits with unlit ghost segments showing, so a reading looks like the meter on the wall. Everything else is system sans text.

The system is flat and quiet. There are no cards, no rounded dashboard tiles, no glow and no gradients. Controls are small physical keys on the bezel or glass. Density is phone-first: a 640px column, 44px minimum touch targets, one hero figure per screen.

**Key Characteristics:**
- Figures are segments, text is system sans; no web fonts anywhere (the setup page runs on a LAN device).
- Two inks on one glass: segment ink for content, soft ink for secondary text.
- Bezel strip plus keys give the only raised surfaces.
- Status is an annunciator with its word, never color alone.
- Light and dark themes are both first-class and follow `prefers-color-scheme`.

## Colors

A single green-grey LCD family, inverted for night. Amber and cyan exist only as overlay marks on photos or the setup canvas.

### Primary
- **Segment Ink** (#1b2316 light; #d6e8a8 dark): all lit segments, body text, chart bars, the focus ring, rules under section heads, and the fill of banners and notices.

### Secondary
- **Zone Amber** (#ffcf2e, both themes): digit-box outlines and numbered badges on meter photos, always paired with a black 3px casing line. Photos only.
- **Anchor Cyan** (#4fd1ff, setup page only): the anchor box drawn on the setup canvas, to tell it from digit boxes.

### Neutral
- **Glass** (#c6d2ad light; #131c14 dark): page ground; also the text color on segment-ink fills.
- **Ghost Segment** (#b3c099; #1f2c20): unlit segments, skeleton blocks, photo placeholder ground.
- **Soft Ink** (#3b4630; #9db287): secondary text, axis labels, captions, ages.
- **Rule** (#a3b189; #2b3a2c): hairlines between rows, chart grid.
- **Bezel** (#262d21; #090e0a): sticky header, tab strip, photo frame, page overscroll.
- **Bezel Ink** (#e8efd8; #d6e8a8): text and icons on the bezel and on keys. **Bezel Soft** (#b4c09c; #8ea37a) is declared but unused in components.
- **Key** (#38412f; #1b271c) with **Key Edge** (#1a2016; #040704) for its lift shadow. Key outline line is #1a2016 light, #5d7a60 dark.

### Named Rules
**The Two-Inks Rule.** Content is segment ink on glass, supporting text is soft ink. A third text color is a defect.
**The Overlay-Only Accent Rule.** Amber marks boxes on photos and cyan marks the anchor on the setup canvas. They never appear on the glass, in chrome, or as status colors.
**The Inversion Rule.** Night swaps glass and segment, it does not add colors. Pressed keys and tab selection use glass-on-ink pairing (`on-bg` / `on-ink`) in both themes.

## Typography

**Display Font:** none; numbers are drawn as SVG segments (see Segments).
**Body Font:** system-ui, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif. No web fonts, no `@font-face`, no CDN.

**Character:** plain, bold and legible; the segments carry the personality, the text stays out of the way. All text uses tabular figures (`font-variant-numeric: tabular-nums`).

### Hierarchy
- **Title** (700, 1.25rem): device name in the bezel, setup page heading.
- **Unit** (700, 1.5rem): unit beneath the hero reading.
- **Row title** (700, 1.125rem): device name in list rows, notice headings.
- **Body** (400 and 700, 0.9375rem to 1.0625rem): captions, ages, section heads (700, 0.9375rem), period label.
- **Key label** (700, 0.8125rem to 0.9375rem): keys and actions.
- **Annunciator label** (700, 0.75rem, 0.06em, uppercase): ONLINE / OFFLINE / UNKNOWN.

### Named Rules
**The Segments-For-Numbers Rule.** A reading, total, confidence or zone index is drawn with the Segments component, never typed in sans. Units and symbols (kWh, %) stay text.

## Layout

One centered column, `main` max-width 640px with 20px side padding; the bezel and tab strip bleed full width and align their content to the same 600px column. Setup page main is 760px with 16px padding. Vertical rhythm steps 6, 12, 14, 18, 22, 28px. Device rows are 84px minimum, a grid of name on the left and a 150px segment reading on the right, separated by 1px rules. The five period keys are an equal five-column grid; the window control is a 56px / 1fr / 56px grid. Tabs are sticky under the bezel (top 64px). The first viewport on the device page is bezel, tabs, hero segments with ghost cells, unit, period keys, window, chart.

## Elevation & Depth

Flat tonal layering. Depth is the bezel being darker than the glass, plus one soft key lift. No glow, no drop shadows on content.

### Shadow Vocabulary
- **Key lift** (`box-shadow: 0 2px 3px var(--key-edge)`): resting keys, tabs and setup buttons.
- **Key pressed** (`box-shadow: inset 0 2px 3px rgba(0,0,0,0.35)`): the chosen period, active tab, active setup tool. Active press removes the shadow and moves 1px down (disabled under reduced motion).

### Named Rules
**The Key-Only Shadow Rule.** Only keys cast a shadow; panels, notices and rows stay flat.

## Shapes

Square by default. Keys use a 4px radius; inputs on the setup page 4px. Segments are skewed (-4deg) hexagonal polygons. Status marks are squares or circles. Notices, banners and the photo plate are sharp rectangles. Chart bars have square ends, max 28px thick. Section heads use a 2px segment-ink underline and the chart top a 2px rule.

## Components

### Bezel
Sticky dark strip, bezel ground, bezel ink text: back key (44px), device name (ellipsized), status annunciator, and below it the section tab keys. The photo plate reuses it as a 6px frame around meter photos.

### Keys
Period, window, action and tab keys are physical: key ground, 1px key line, 4px radius, 44px minimum height, bold 0.8125rem label, key lift shadow. Hover darkens to bezel. The selected one is pressed in and lit (glass ground, ink text, inset shadow, 2px ink inner outline on period keys). Disabled drops to 0.4 opacity with no shadow. Focus ring is 3px, ink on glass and bezel ink on the bezel.

### Segments
Seven-segment SVG digits with optional decimal point, 62-unit cells, lit segments in segment ink over ghost segments. `cells` pads leading unlit cells so the display keeps its width. Carries `role="img"` with the value as label.

### Annunciator (status mark)
Always with its word. Lit filled square: online. Hollow square (2px inset outline): offline. Hollow round: unknown. In the compact list form the word is visually hidden but kept for screen readers.

### Loading state
Dashes in the segments (`------` or `-----`) with `role="status"` and a Loading label, plus ghost-colored skeleton blocks pulsing between 1 and 0.5 opacity over 1.4s (static under reduced motion).

### Notice and banner
Inverted block: segment-ink fill, glass text, bold. Used for reset note, empty states and the error banner (whose retry is an outlined 44px button).

### Zone overlay
The meter photo inside the bezel plate. Each box is an amber 2px outline over a black 3px casing, non-scaling stroke, with a square amber badge in ink numerals. Zone list rows: segment index, dimensions in soft ink, confidence in small segments plus `%`. Setup page canvas uses the same amber for digit boxes and cyan for the anchor.

### Bar chart
Chart.js bars in segment ink, square ends, no animation, segment-ink x baseline, rule-colored y grid, soft ink ticks, top 2px segment-ink border and 1px rule bottom.

### Setup form
Inputs and selects: 44px, 2px segment-ink border, transparent ground. Save is an ink-filled key. Per-digit crops show a segment preview above a pixelated crop.

## Do's and Don'ts

### Do:
- **Do** draw every reading with Segments over ghost segments, and keep a visible unlit state for missing data (dashes).
- **Do** pair every status mark with its word.
- **Do** keep touch targets at 44px minimum and the focus ring at 3px.
- **Do** invert via the theme tokens at night rather than introducing new colors.
- **Do** use system fonts only so the setup page works offline on the device.

### Don't:
- **Don't** use amber or cyan on the glass, in chrome or as status colors.
- **Don't** add cards, rounded tiles, gradients, glow or shadows beyond the key lift.
- **Don't** set numbers in sans where a segment display belongs.
- **Don't** add a web font or CDN asset to the app or setup page.
