<script setup lang="ts">
import { BadgeCheck } from 'lucide-vue-next'
</script>

<template>
  <span class="official-column" title="由 Lamb Nexus Hub 管理的官方栏目">
    <BadgeCheck :size="14" aria-hidden="true" />官方栏目
  </span>
</template>

<style scoped>
span.official-column {
  display: inline-flex;
  align-items: center;
  vertical-align: middle;
  gap: 3px;
  margin-inline: 4px;
  color: var(--accent);
  background: #97a1d52b;
  border-radius: 6px;
  padding: 2px 6px;
  font: 600 11px/1.5 system-ui, sans-serif;
  letter-spacing: normal;
  white-space: nowrap;
}
</style>
