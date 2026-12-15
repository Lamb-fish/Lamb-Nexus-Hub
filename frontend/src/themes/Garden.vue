<script setup lang="ts">
import { Sprout } from 'lucide-vue-next'
</script>
<template>
  <div class="garden-layout">
    <slot name="identity" />
    <section class="blog-posts">
      <h2>
        <Sprout :size="23" />
        写作花园
      </h2>
      <slot />
    </section>
  </div>
</template>
