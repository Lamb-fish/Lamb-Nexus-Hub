<script setup lang="ts">
import { ref, watch } from 'vue'
import { ArrowUpRight, Globe2, Search, Orbit, Star } from 'lucide-vue-next'
import { api, readable, user, type Site } from './api'
import { Button } from './components/ui/button'
import ReportButton from './components/ReportButton.vue'
import { useListing } from './useListing'
import banner from './assets/hero-banner-780.webp'
const { route, data, error, loading, filter, reload } = useListing<Site>('sites/')
const term = ref(''),
  open = ref(false),
  busy = ref(false),
  notice = ref(''),
  problem = ref('')
watch(
  () => route.query.q,
  (v) => (term.value = String(v || '')),
  { immediate: true },
)
const host = (url: string) => new URL(url).hostname
async function submit(event: Event) {
  const form = event.currentTarget as HTMLFormElement
  busy.value = true
  problem.value = ''
  notice.value = ''
  try {
    await api('sites/submit/', 'POST', new FormData(form))
    form.reset()
    open.value = false
    notice.value = '博客已提交，审核通过后会出现在导航和搜索结果中。'
  } catch (e) {
    problem.value = readable(e)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <div class="subpage collection">
    <div class="collection-title">
      <div>
        <div class="eyeline">
          <Globe2 :size="15" />
          BLOG DIRECTORY
        </div>
        <h1>独立博客导航</h1>
        <p class="subtitle">从这里出发，前往作者自己的互联网空间。</p>
      </div>
      <Button v-if="user && !user.delegated" @click="open = !open">{{ open ? '收起表单' : '提交博客' }}</Button>
      <RouterLink v-else-if="!user" to="/auth" class="write-link">登录后提交博客</RouterLink>
    </div>
    <p v-if="notice" role="status">{{ notice }}</p>
    <div class="form-card" v-if="open">
      <form @submit.prevent="submit">
        <div class="form-row">
          <label>
            博客名称
            <input name="title" required maxlength="100" />
          </label>
          <label>
            博客分类
            <input name="category" required maxlength="48" />
          </label>
          <label>
            博客网址
            <input name="url" type="url" placeholder="https://" required maxlength="200" />
          </label>
        </div>
        <label>
          博客简介
          <textarea name="description" required maxlength="300" />
        </label>
        <label>
          网站截图
          <input name="screenshot" required type="file" accept="image/png,image/jpeg,image/webp" />
        </label>
        <small>上传 PNG、JPEG 或 WebP，最多 4 MiB。审核通过后公开展示截图。</small>
        <p v-if="problem" role="alert" class="error">{{ problem }}</p>
        <Button :disabled="busy">提交审核</Button>
      </form>
    </div>
    <div class="directory-tools">
      <form @submit.prevent="filter({ q: term.trim() })" class="search-field">
        <Search :size="17" />
        <input
          v-model="term"
          aria-label="搜索独立站点"
          placeholder="搜索站名、分类、网址或简介"
          maxlength="100"
        />
        <button>搜索</button>
      </form>
      <div class="filter-row">
        <button
          :aria-pressed="!route.query.featured && !route.query.recommended"
          @click="filter({ featured: '', category: '', recommended: '' })"
        >
          全部站点
        </button>
        <button
          :aria-pressed="!!route.query.featured"
          @click="filter({ featured: '1', recommended: '' })"
        >
          精选推荐
        </button>
        <button
          :aria-pressed="!!route.query.recommended"
          @click="filter({ recommended: '1', featured: '' })"
        >
          站长推荐
        </button>
        <button v-if="route.query.category" @click="filter({ category: '' })">
          {{ route.query.category }} ×
        </button>
      </div>
    </div>
    <p v-if="error" class="error" role="alert">
      {{ error }}
      <button @click="reload">重新加载</button>
    </p>
    <p v-else-if="loading" class="empty loading-state" role="status">正在读取站点…</p>
    <div v-else class="site-grid">
      <article
        v-for="site in data?.items"
        :key="site.id"
        class="directory-entry"
        :class="{ 'owner-entry': site.owner_pick }"
      >
        <a class="site-card" :href="site.url" target="_blank" rel="noopener noreferrer nofollow">
          <div class="web-cover">
            <img
              v-if="site.cover_url || site.owner_pick"
              :src="site.cover_url || banner"
              alt=""
              loading="lazy"
            />
            <Orbit v-else :size="52" />
            <span v-if="site.featured || site.owner_pick || site.recommended">
              <Star :size="13" />
              {{ site.owner_pick || site.recommended ? '站长推荐' : '精选推荐' }}
            </span>
          </div>
          <div class="site-info">
            <small>
              {{ host(site.url) }}
              <ArrowUpRight :size="15" />
            </small>
            <h2>{{ site.title }}</h2>
            <p>{{ site.description }}</p>
          </div>
        </a>
        <button class="category" @click="filter({ category: site.category })">
          {{ site.category }}
        </button>
        <ReportButton v-if="user && !user.delegated" kind="site" :target="site.id" />
      </article>
    </div>
    <p v-if="!loading && data && !data.items.length" class="empty">没有找到匹配的站点。</p>
    <div v-if="data && data.count > 12" class="pager">
      <button :disabled="data.page === 1" @click="filter({ page: String(data.page - 1) })">
        上一页
      </button>
      <button
        :disabled="data.page * 12 >= data.count"
        @click="filter({ page: String(data.page + 1) })"
      >
        下一页
      </button>
    </div>
  </div>
</template>
