import { describe, expect, it } from 'vitest'
import { badgeFor, confidenceLabel, statusMessage } from './zones.js'

const image = { width: 800, height: 600 }

describe('confidenceLabel', () => {
  it('rounds to a whole percent', () => {
    expect(confidenceLabel(0.973)).toBe('97%')
    expect(confidenceLabel(1)).toBe('100%')
    expect(confidenceLabel(0.004)).toBe('0%')
  })
  it('shows a dash for missing values', () => {
    expect(confidenceLabel(null)).toBe('—')
  })
})

describe('badgeFor', () => {
  it('sits above the box top-left when there is room', () => {
    const b = badgeFor({ x: 100, y: 200, w: 40, h: 80 }, image)
    expect(b.x).toBe(100)
    expect(b.y).toBe(200 - b.size)
  })
  it('moves inside the box when the box touches the top edge', () => {
    const b = badgeFor({ x: 100, y: 2, w: 40, h: 80 }, image)
    expect(b.y).toBe(2)
  })
  it('clamps to the image horizontally', () => {
    expect(badgeFor({ x: -5, y: 200, w: 40, h: 80 }, image).x).toBe(0)
    const b = badgeFor({ x: 795, y: 200, w: 40, h: 80 }, image)
    expect(b.x + b.size).toBeLessThanOrEqual(image.width)
  })
  it('scales with the image height', () => {
    expect(badgeFor({ x: 0, y: 300, w: 10, h: 10 }, { width: 800, height: 1200 }).size)
      .toBeGreaterThan(badgeFor({ x: 0, y: 300, w: 10, h: 10 }, image).size)
  })
})

describe('statusMessage', () => {
  it('has distinct copy for each status', () => {
    const titles = ['no_image', 'no_model', 'none_found'].map((s) => statusMessage(s).title)
    expect(new Set(titles).size).toBe(3)
    for (const s of ['no_image', 'no_model', 'none_found']) {
      expect(statusMessage(s).body.length).toBeGreaterThan(10)
    }
  })
  it('falls back for an unknown status', () => {
    expect(statusMessage('weird').title).toBeTruthy()
  })
})
