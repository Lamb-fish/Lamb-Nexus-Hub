<script setup lang="ts">
import { computed } from 'vue'
const props = defineProps<{ category: string }>()
const kind = computed(() =>
  props.category.includes('安全')
    ? 'crypto'
    : props.category.includes('开发')
      ? 'dev'
      : props.category.includes('学术')
        ? 'math'
        : 'orbit',
)
</script>
<template>
  <div class="art" :class="kind" aria-hidden="true">
    <div class="artgrid"></div>
    <div class="artshape">
      <i />
      <i />
      <i />
    </div>
    <strong>{{ { crypto: '⌬', dev: '{ }', math: '∑', orbit: 'λ' }[kind] }}</strong>
    <small>
      {{ { crypto: 'ED · 25519', dev: 'DEV / LOG', math: 'Σ ( n )', orbit: 'ORBIT / LOG' }[kind] }}
    </small>
  </div>
</template>
