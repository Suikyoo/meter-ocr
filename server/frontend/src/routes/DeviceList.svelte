<script>
  import { fetchDevices } from '../lib/api.js'
  import { formatKwh, since } from '../lib/format.js'
  import { poll } from '../lib/poll.js'
  import StatusBadge from '../lib/StatusBadge.svelte'

  let devices = $state(null)
  let error = $state(false)
  let now = $state(Date.now())
  let zoomed = $state(false)
  let sourceImage
  let rasterCanvas
  const online = $derived(devices?.filter((device) => device.online === true).length ?? 0)
  const BAYER_4 = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5]

  function renderDither(phase = 0) {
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
    const data = pixels.data
    for (let y = 0; y < height; y += 1) {
      for (let x = 0; x < width; x += 1) {
        const index = (y * width + x) * 4
        const luminance = (data[index] * 0.2126 + data[index + 1] * 0.7152 + data[index + 2] * 0.0722) / 255
        const matrixIndex = ((y + phase) % 4) * 4 + ((x + phase) % 4)
        const value = luminance > BAYER_4[matrixIndex] / 16 ? 1 : 0
        for (let channel = 0; channel < 3; channel += 1) {
          data[index + channel] = Math.round(background[channel] + (foreground[channel] - background[channel]) * value)
        }
        data[index + 3] = 255
      }
    }
    context.putImageData(pixels, 0, 0)
  }

  $effect(() => {
    let phase = 0
    let timer
    const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches
    const animate = () => {
      renderDither(phase)
      if (reduceMotion) return
      phase = (phase + 1) % 4
      timer = setTimeout(animate, 260)
    }
    animate()
    return () => clearTimeout(timer)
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
      <h1 id="index-heading">Meter<br />index</h1>
    </div>
    <div class="cover-visual">
      <div class="cover-art" class:zoomed>
        <img bind:this={sourceImage} class="meter-source" src="/meter-study.png" alt="Analog electricity meter, rendered in green phosphor pixels." width="1536" height="1024" fetchpriority="high" onload={() => renderDither()} />
        <canvas bind:this={rasterCanvas} class="dither-canvas" aria-hidden="true"></canvas>
        <button type="button" class="zoom-key" aria-label={zoomed ? 'Show full meter image' : 'Magnify meter image'} aria-pressed={zoomed} onclick={() => (zoomed = !zoomed)}>{zoomed ? '−' : '+'}</button>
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
