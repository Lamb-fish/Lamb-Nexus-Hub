<script setup lang="ts">
import { Terminal } from 'lucide-vue-next'
</script>
<template>
  <div class="cyber-layout">
    <aside><slot name="identity" /></aside>
    <section class="blog-posts panel">
      <h2>
        <Terminal :size="20" />
        ~/ 发布日志
      </h2>
      <slot />
    </section>
  </div>
</template>
