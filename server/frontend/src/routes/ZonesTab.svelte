<script>
  import { untrack } from 'svelte'
  import { applyZones, fetchZones, imageUrl, redetectZones, saveTrainingData } from '../lib/api.js'
  import { since } from '../lib/format.js'
  import { poll } from '../lib/poll.js'
  import { LABEL_CHOICES, confidenceLabel, defaultLabel, readLabel, statusMessage } from '../lib/zones.js'
  import Segments from '../lib/Segments.svelte'
  import ZoneOverlay from '../lib/ZoneOverlay.svelte'

  let { id, ip = null } = $props()

  // One object holds the photo and its boxes, so a new photo can never be shown with old boxes.
  let zones = $state(null)
  let error = $state(false)
  let busy = $state(false)
  let applying = $state(false)
  let applied = $state(null) // { ok, text } from the last Set on meter
  let saving = $state(false)
  let saved = $state(null) // { ok, text } from the last Save as training data
  // Corrections the user made, keyed by photo and zone, so a poll keeps them and a new photo drops them.
  let edits = $state({})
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

  async function setOnMeter() {
    applying = true
    applied = null
    try {
      const r = await applyZones(id)
      applied = { ok: true, text: `Set ${r.applied} ${r.applied === 1 ? 'zone' : 'zones'} on the meter. It reads them from its next reading.` }
    } catch (e) {
      applied = { ok: false, text: e.message }
    }
    applying = false
  }

  const keyOf = (b) => `${zones.image.ts}:${b.index}`
  const labelOf = (b) => edits[keyOf(b)] ?? defaultLabel(b)

  async function saveAsTraining() {
    saving = true
    saved = null
    try {
      const r = await saveTrainingData(id, zones.image.ts, zones.boxes.map(labelOf))
      saved = { ok: true, text: `Saved ${r.saved} ${r.saved === 1 ? 'crop' : 'crops'} as training data.${r.skipped ? ` Skipped ${r.skipped}.` : ''}` }
    } catch (e) {
      saved = { ok: false, text: e.message }
    }
    saving = false
  }

  async function redetect() {
    applied = null
    saved = null
    edits = {}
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

<p class="caption">
  Suggestions only. The meter reads the zones saved on its own setup page.
  {#if ip}<a href="http://{ip}/" target="_blank" rel="noopener">Open meter setup <svg class="ext" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M3 9 9 3M4.5 3H9v4.5"/></svg></a>{/if}
</p>

{#if zones}
  {#if image}
    <section class="photo-plate">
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
    <section class="notice">
      <h2>{message.title}</h2>
      <p>{message.body}</p>
    </section>
  {/if}

  {#if zones.status !== 'no_image'}
    <div class="actions">
      <button class="action" onclick={redetect} disabled={busy || zones.status === 'no_model'}>
        {busy ? 'Detecting…' : 'Detect again'}
      </button>
      <button class="action primary" onclick={setOnMeter}
              disabled={applying || busy || !ip || zones.boxes.length === 0}>
        {applying ? 'Setting…' : 'Set on meter'}
      </button>
      <button class="action" onclick={saveAsTraining}
              disabled={saving || busy || !zones.training_enabled || zones.boxes.every((b) => labelOf(b) === 'skip')}>
        {saving ? 'Saving…' : 'Save as training data'}
      </button>
    </div>
    {#if !zones.training_enabled}
      <p class="caption">Training data is off. Set TRAINING_HOST_DIR to a folder on this computer and restart the app.</p>
    {/if}
    {#if saved}
      <p class="result" class:bad={!saved.ok} role={saved.ok ? 'status' : 'alert'}>{saved.text}</p>
    {/if}
    {#if !ip}
      <p class="caption">The meter has not reported its IP address yet, so zones cannot be set.</p>
    {/if}
    {#if applied}
      <p class="result" class:bad={!applied.ok} role={applied.ok ? 'status' : 'alert'}>{applied.text}</p>
    {/if}
  {/if}

  {#if zones.boxes.length}
    <h2 class="section-head">Zones, left to right</h2>
    <p class="caption">Each zone shows the digit this server reads. Correct a label before you save it as training data; zones set to skip are left out.</p>
    <ol class="zone-list">
      {#each zones.boxes as b (b.index)}
        <li>
          <span class="idx"><Segments text={String(b.index)} label="Zone {b.index}" /></span>
          <span class="reads">
            {#if /^\d$/.test(b.digit ?? '')}
              <Segments text={b.digit} label="reads {b.digit}, {confidenceLabel(b.digit_conf)}" />
            {:else}
              <span class="nodigit" aria-label="reads {b.digit ?? 'nothing'}">{readLabel(b.digit)}</span>
            {/if}
          </span>
          <span class="dims">{Math.round(b.w)} × {Math.round(b.h)} px at {Math.round(b.x)}, {Math.round(b.y)}<br>box {confidenceLabel(b.conf)}</span>
          <select class="label" class:changed={labelOf(b) !== defaultLabel(b)} aria-label="Label for zone {b.index}"
                  value={labelOf(b)} onchange={(e) => (edits[keyOf(b)] = e.currentTarget.value)}>
            {#each LABEL_CHOICES as c (c.value)}<option value={c.value}>{c.text}</option>{/each}
          </select>
        </li>
      {/each}
    </ol>
  {/if}
{:else if !error}
  <div class="skeleton photo-block"></div>
  <div class="skeleton line"></div>
{/if}
