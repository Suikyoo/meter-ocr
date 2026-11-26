<script>
  import { fetchDevices } from '../lib/api.js'
  import { formatKwh, since } from '../lib/format.js'
  import { poll } from '../lib/poll.js'
  import StatusBadge from '../lib/StatusBadge.svelte'

  let devices = $state(null)
  let error = $state(false)
  let now = $state(Date.now())
  let zoomed = $state(false)
  let imageMode = $state('lines')
  const online = $derived(devices?.filter((device) => device.online === true).length ?? 0)
  const IMAGE_MODES = [['lines', 'Lines'], ['dots', 'Dots'], ['grid', 'Grid'], ['full', 'Image']]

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
        <img src="/meter-study.png" alt="" width="1536" height="1024" fetchpriority="high" />
        <svg class="line-study" viewBox="0 0 1000 620" preserveAspectRatio="none" aria-hidden="true">
          <g fill="none" stroke="currentColor" stroke-width="2">
            <path class="trace" pathLength="1" d="M86 478h240l55-55h117l44-44h116l54-54h198" />
            <path class="trace trace-late" pathLength="1" d="M223 476v-88h125l66-66h116" />
            <circle class="trace trace-late" pathLength="1" cx="714" cy="325" r="72" />
            <circle class="trace" pathLength="1" cx="714" cy="325" r="94" />
            <path class="trace trace-late" pathLength="1" d="M92 510h32m-16-16v32m735-228h40m-20-20v40" />
          </g>
        </svg>
        <span class="reticle" aria-hidden="true"></span>
        <button type="button" class="zoom-key" aria-label={zoomed ? 'Show full meter image' : 'Magnify meter image'} aria-pressed={zoomed} onclick={() => (zoomed = !zoomed)}>{zoomed ? '−' : '+'}</button>
      </div>
      <div class="image-tools" role="group" aria-label="Meter image treatment">
        <span>Reveal</span>
        {#each IMAGE_MODES as [mode, label] (mode)}
          <button type="button" aria-pressed={imageMode === mode} class:active={imageMode === mode} onclick={() => (imageMode = mode)}>{label}</button>
        {/each}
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
