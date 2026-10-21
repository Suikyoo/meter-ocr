<script>
  import { badgeFor } from './zones.js'

  let { image, boxes, alt } = $props()
</script>

<div class="photo">
  <img src={image.src} {alt} width={image.width} height={image.height} />
  <svg viewBox="0 0 {image.width} {image.height}" aria-hidden="true">
    {#each boxes as b (b.index)}
      {@const badge = badgeFor(b, image)}
      <rect class="zone" x={b.x} y={b.y} width={b.w} height={b.h} />
      <rect class="badge-bg" x={badge.x} y={badge.y} width={badge.size} height={badge.size} />
      <text class="badge-text" x={badge.x + badge.size / 2} y={badge.y + badge.size / 2}
            font-size={badge.size * 0.72}>{b.index}</text>
    {/each}
  </svg>
</div>

<style>
  .photo { position: relative; line-height: 0; background: var(--rule); }
  img { display: block; width: 100%; height: auto; }
  svg { position: absolute; inset: 0; width: 100%; height: 100%; }
  .zone {
    fill: none; stroke: var(--vermilion); stroke-width: 2px; vector-effect: non-scaling-stroke;
  }
  .badge-bg { fill: var(--vermilion); }
  .badge-text {
    fill: var(--paper); font-weight: 700; text-anchor: middle; dominant-baseline: central;
    font-family: inherit; font-variant-numeric: lining-nums;
  }
</style>
