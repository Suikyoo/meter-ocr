<script>
  import { fetchConsumption, fetchDevices } from '../lib/api.js'
  import { bucketLabel, dateTime, formatKwh, periodNoun, tooltipTitle, windowLabel } from '../lib/format.js'
  import { poll } from '../lib/poll.js'
  import BarChart from '../lib/BarChart.svelte'
  import Segments from '../lib/Segments.svelte'
  import StatusBadge from '../lib/StatusBadge.svelte'
  import ZonesTab from './ZonesTab.svelte'

  let { id, tab = 'usage' } = $props()

  const PERIODS = [['hour', 'Hourly'], ['day', 'Daily'], ['week', 'Weekly'], ['month', 'Monthly'], ['year', 'Yearly']]

  let period = $state('hour')
  let anchor = $state(null) // null = today (server decides)
  let data = $state(null)
  let device = $state(null)
  let error = $state(false)

  async function load() {
    const p = period
    const a = anchor
    try {
      const [consumption, devices] = await Promise.all([fetchConsumption(id, p, a), fetchDevices()])
      if (p !== period || a !== anchor) return // a newer request owns the screen
      data = consumption
      device = devices.find((d) => d.id === id) ?? null
      error = false
    } catch {
      error = true
    }
  }

  $effect(() => {
    period
    anchor
    load()
  })

  $effect(() => poll(load, 30000))

  const chart = $derived(data && {
    labels: data.buckets.map((b) => bucketLabel(data.period, b.start)),
    titles: data.buckets.map((b) => tooltipTitle(data.period, b.start)),
    values: data.buckets.map((b) => b.consumption),
  })
</script>

<svelte:head><title>{device?.name ?? id} · Meter OCR</title></svelte:head>
<main class="shell detail" id="main-content" tabindex="-1">
  <header class="detail-heading">
    <div class="cover-caption"><span class="registration" aria-hidden="true"></span> Device register</div>
    <h1>{device?.name ?? id}</h1>
    <div class="device-meta">
      {#if device}<StatusBadge online={device.online} />{/if}
      {#if device?.name && device.name !== id}<span>{id}</span>{/if}
      {#if device?.ip}<a class="text-link" href="http://{device.ip}/" target="_blank" rel="noopener">Meter setup <span aria-hidden="true">↗</span></a>{/if}
    </div>
  </header>
  <nav class="tabs" aria-label="Device sections">
    <a href="#/device/{encodeURIComponent(id)}" aria-current={tab === 'usage' ? 'page' : undefined}>Usage</a>
    <a href="#/device/{encodeURIComponent(id)}/zones" aria-current={tab === 'zones' ? 'page' : undefined}>Suggested zones</a>
  </nav>
  {#if tab === 'zones'}
    <ZonesTab {id} ip={device?.ip} />
  {:else}
    {#if error}
      <div class="feedback failure" role="alert"><strong>Usage data unavailable</strong><button class="button" onclick={load}>Retry</button></div>
    {/if}
    <div class="usage-layout">
      <section class="total-panel" aria-labelledby="total-heading">
        <h2 id="total-heading"><span class="registration" aria-hidden="true"></span> Consumption</h2>
        {#if data}
          <div class="total-value">
            <Segments text={formatKwh(data.total)} cells={4} label="{formatKwh(data.total)} {data.unit}" />
            <p><b>{data.unit}</b> used {periodNoun(data.period)}</p>
          </div>
          {#if data.differential}
            <div class="baseline"><span>Meter range</span><strong>{formatKwh(data.differential.start_value)} – {formatKwh(data.differential.end_value)} {data.unit}</strong></div>
          {/if}
          {#if data.has_reset}<p class="reset-note">Meter reset during this period. The total excludes the jump.</p>{/if}
        {:else}
          <p class="total-placeholder" role="status">{error ? 'Reading unavailable' : 'Loading consumption…'}</p>
        {/if}
      </section>
      <section class="history" aria-labelledby="history-heading">
        <h2 id="history-heading">Usage history</h2>
        <div class="periods" role="group" aria-label="Usage interval">
          {#each PERIODS as [p, label] (p)}
            <button aria-pressed={period === p} onclick={() => (period = p)}>{label}</button>
          {/each}
        </div>
        {#if data}
          <nav class="window" aria-label="Time window">
            <strong>{windowLabel(data.period, data.window_start, data.window_end)}</strong>
            <button class="round-button" aria-label="Previous time window" disabled={!data.prev_anchor} onclick={() => (anchor = data.prev_anchor)}>←</button>
            <button class="round-button" aria-label="Next time window" disabled={!data.next_anchor} onclick={() => (anchor = data.next_anchor)}>→</button>
          </nav>
          <BarChart labels={chart.labels} titles={chart.titles} values={chart.values} unit={data.unit} />
        {:else if !error}
          <div class="loading-chart" aria-hidden="true"></div>
        {/if}
      </section>
    </div>
    {#if data?.current}
      <div class="latest"><h2>Latest meter reading</h2><strong>{formatKwh(data.current.value)} <small>{data.unit}</small></strong><span>{dateTime(data.current.ts)}</span></div>
    {/if}
  {/if}
</main>
