<script setup lang="ts">
import OfficialBadge from './components/OfficialBadge.vue'
import { ref, watch, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Compass,
  Bookmark,
  UsersRound,
  NotebookPen,
  Hash,
  ArrowUpRight,
  Activity,
  Layers3,
  Radio,
  Flame,
  Clock3,
  ChevronRight,
  Globe2,
} from 'lucide-vue-next'
import {
  api,
  readable,
  user,
  blogPath,
  visitRecorded,
  type BlogProfile,
  type Page,
  type Post,
  type Stats,
  type Site,
} from './api'
import Announcements from './components/Announcements.vue'
import Hero from './components/Hero.vue'
import PostList from './components/PostList.vue'
const route = useRoute(),
  router = useRouter(),
  data = ref<Page<Post>>(),
  stats = ref<Stats>(),
  authors = ref<BlogProfile[]>([]),
  sites = ref<Site[]>([]),
  error = ref(''),
  siteError = ref('')
const sections = [
  { id: '', text: '社区广场', icon: Compass },
  { id: 'following', text: '我的关注', icon: UsersRound },
  { id: 'saved', text: '我的收藏', icon: Bookmark },
  { id: 'mine', text: '我的文章', icon: NotebookPen },
]
function query(edit: Record<string, string>) {
  const q: Record<string, string> = {}
  for (const [k, v] of Object.entries({ ...route.query, page: '', ...edit }))
    if (v) q[k] = String(v)
  return { path: '/', query: q }
}
function scope(id: string) {
  const target = { path: '/', query: id ? { scope: id } : {} }
  if (id && !user.value) router.push('/auth')
  else router.push(target)
}
const uptime = computed(() => {
  const seconds = stats.value?.uptime_seconds || 0
  return (
    Math.floor(seconds / 86400) +
    '天 ' +
    [Math.floor(seconds / 3600) % 24, Math.floor(seconds / 60) % 60, seconds % 60]
      .map((v) => String(v).padStart(2, '0'))
      .join(':')
  )
})
function unsaved() {
  if (route.query.scope !== 'saved' || !data.value) return
  const page = data.value.items.length === 1 ? Math.max(1, data.value.page - 1) : data.value.page
  if (page !== data.value.page) router.replace(query({ page: String(page) }))
  else void load()
}
let version = 0
async function load() {
  if (route.path !== '/') return
  const token = ++version
  error.value = ''
  data.value = undefined
  sites.value = []
  authors.value = []
  try {
    const params = new URLSearchParams(Object.entries(route.query).map(([k, v]) => [k, String(v)]))
    const [posts, links, writers] = await Promise.all([
      api<Page<Post>>('articles/?' + params),
      route.query.q
        ? api<Page<Site>>('sites/?q=' + encodeURIComponent(String(route.query.q)))
        : null,
      route.query.q
        ? api<Page<BlogProfile>>('blogs/?q=' + encodeURIComponent(String(route.query.q)))
        : null,
    ])
    if (token === version) {
      authors.value = writers?.items || []
      data.value = posts
      sites.value = links?.items || []
    }
  } catch (e) {
    if (token === version) error.value = readable(e)
  }
}
watch(() => route.fullPath, load, { immediate: true })
watch(
  () => route.fullPath,
  async (_, __, onCleanup) => {
    if (route.path !== '/') return
    let active = true
    let tick: number | undefined
    onCleanup(() => {
      active = false
      window.clearInterval(tick)
    })
    try {
      await visitRecorded
      const overview = await api<Stats>('overview/')
      if (!active) return
      stats.value = overview
      siteError.value = ''
      const started = performance.now() - overview.uptime_seconds * 1000
      tick = window.setInterval(() => {
        if (stats.value && !document.hidden)
          stats.value.uptime_seconds = Math.floor((performance.now() - started) / 1000)
      }, 1000)
    } catch (e) {
      if (active) siteError.value = readable(e)
    }
  },
  { immediate: true },
)
</script>
<template>
  <div>
    <Hero v-if="!route.query.q" />
    <div class="community-grid" id="stream">
      <aside class="leftrail">
        <h3>社区导航</h3>
        <button
          v-for="s in sections"
          :key="s.id"
          class="rail-item"
          :class="{
            active:
              (route.query.scope || '') === s.id &&
              !route.query.category &&
              !route.query.tag &&
              !route.query.q,
          }"
          @click="scope(s.id)"
        >
          <component :is="s.icon" :size="17" />
          {{ s.text }}
        </button>
        <div class="rail-rule" />
        <h3>内容分区</h3>
        <RouterLink
          v-for="c in stats?.categories"
          :key="c.category"
          :to="{ path: '/', query: { category: c.category } }"
          class="rail-item"
          :class="{ active: route.query.category === c.category }"
        >
          <Hash :size="15" />
          {{ c.category }}
          <small>{{ c.count }}</small>
        </RouterLink>
      </aside>
      <section class="stream">
        <div class="stream-head">
          <div class="eyeline">
            <Radio :size="14" />
            COMMUNITY FEED
          </div>
          <h2>
            {{
              route.query.q
                ? '搜索 · ' + route.query.q
                : route.query.category ||
                  (route.query.tag
                    ? '# ' + route.query.tag
                    : sections.find((s) => s.id === route.query.scope)?.text) ||
                  '社区动态'
            }}
          </h2>
        </div>
        <section v-if="authors.length" class="search-authors">
          <h3>匹配的创作者</h3>
          <RouterLink v-for="a in authors.slice(0, 4)" :key="a.name" :to="blogPath(a.name)">
            {{ a.blog_title || a.nickname || a.name }}<OfficialBadge v-if="a.official" />
          </RouterLink>
          <RouterLink :to="{ path: '/blogs', query: { q: route.query.q } }">全部作者 →</RouterLink>
        </section>
        <div class="tabs">
          <RouterLink :class="{ on: route.query.sort !== 'popular' }" :to="query({ sort: '' })">
            <Clock3 :size="15" />
            最新发布
          </RouterLink>
          <RouterLink
            :class="{ on: route.query.sort === 'popular' }"
            :to="query({ sort: 'popular' })"
          >
            <Flame :size="15" />
            热门文章
          </RouterLink>
          <span v-if="data">{{ data.count }} 篇文章</span>
        </div>
        <p v-if="error" class="error" role="alert">
          {{ error }}
          <button @click="load">重新加载</button>
        </p>
        <PostList
          v-else-if="data"
          :data="data"
          @unsaved="unsaved"
          @page="(n) => router.push(query({ page: String(n) }))"
        />
        <p v-else class="empty loading-state" role="status">正在读取文章…</p>
        <div v-if="sites.length" class="panel">
          <h3>匹配的独立站点</h3>
          <a
            v-for="s in sites"
            :key="s.id"
            class="rail-item"
            :href="s.url"
            target="_blank"
            rel="noopener noreferrer"
          >
            {{ s.title }}
            <ArrowUpRight :size="16" />
          </a>
          <RouterLink :to="{ path: '/directory', query: { q: route.query.q } }">
            全部站点结果 →
          </RouterLink>
        </div>
      </section>
      <aside class="rightrail">
        <Announcements />
        <a
          class="directory-promo owner-blog"
          href="https://lamb-fish.github.io/"
          target="_blank"
          rel="noopener noreferrer"
        >
          <strong>站长博客</strong>
          <small>站长推荐 · 独立站点</small>
          <span>
            Lamb Fish
            <ArrowUpRight :size="15" />
          </span>
        </a>
        <section class="panel">
          <h3>
            <Activity :size="17" />
            社区概览
          </h3>
          <p v-if="siteError" class="error">{{ siteError }}</p>
          <div class="metrics" v-if="stats">
            <div>
              <b>{{ stats.articles }}</b>
              <small>社区文章</small>
            </div>
            <div>
              <b>{{ stats.members }}</b>
              <small>社区成员</small>
            </div>
            <div>
              <b>{{ stats.comments }}</b>
              <small>讨论留言</small>
            </div>
            <div>
              <b>{{ stats.sites }}</b>
              <small>独立站点</small>
            </div>
          </div>
          <div class="traffic" v-if="stats">
            <div :title="'自 ' + new Date(stats.counting_since).toLocaleString() + ' 开始统计'">
              页面访问量
              <b>{{ stats.views.toLocaleString() }}</b>
            </div>
            <div>
              本次运行
              <b>{{ uptime }}</b>
            </div>
          </div>
        </section>
        <section class="panel">
          <h3>
            <Layers3 :size="17" />
            热门标签
          </h3>
          <div class="tags">
            <RouterLink
              v-for="[tag] in stats?.tags.slice(0, 16)"
              :to="{ path: '/', query: { tag } }"
              :key="tag"
            >
              # {{ tag }}
            </RouterLink>
          </div>
        </section>
        <RouterLink to="/directory" class="directory-promo">
          <Globe2 :size="25" />
          <strong>独立博客导航</strong>
          <span>
            浏览站点
            <ChevronRight :size="14" />
          </span>
        </RouterLink>
      </aside>
    </div>
  </div>
</template>
