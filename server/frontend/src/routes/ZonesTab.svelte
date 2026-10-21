<script>
  import { untrack } from 'svelte'
  import { fetchZones, imageUrl, redetectZones } from '../lib/api.js'
  import { since } from '../lib/format.js'
  import { poll } from '../lib/poll.js'
  import { confidenceLabel, statusMessage } from '../lib/zones.js'
  import ZoneOverlay from '../lib/ZoneOverlay.svelte'

  let { id } = $props()

  // One object holds the photo and its boxes, so a new photo can never be shown with old boxes.
  let zones = $state(null)
  let error = $state(false)
  let busy = $state(false)
  let now = $state(Date.now())

  async function load() {
    if (untrack(() => busy)) return // a poll must not restart because a re-detect started
    try {
      zones = await fetchZones(id)
      error = false
    } catch {
      error = true
    }
    now = Date.now()
  }

  async function redetect() {
    busy = true
    try {
      zones = await redetectZones(id)
      error = false
    } catch {
      error = true
    }
    now = Date.now()
    busy = false
  }

  $effect(() => {
    load()
    return poll(load, 30000)
  })

  const image = $derived(zones?.image && { ...zones.image, src: imageUrl(id, zones.image.ts) })
  const count = $derived(zones?.boxes.length ?? 0)
  const message = $derived(zones && zones.status !== 'ok' ? statusMessage(zones.status) : null)
</script>

{#if error}
  <div class="banner" role="alert">Couldn't load. <button onclick={load}>Retry</button></div>
{/if}

{#if zones}
  {#if image}
    <section class="plate photo-plate">
      <!-- keyed on the photo: a new photo gets a fresh overlay, so boxes never sit on the old one -->
      {#key image.src}
        <ZoneOverlay {image} boxes={zones.boxes}
                     alt="Meter photo with {count} marked digit {count === 1 ? 'zone' : 'zones'}" />
      {/key}
    </section>
    <p class="caption">
      {#if zones.status === 'ok'}
        {count} {count === 1 ? 'digit' : 'digits'} found · detected {since(zones.detected_at, now)} ago · {zones.model}
      {:else}
        Photo taken {since(zones.image.ts, now)} ago
      {/if}
    </p>
  {/if}

  {#if message}
    <section class="plate notice">
      <h2>{message.title}</h2>
      <p>{message.body}</p>
    </section>
  {/if}

  {#if zones.status !== 'no_image'}
    <div class="actions">
      <button class="action" onclick={redetect} disabled={busy || zones.status === 'no_model'}>
        {busy ? 'Detecting…' : 'Detect again'}
      </button>
    </div>
  {/if}

  {#if zones.boxes.length}
    <h2 class="section-head">Zones, left to right</h2>
    <ol class="zone-list">
      {#each zones.boxes as b (b.index)}
        <li>
          <span class="idx">{b.index}</span>
          <span class="dims">{Math.round(b.w)} × {Math.round(b.h)} px at {Math.round(b.x)}, {Math.round(b.y)}</span>
          <span class="conf">{confidenceLabel(b.conf)}<span class="visually-hidden"> confidence</span></span>
        </li>
      {/each}
    </ol>
  {/if}
{:else if !error}
  <div class="skeleton photo-block"></div>
  <div class="skeleton line"></div>
{/if}
