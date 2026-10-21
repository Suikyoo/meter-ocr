<script>
  import DeviceList from './routes/DeviceList.svelte'
  import DevicePage from './routes/DevicePage.svelte'

  const PREFIX = '#/device/'
  let hash = $state(location.hash)

  $effect(() => {
    const onChange = () => (hash = location.hash)
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  })

  // #/device/<id> is the usage tab, #/device/<id>/zones the zones tab.
  const route = $derived.by(() => {
    if (!hash.startsWith(PREFIX)) return null
    const rest = hash.slice(PREFIX.length)
    const zones = rest.endsWith('/zones')
    return { id: decodeURIComponent(zones ? rest.slice(0, -'/zones'.length) : rest), tab: zones ? 'zones' : 'usage' }
  })
</script>

{#if route}
  {#key route.id}
    <DevicePage id={route.id} tab={route.tab} />
  {/key}
{:else}
  <DeviceList />
{/if}
