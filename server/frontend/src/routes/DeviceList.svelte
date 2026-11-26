<script>
  import { fetchDevices } from '../lib/api.js'
  import { formatKwh, since } from '../lib/format.js'
  import { poll } from '../lib/poll.js'
  import StatusBadge from '../lib/StatusBadge.svelte'

  let devices = $state(null)
  let error = $state(false)
  let now = $state(Date.now())
  let zoomed = $state(false)
  let imageMode = $state('dither')
  let threshold = $state(128)
  let sourceImage
  let rasterCanvas
  const online = $derived(devices?.filter((device) => device.online === true).length ?? 0)
  const IMAGE_MODES = [['dither', 'Dither'], ['halftone', 'Halftone'], ['photo', 'Photo']]
  const BAYER_4 = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5]

  function renderTreatment(mode = imageMode, cut = threshold) {
    if (!sourceImage?.complete || !sourceImage.naturalWidth || !rasterCanvas) return
    const width = 384
    const height = Math.round(width * sourceImage.naturalHeight / sourceImage.naturalWidth)
    rasterCanvas.width = width
    rasterCanvas.height = height
    const context = rasterCanvas.getContext('2d', { willReadFrequently: true })
    context.drawImage(sourceImage, 0, 0, width, height)
    const pixels = context.getImageData(0, 0, width, height)
    const swatch = document.createElement('canvas')
    swatch.width = swatch.height = 1
    const swatchContext = swatch.getContext('2d', { willReadFrequently: true })
    const rootStyle = getComputedStyle(document.documentElement)
    const color = (name) => {
      swatchContext.fillStyle = rootStyle.getPropertyValue(name).trim()
      swatchContext.fillRect(0, 0, 1, 1)
      return [...swatchContext.getImageData(0, 0, 1, 1).data]
    }
    const foreground = color('--accent')
    const background = color('--surface')
    const levels = mode === 'dither' ? 2 : 4
    const data = pixels.data
    for (let y = 0; y < height; y += 1) {
      for (let x = 0; x < width; x += 1) {
        const index = (y * width + x) * 4
        const luminance = (data[index] * 0.2126 + data[index + 1] * 0.7152 + data[index + 2] * 0.0722 + 127 - cut) / 255
        const thresholdOffset = (BAYER_4[(y % 4) * 4 + (x % 4)] / 16 - 0.5) / (levels - 1)
        const value = Math.max(0, Math.min(levels - 1, Math.floor((luminance + thresholdOffset) * levels))) / (levels - 1)
        for (let channel = 0; channel < 3; channel += 1) {
          data[index + channel] = Math.round(background[channel] + (foreground[channel] - background[channel]) * value)
        }
        data[index + 3] = 255
      }
    }
    context.putImageData(pixels, 0, 0)
  }

  $effect(() => {
    const mode = imageMode
    const cut = threshold
    requestAnimationFrame(() => renderTreatment(mode, cut))
  })

  async function load() {
    try {
      devices = await fetchDevices()
      error = false
    } catch {
      error = true
    }
    now = Date.now()
  }

  $effect(() => {
    load()
    return poll(load, 30000)
  })
</script>

<svelte:head><title>Meter index · Meter OCR</title></svelte:head>
<main id="main-content" tabindex="-1" class="shell index">
  <section class="cover" aria-labelledby="index-heading">
    <div class="cover-type">
      <div class="cover-caption"><span class="registration" aria-hidden="true"></span> Network overview</div>
      <h1 id="index-heading">Meter<br />index<span class="period">.</span></h1>
      <p>Electricity readings and connection status across your meter network.</p>
    </div>
    <div class="cover-visual">
      <div class="cover-art" class:zoomed data-mode={imageMode}>
        <img bind:this={sourceImage} class="meter-source" src="/meter-study.png" alt="Analog electricity meter, rendered in green phosphor pixels." width="1536" height="1024" fetchpriority="high" onload={() => renderTreatment()} />
        <canvas bind:this={rasterCanvas} class="dither-canvas" class:hidden={imageMode === 'photo'} aria-hidden="true"></canvas>
        <span class="screen-tag" aria-hidden="true">{imageMode === 'dither' ? '1 bit · ordered' : imageMode === 'halftone' ? '4 tone · Bayer' : 'optical view'}</span>
        <button type="button" class="zoom-key" aria-label={zoomed ? 'Show full meter image' : 'Magnify meter image'} aria-pressed={zoomed} onclick={() => (zoomed = !zoomed)}>{zoomed ? '−' : '+'}</button>
      </div>
      <div class="image-tools" role="group" aria-label="Meter image treatment">
        <span>Display mode</span>
        {#each IMAGE_MODES as [mode, label] (mode)}
          <button type="button" aria-pressed={imageMode === mode} class:active={imageMode === mode} onclick={() => (imageMode = mode)}>{label}</button>
        {/each}
        {#if imageMode !== 'photo'}
          <label class="dither-strength"><span>Threshold</span><input type="range" min="50" max="205" step="1" bind:value={threshold} aria-label="Dither threshold" /></label>
        {/if}
      </div>
    </div>
  </section>

  <section class="directory" aria-labelledby="directory-heading">
    <div class="section-bar">
      <h2 id="directory-heading">Device register</h2>
      {#if devices !== null}
        <span class="fleet-total"><i aria-hidden="true"></i>{online} online <span>/</span> {devices.length} total</span>
      {/if}
    </div>
    {#if error}
      <div class="feedback failure" role="alert">
        <div><strong>Meter list unavailable</strong><p>Check the server connection and try again.</p></div>
        <button class="button" onclick={load}>Retry</button>
      </div>
    {/if}
    {#if devices === null && !error}
      <div class="feedback" role="status"><span class="waiting-mark" aria-hidden="true"></span> Loading meter readings…</div>
    {:else if devices?.length === 0}
      <div class="feedback empty-state">
        <span class="empty-icon" aria-hidden="true">∅</span>
        <div><strong>No meters yet</strong><p>Connect a meter to the MQTT broker. Its first report will appear here.</p></div>
      </div>
    {:else if devices}
      <div class="register-columns" aria-hidden="true"><span>Meter</span><span>Connection</span><span>Last reading</span><span></span></div>
      <ul class="device-list">
        {#each devices as d (d.id)}
          <li>
            <a class="device-row" href="#/device/{encodeURIComponent(d.id)}">
              <div class="device-name"><strong>{d.name ?? d.id}</strong>
                <span>{d.last_seen ? 'Seen ' + since(d.last_seen, now) + ' ago' : 'No report yet'}</span></div>
              <StatusBadge online={d.online} />
              <div class="register-reading">
                {#if d.last_value == null}<span class="no-reading">No reading yet</span>
                {:else}<strong>{formatKwh(d.last_value)}</strong> <small>kWh</small>{/if}
              </div>
              <span class="row-arrow" aria-hidden="true">↗</span>
            </a>
          </li>
        {/each}
      </ul>
    {/if}
  </section>
</main>
