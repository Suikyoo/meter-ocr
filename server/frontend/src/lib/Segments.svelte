<script>
  // Seven-segment digits drawn as SVG: lit segments over unlit ghost segments, like the meter's own LCD.
  // `text` may hold digits, one '.', ',' (ignored) and '-'. Anything else is left blank.
  let { text, cells = 0, label = null } = $props()

  const T = 8
  const H = (x, y, l) => `${x},${y} ${x + T / 2},${y - T / 2} ${x + l - T / 2},${y - T / 2} ${x + l},${y} ${x + l - T / 2},${y + T / 2} ${x + T / 2},${y + T / 2}`
  const V = (x, y, l) => `${x},${y} ${x + T / 2},${y + T / 2} ${x + T / 2},${y + l - T / 2} ${x},${y + l} ${x - T / 2},${y + l - T / 2} ${x - T / 2},${y + T / 2}`
  const XL = 6, XR = 46, YT = 6, YM = 46, YB = 86, RUN = XR - XL - 6, RISE = YM - YT - 6
  const SHAPES = {
    a: H(XL + 3, YT, RUN), b: V(XR, YT + 3, RISE), c: V(XR, YM + 3, RISE), d: H(XL + 3, YB, RUN),
    e: V(XL, YM + 3, RISE), f: V(XL, YT + 3, RISE), g: H(XL + 3, YM, RUN),
  }
  const LIT = {
    '0': 'abcdef', '1': 'bc', '2': 'abdeg', '3': 'abcdg', '4': 'bcfg',
    '5': 'acdfg', '6': 'acdefg', '7': 'abc', '8': 'abcdefg', '9': 'abcdfg', '-': 'g', ' ': '',
  }
  const CELL = 62

  // Each cell is one digit plus an optional decimal point after it.
  const digits = $derived.by(() => {
    const out = []
    for (const ch of String(text).replace(/,/g, '')) {
      if (ch === '.') {
        if (out.length) out[out.length - 1].dp = true
      } else if (ch in LIT) out.push({ ch, dp: false })
    }
    const pad = Math.max(0, cells - out.length)
    return [...Array.from({ length: pad }, () => ({ ch: ' ', dp: false })), ...out]
  })
  const width = $derived(digits.length * CELL)
</script>

<svg class="segments" viewBox="0 0 {width} 92" role="img" aria-label={label ?? String(text)}
     style="aspect-ratio: {width} / 92">
  {#each digits as d, i (i)}
    <g transform="translate({i * CELL + 2} 0) skewX(-4)" aria-hidden="true">
      {#each Object.entries(SHAPES) as [seg, points] (seg)}
        <polygon {points} class="seg" class:lit={LIT[d.ch].includes(seg)} />
      {/each}
      <circle cx="56" cy="86" r="4.2" class="seg" class:lit={d.dp} />
    </g>
  {/each}
</svg>

<style>
  .segments { display: block; width: 100%; height: auto; }
  .seg { fill: var(--ghost); }
  .seg.lit { fill: var(--seg); }
</style>
