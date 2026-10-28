<script>
  import { fetchDevices } from '../lib/api.js'
  import { formatKwh, since } from '../lib/format.js'
  import { poll } from '../lib/poll.js'
  import Segments from '../lib/Segments.svelte'
  import StatusBadge from '../lib/StatusBadge.svelte'

  let devices = $state(null)
  let error = $state(false)
  let now = $state(Date.now())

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

  function age(d) {
    const t = since(d.last_seen, now)
    if (d.online === false) return `offline ${t}`
    return d.online == null ? `status unknown, ${t} ago` : `${t} ago`
  }
</script>

<header class="bar"><h1>Meters</h1></header>
{#if error}
  <div class="banner" role="alert">Couldn't load. <button onclick={load}>Retry</button></div>
{/if}
<main>
  {#if devices === null}
    {#if !error}
      <div class="loading" role="status" aria-label="Loading">
        <Segments text="-----" cells={5} label="Loading" />
      </div>
    {/if}
  {:else if devices.length === 0}
    <p class="empty">No meters yet. Devices appear here once they connect to the MQTT broker.</p>
  {:else}
    <ul class="list">
      {#each devices as d (d.id)}
        <li>
          <a class="row" href="#/device/{encodeURIComponent(d.id)}">
            <span class="title"><StatusBadge online={d.online} compact /> {d.name ?? d.id}</span>
            <span class="sub">{age(d)}</span>
            {#if d.last_value == null}
              <span class="reading none">No reading yet</span>
            {:else}
              <span class="reading"><Segments text={formatKwh(d.last_value)} cells={5}
                                              label="{formatKwh(d.last_value)} kWh" /></span>
            {/if}
          </a>
        </li>
      {/each}
    </ul>
  {/if}
</main>
