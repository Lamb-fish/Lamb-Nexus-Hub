<script setup lang="ts">
import { computed } from 'vue'
import type { Post } from '../api'
const props = defineProps<{ posts: Post[] }>()
const categories = computed(() => [...new Set(props.posts.map((post) => post.category))])
</script>
<template>
  <div class="academic-layout">
    <slot name="identity" />
    <div class="archive">
      <section class="blog-posts panel">
        <h2>文章目录</h2>
        <slot />
      </section>
      <aside v-if="categories.length">
        <h3>本页分类</h3>
        <RouterLink
          v-for="category in categories"
          :key="category"
          :to="{ path: '/explore', query: { category } }"
        >
          {{ category }}
        </RouterLink>
      </aside>
    </div>
  </div>
</template>
