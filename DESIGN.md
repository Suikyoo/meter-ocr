---
name: Meter OCR
description: A digital meter interface with a phosphor green display, ordered-dither imagery, and authentic seven-segment readings.
colors:
  canvas: "oklch(14% .025 152)"
  glass: "oklch(20% .032 151)"
  ink: "oklch(88% .14 145)"
  muted: "oklch(69% .075 150)"
  rule: "oklch(36% .045 151)"
  phosphor: "oklch(83% .19 144)"
  phosphor-ink: "oklch(18% .04 151)"
  ghost: "oklch(31% .04 151)"
  zone: "oklch(86% .16 116)"
  anchor: "oklch(82% .12 205)"
typography:
  body:
    fontFamily: "system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  display:
    fontFamily: "system-ui, sans-serif"
    fontWeight: 760
    letterSpacing: "-0.085em"
  technical:
    fontFamily: "ui-monospace, 'Cascadia Mono', Consolas, monospace"
    fontSize: "0.77rem"
rounded:
  controls: "4px"
spacing:
  gutter: "clamp(1rem, 3.8vw, 3.8rem)"
  block: "clamp(1.7rem, 3.5vw, 3.5rem)"
components:
  action:
    minHeight: "44px"
    border: "1px solid {colors.rule}"
  meter-glass:
    backgroundColor: "{colors.glass}"
  digit-overlay:
    color: "{colors.zone}"
---

# Meter OCR design system

Meter OCR borrows its visual language from the digital meter itself: dark LCD glass, illuminated phosphor numerals, a fine pixel pitch, and measurements arranged like an instrument face. Ordered dithering turns the meter study into a monochrome signal image. The result stays readable as a utility dashboard and visually separate from general purpose analytics products.

## Color

The interface uses deep green-black `oklch(14% .025 152)` for the cabinet canvas and `oklch(20% .032 151)` for raised glass surfaces. Warm phosphor green `oklch(88% .14 145)` carries primary text; brighter signal green `oklch(83% .19 144)` highlights readings, selected controls, and the dither image. Muted green `oklch(69% .075 150)` and dim segment green `oklch(31% .04 151)` handle secondary information and unlit display cells. The palette is authored in OKLCH for consistent perceptual spacing.

Suggested digit boxes use readable yellow-green `oklch(86% .16 116)`; the setup anchor uses cyan `oklch(82% .12 205)` so the two drawing tools stay distinct over camera photos.

## Type and number display

Interface copy and headings use the system sans stack `system-ui, sans-serif`, with a confident, broad headline treatment. Technical IDs, timestamps, and compact controls use `ui-monospace, 'Cascadia Mono', Consolas, monospace`. Only meter values use the authored seven-segment SVG component. This separation makes the interface approachable while keeping the reading unmistakably digital. The device setup page follows the same type roles and needs no network fonts.

## Layout and image treatment

- The index pairs a short, large meter headline with an instrument image rendered as ordered one-bit phosphor dither. The fleet register begins directly below it.
- Dither threshold is user-adjustable. Four-tone halftone and a green-toned photo view are available as alternate image modes; zoom is user-controlled.
- Device pages pair the seven-segment consumption instrument with usage history on wide screens and stack the sections on narrow screens.
- Suggested zones pair the camera image with review actions and editable digit labels.
- The on-device setup page is self-contained, with the same dark green glass, phosphor focus color, and responsive calibration controls.

## Interaction and accessibility

Preserve existing routes, polling, controls, API behavior, and setup drawing interactions. Keep keyboard focus visible, labels descriptive, statuses readable as text and shape, and contrast at WCAG AA. Respect reduced motion. The image canvas is decorative and receives an accessible description; all rendering modes remain user-selectable. The app defaults to dark meter glass in every environment.

## Image provenance

`server/frontend/public/meter-study.png` is an original AI-generated instrument study created for this project with OpenAI image generation on 2026-11-25. It contains no third-party image or logo.
