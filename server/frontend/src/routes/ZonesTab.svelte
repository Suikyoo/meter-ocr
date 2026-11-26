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
  <div class="feedback failure" role="alert"><strong>Camera data unavailable</strong><button class="button" onclick={load}>Retry</button></div>
{/if}

<div class="zone-workspace">
  <section class="capture" aria-labelledby="capture-heading">
    <div class="section-bar"><h2 id="capture-heading">Camera view</h2>{#if image}<span class="meta">{image.width} × {image.height} px</span>{/if}</div>
    {#if image}
      <div class="photo-plate">
        {#key image.src}
          <ZoneOverlay {image} boxes={zones.boxes} alt="Meter photo with {count} marked digit {count === 1 ? 'zone' : 'zones'}" />
        {/key}
      </div>
      <p class="caption">
        {#if zones.status === 'ok'}
          {count} {count === 1 ? 'digit' : 'digits'} found · detected {since(zones.detected_at, now)} ago · {zones.model}
        {:else}
          Photo taken {since(zones.image.ts, now)} ago
        {/if}
      </p>
    {/if}
    {#if message}
      <div class="feedback camera-notice"><span class="registration" aria-hidden="true"></span><div><strong>{message.title}</strong><p>{message.body}</p></div></div>
    {:else if !zones && !error}
      <p class="feedback" role="status">Loading camera view…</p>
    {/if}
  </section>

  <section class="zone-controls" aria-labelledby="controls-heading">
    <h2 id="controls-heading">Review zones</h2>
    <p>Check the suggested digit boxes before applying them. The meter uses its saved zones for every reading.</p>
    {#if ip}<a class="text-link" href="http://{ip}/" target="_blank" rel="noopener">Open meter setup <span aria-hidden="true">↗</span></a>{/if}
    {#if zones && zones.status !== 'no_image'}
      <div class="actions">
        <button class="button primary" onclick={setOnMeter} disabled={applying || busy || !ip || count === 0}>{applying ? 'Setting…' : 'Set on meter'}</button>
        <button class="button" onclick={redetect} disabled={busy || zones.status === 'no_model'}>{busy ? 'Detecting…' : 'Detect again'}</button>
      </div>
      {#if !ip}<p class="caption">The meter has not reported its IP address yet, so zones cannot be set.</p>{/if}
      {#if applied}<p class="result" class:bad={!applied.ok} role={applied.ok ? 'status' : 'alert'}>{applied.text}</p>{/if}
    {/if}
  </section>
</div>

{#if zones && zones.status !== 'no_image'}
  <section class="labels-section" aria-labelledby="labels-heading">
    <div class="section-bar"><h2 id="labels-heading">Digit labels</h2></div>
    {#if count}
      <p class="caption">Zones run from left to right. Correct each label before saving, or choose “skip” to leave it out.</p>
      <ol class="zone-list">
        {#each zones.boxes as b (b.index)}
          <li>
            <span class="zone-index">Zone {b.index}</span>
            <span class="zone-digit">
              {#if /^\d$/.test(b.digit ?? '')}
                <Segments text={b.digit} label="Reads {b.digit}, {confidenceLabel(b.digit_conf)}" />
              {:else}<span aria-label="Reads {b.digit ?? 'nothing'}">{readLabel(b.digit)}</span>{/if}
            </span>
            <span class="dims">{Math.round(b.w)} × {Math.round(b.h)} px at {Math.round(b.x)}, {Math.round(b.y)}<br />Box confidence {confidenceLabel(b.conf)}</span>
            <select class:changed={labelOf(b) !== defaultLabel(b)} aria-label="Label for zone {b.index}" value={labelOf(b)} onchange={(e) => (edits[keyOf(b)] = e.currentTarget.value)}>
              {#each LABEL_CHOICES as c (c.value)}<option value={c.value}>{c.text}</option>{/each}
            </select>
          </li>
        {/each}
      </ol>
    {/if}
    <div class="training-actions">
      <button class="button" onclick={saveAsTraining} disabled={saving || busy || !zones.training_enabled || zones.boxes.every((b) => labelOf(b) === 'skip')}>{saving ? 'Saving…' : 'Save as training data'}</button>
      {#if !zones.training_enabled}<p class="caption">Training data is off. Set TRAINING_HOST_DIR to a folder on this computer and restart the app.</p>{/if}
    </div>
    {#if saved}<p class="result" class:bad={!saved.ok} role={saved.ok ? 'status' : 'alert'}>{saved.text}</p>{/if}
  </section>
{/if}
