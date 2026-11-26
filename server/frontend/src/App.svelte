<script>
  import Masthead from './lib/Masthead.svelte'
  import DeviceList from './routes/DeviceList.svelte'
  import DevicePage from './routes/DevicePage.svelte'

  const PREFIX = '#/device/'
  let hash = $state(location.hash)

  $effect(() => {
    const onChange = () => (hash = location.hash)
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  })

  const route = $derived.by(() => {
    if (!hash.startsWith(PREFIX)) return null
    const rest = hash.slice(PREFIX.length)
    const zones = rest.endsWith('/zones')
    return { id: decodeURIComponent(zones ? rest.slice(0, -'/zones'.length) : rest), tab: zones ? 'zones' : 'usage' }
  })
</script>

<a class="skip" href="#main-content" onclick={(event) => {
  event.preventDefault()
  document.getElementById('main-content')?.focus()
}}>Skip to content</a>
<Masthead detail={Boolean(route)} />
{#if route}
  {#key route.id}
    <DevicePage id={route.id} tab={route.tab} />
  {/key}
{:else}
  <DeviceList />
{/if}
