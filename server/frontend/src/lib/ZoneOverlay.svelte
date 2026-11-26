<script>
  import { badgeFor, readLabel } from './zones.js'

  let { image, boxes, alt } = $props()

  // Boxes are drawn only once this photo has loaded, so they never sit on a missing or old one.
  let loaded = $state(false)
  let failed = $state(false)
</script>

<div class="photo">
  <img src={image.src} {alt} width={image.width} height={image.height} class:loaded
       onload={() => (loaded = true)} onerror={() => (failed = true)} />
  {#if failed}
    <p class="failed" role="alert">The photo could not be loaded.</p>
  {/if}
  <svg viewBox="0 0 {image.width} {image.height}" aria-hidden="true">
    {#each loaded ? boxes : [] as b (b.index)}
      {@const badge = badgeFor(b, image)}
      <rect class="casing" x={b.x} y={b.y} width={b.w} height={b.h} />
      <rect class="zone" x={b.x} y={b.y} width={b.w} height={b.h} />
      <rect class="badge-bg" x={badge.x} y={badge.y} width={badge.size} height={badge.size} />
      <text class="badge-text" x={badge.x + badge.size / 2} y={badge.y + badge.size / 2}
            font-size={badge.size * 0.72}>{b.index}</text>
      {#if b.digit}
        <text class="read" x={b.x + b.w / 2} y={Math.min(b.y + b.h + badge.size * 1.05, image.height - 2)}
              font-size={badge.size * 1.05}>{readLabel(b.digit)}</text>
      {/if}
    {/each}
  </svg>
</div>

<style>
  .photo { position: relative; line-height: 0; background: var(--ghost); }
  img { display: block; width: 100%; height: auto; opacity: 0; }
  img.loaded { opacity: 1; }
  .failed {
    position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
    margin: 0; padding: 16px; color: var(--seg); font-weight: 600; text-align: center;
    line-height: 1.4;
  }
  svg { position: absolute; inset: 0; width: 100%; height: 100%; }
  .casing {
    fill: none; stroke: var(--accent-ink); stroke-width: 3px; vector-effect: non-scaling-stroke;
  }
  .zone {
    fill: none; stroke: var(--zone); stroke-width: 2px; vector-effect: non-scaling-stroke;
  }
  .read {
    fill: var(--zone); stroke: var(--accent-ink); stroke-width: 3px; paint-order: stroke; stroke-linejoin: round;
    font-weight: 700; text-anchor: middle; font-family: inherit;
  }
  .badge-bg { fill: var(--zone); }
  .badge-text {
    fill: var(--accent-ink); font-weight: 700; text-anchor: middle; dominant-baseline: central;
    font-family: inherit; font-variant-numeric: lining-nums;
  }
</style>
