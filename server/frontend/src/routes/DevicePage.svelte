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

<header class="bar">
  <a class="back" href="#/" aria-label="All meters">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="square" aria-hidden="true"><path d="M15 4 7 12l8 8"/></svg>
  </a>
  <h1>{device?.name ?? id}</h1>
  {#if device}<StatusBadge online={device.online} />{/if}
</header>
<nav class="tabs" aria-label="Device sections">
  <a href="#/device/{encodeURIComponent(id)}" aria-current={tab === 'usage' ? 'page' : undefined}
     class:active={tab === 'usage'}>Usage</a>
  <a href="#/device/{encodeURIComponent(id)}/zones" aria-current={tab === 'zones' ? 'page' : undefined}
     class:active={tab === 'zones'}>Suggested zones</a>
</nav>
{#if tab === 'zones'}
  <main>
    <ZonesTab {id} ip={device?.ip} />
  </main>
{:else}
{#if error}
  <div class="banner" role="alert">Couldn't load. <button onclick={load}>Retry</button></div>
{/if}
<main>
  {#if data}
    <section class="reading-block">
      <div class="figure">
        <Segments text={formatKwh(data.total)} cells={6} label="{formatKwh(data.total)} {data.unit}" />
      </div>
      <div class="unit-row">
        <span class="unit">{data.unit}</span>
        <p class="muted">used {periodNoun(data.period)}</p>
      </div>
      {#if data.differential}
        <p class="diff">{formatKwh(data.differential.start_value)} to {formatKwh(data.differential.end_value)} {data.unit}</p>
      {/if}
      {#if data.has_reset}
        <p class="note">Meter reset in this period. Total excludes the jump.</p>
      {/if}
      {#if device?.ip}
        <a class="setup" href="http://{device.ip}/" target="_blank" rel="noopener">Meter setup (zones, settings) <svg class="ext" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M3 9 9 3M4.5 3H9v4.5"/></svg></a>
      {/if}
    </section>
  {:else if !error}
    <div class="figure" role="status" aria-label="Loading"><Segments text="------" cells={6} label="Loading" /></div>
  {/if}

  <div class="keys" role="tablist" aria-label="Partition">
    {#each PERIODS as [p, label] (p)}
      <button role="tab" aria-selected={period === p} class:active={period === p} onclick={() => (period = p)}>
        {label}
      </button>
    {/each}
  </div>

  {#if data}
    <nav class="window" aria-label="Time window">
      <button aria-label="Previous" disabled={!data.prev_anchor} onclick={() => (anchor = data.prev_anchor)}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="square" aria-hidden="true"><path d="M15 4 7 12l8 8"/></svg></button>
      <span>{windowLabel(data.period, data.window_start, data.window_end)}</span>
      <button aria-label="Next" disabled={!data.next_anchor} onclick={() => (anchor = data.next_anchor)}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="square" aria-hidden="true"><path d="M9 4l8 8-8 8"/></svg></button>
    </nav>

    <BarChart labels={chart.labels} titles={chart.titles} values={chart.values} unit={data.unit} />

    {#if data.current}
      <p class="now">
        <span>Meter now</span>
        <span class="figure"><Segments text={formatKwh(data.current.value)} label="{formatKwh(data.current.value)} {data.unit}" /></span>
        <span>{data.unit} · {dateTime(data.current.ts)}</span>
      </p>
    {/if}
  {:else if !error}
    <div class="skeleton line"></div>
    <div class="skeleton block"></div>
  {/if}
</main>
{/if}
