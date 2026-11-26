<script>
  let { detail = false } = $props()
</script>

<header class="masthead">
  <div class="shell masthead-inner">
    <a class="wordmark" href="#/" aria-label="Meter OCR home">
      <span class="brand-mark" aria-hidden="true"><i></i><i></i><i></i></span>
      Meter<span class="brand-suffix">OCR</span>
    </a>
    {#if detail}
      <a class="home-link" href="#/"><span aria-hidden="true">←</span> All meters</a>
    {:else}
      <span class="masthead-caption">Electricity monitoring</span>
    {/if}
  </div>
</header>
