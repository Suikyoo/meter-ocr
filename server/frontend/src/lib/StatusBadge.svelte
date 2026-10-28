<script>
  let { online, compact = false } = $props()
  const label = $derived(online === true ? 'online' : online === false ? 'offline' : 'unknown')
</script>

<span class="badge" class:online={online === true} class:unknown={online == null} class:compact title={label}>
  <span class="dot" aria-hidden="true"></span>{#if compact}<span class="visually-hidden">{label}</span>{:else}{label}{/if}
</span>

<style>
  /* Lit square when online, unlit outline when offline or unknown. */
  .dot { width: 10px; height: 10px; background: currentColor; }
  .badge:not(.online) .dot { background: transparent; box-shadow: inset 0 0 0 2px currentColor; }
  .badge.unknown .dot { border-radius: 50%; }
  .visually-hidden {
    position: absolute; width: 1px; height: 1px; overflow: hidden;
    clip: rect(0 0 0 0); white-space: nowrap;
  }
</style>
