<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { Compass, Search, SlidersHorizontal } from 'lucide-vue-next'
import { api, readable, type Post, type Stats } from './api'
import { useListing } from './useListing'
import PostList from './components/PostList.vue'
const { route, data, error, loading, filter, reload } = useListing<Post>('articles/')
const expanded = ref(false)
const stats = ref<Stats>(),
  term = ref('')
watch(
  () => route.query.q,
  (value) => (term.value = String(value || '')),
  { immediate: true },
)
onMounted(async () => {
  try {
    stats.value = await api<Stats>('overview/')
  } catch (e) {
    error.value = readable(e)
  }
})
</script>
<template>
  <div class="subpage collection">
    <div class="collection-title">
      <div>
        <div class="eyeline">
          <Compass :size="15" />
          ARTICLE EXPLORER
        </div>
        <h1>文章探索</h1>
        <p class="subtitle">按研究方向、关键词和标签查找社区文章。</p>
      </div>
      <span class="formula" aria-hidden="true">ƒ(x)</span>
    </div>
    <section class="panel filter-panel">
      <form class="search-field" @submit.prevent="filter({ q: term.trim() })">
        <Search :size="17" />
        <input v-model="term" placeholder="搜索标题、正文或作者" aria-label="搜索文章" />
        <button>搜索</button>
      </form>
      <div class="filter-row">
        <b>
          <SlidersHorizontal :size="14" />
          分区
        </b>
        <button :aria-pressed="!route.query.category" @click="filter({ category: '' })">
          全部
        </button>
        <button
          v-for="c in stats?.categories"
          :key="c.category"
          :aria-pressed="route.query.category === c.category"
          @click="filter({ category: c.category })"
        >
          {{ c.category }}
        </button>
      </div>
      <div class="filter-row">
        <b>标签</b>
        <button
          v-for="[tag, count] in stats?.tags.filter(
            ([tag], index) => expanded || index < 16 || route.query.tag === tag,
          )"
          :key="tag"
          :aria-pressed="route.query.tag === tag"
          @click="filter({ tag: route.query.tag === tag ? '' : tag })"
        >
          # {{ tag }} · {{ count }}
        </button>
        <button
          v-if="stats && stats.tags.length > 16"
          :aria-expanded="expanded"
          @click="expanded = !expanded"
        >
          {{ expanded ? '收起' : '全部标签' }}
        </button>
      </div>
    </section>
    <section class="stream">
      <div class="tabs">
        <button :class="{ on: route.query.sort !== 'popular' }" @click="filter({ sort: '' })">
          最新发布
        </button>
        <button
          :class="{ on: route.query.sort === 'popular' }"
          @click="filter({ sort: 'popular' })"
        >
          热门文章
        </button>
        <span v-if="data">{{ data.count }} 篇文章</span>
      </div>
      <p v-if="error" class="error" role="alert">
        {{ error }}
        <button @click="reload">重新加载</button>
      </p>
      <p v-else-if="loading" class="empty loading-state" role="status">正在读取…</p>
      <PostList v-else-if="data" :data="data" @page="(n) => filter({ page: String(n) })" />
    </section>
  </div>
</template>
