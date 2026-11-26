---
name: Meter OCR
description: A nocturnal meter dashboard with Peaches-inspired contour lines, monospaced wayfinding, an electric orange signal, and seven-segment readings.
colors:
  paper: "#0b0b0d"
  ink: "#f4f0e9"
  muted: "#aaa6a0"
  surface: "#151518"
  rule: "#39383b"
  orange: "#ff6b16"
  orange-ink: "#17100b"
  amber: "#ffb36f"
typography:
  body:
    fontFamily: "ui-monospace, 'Cascadia Mono', 'SFMono-Regular', Consolas, monospace"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.45
  display:
    fontFamily: "ui-monospace, 'Cascadia Mono', 'SFMono-Regular', Consolas, monospace"
    fontWeight: 560
    letterSpacing: "-0.09em"
  technical:
    fontFamily: "ui-monospace, 'Cascadia Mono', 'SFMono-Regular', Consolas, monospace"
    fontSize: "0.77rem"
rounded:
  controls: "2px"
spacing:
  gutter: "clamp(1.05rem, 3.7vw, 4rem)"
  block: "clamp(1.6rem, 3.5vw, 3.6rem)"
components:
  action:
    minHeight: "44px"
    border: "1px solid {colors.rule}"
  hero-field:
    backgroundColor: "{colors.surface}"
  overlay:
    color: "{colors.orange}"
---

# Meter OCR design system

The visual system takes Peaches' dark contour-line canvas, orange focal interaction, and crisp monospaced microtype as cues for a meter dashboard. Type carries the visual identity: uppercase mono display headings, widely tracked labels, and the existing seven-segment energy numerals.

## Palette

The web app uses near-black `#0b0b0d`, warm white `#f4f0e9`, muted `#aaa6a0`, raised charcoal `#151518`, and rule `#39383b`. Electric orange `#ff6b16` marks the primary action and selected image treatment; softer amber `#ffb36f` marks suggested digit zones on photographs. Thin contour lines give depth to the canvas without competing with meter information.

The setup page carries the same paper, ink, violet, and deep tones in a self-contained stylesheet because it is served directly by the device. Its digit-box and anchor drawing tools remain amber and cyan so they are easy to distinguish over camera images.

## Type and number display

The interface uses `ui-monospace, 'Cascadia Mono', 'SFMono-Regular', Consolas, monospace` throughout, giving the dashboard Peaches' precise, technical lettering without remote font requests. Display headings are uppercase and heavy; labels are small and tracked. Device IDs, measurements, and timestamps stay legible at compact sizes. Consumption readings continue to use the authored seven-segment SVG component, with units set in text.

## Layout

- The index opens on a dark contour-line canvas with a bold instrument headline and an image that can be revealed through selectable treatments. The fleet register sits directly below and spans a wide desktop canvas.
- Device pages place the consumption instrument beside the usage history at desktop widths; the sections stack on narrow screens.
- Suggested zones pair the camera image with a review and action panel, then place editable digit labels below.
- The on-device setup page uses a high-contrast calibration masthead, image drawing surface, configuration fields, and last-reading crops in one scrollable workflow.
- Outer gutters and display sizes scale fluidly. At mobile widths, content becomes one column, rows simplify, and controls retain at least 44px touch height.

## Interaction and accessibility

Preserve all existing routes, polling, controls, API behavior, and setup drawing interactions. Use visible keyboard focus, descriptive labels, text alongside status marks, and reduced-motion support. Keep text and controls legible against the dark canvas. Hero-image zoom is user controlled. Zone overlays use amber; cyan only marks the setup-page anchor.

The index hero draws a quiet instrument trace once on entry. Visitors can switch its image treatment between Lines, Dots, Grid, and Image, or magnify the meter face. Reduced motion shows the completed trace immediately; nothing animates continuously or delays access to readings.

## Image provenance

server/frontend/public/meter-study.png is an original AI-generated instrument study created for this project with OpenAI image generation on 2026-11-25. It contains no third-party image or logo.
