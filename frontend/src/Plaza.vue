<script setup lang="ts">
import OfficialBadge from './components/OfficialBadge.vue'
import { ref, watch } from 'vue'
import { Feather, ArrowUpRight, NotebookText, UsersRound, Search } from 'lucide-vue-next'
import { api, user, readable, blogPath, type BlogProfile } from './api'
import { useListing } from './useListing'
interface Author extends BlogProfile {
  following: boolean
  posts: number
  followers: number
}
const { route, data, error, loading, filter, reload } = useListing<Author>('blogs/')
const term = ref(''),
  pending = ref(new Set<string>())
async function follow(author: Author) {
  if (pending.value.has(author.name)) return
  pending.value.add(author.name)
  try {
    const result = await api<Pick<Author, 'following' | 'followers'>>(
      'blogs/' + encodeURIComponent(author.name) + '/',
      author.following ? 'DELETE' : 'PUT',
    )
    author.following = result.following
    author.followers = result.followers
  } catch (e) {
    error.value = readable(e)
  } finally {
    pending.value.delete(author.name)
  }
}
watch(
  () => route.query.q,
  (v) => (term.value = String(v || '')),
  { immediate: true },
)
</script>
<template>
  <div class="subpage collection">
    <div class="collection-title">
      <div>
        <div class="eyeline">
          <Feather :size="15" />
          COMMUNITY BLOGS
        </div>
        <h1>博客广场</h1>
        <p class="subtitle">发现社区里的写作者，走进他们的个人博客。</p>
      </div>
      <span class="formula" aria-hidden="true">λ</span>
    </div>
    <form class="search-field" @submit.prevent="filter({ q: term.trim() })">
      <Search :size="17" />
      <input v-model="term" aria-label="搜索作者" placeholder="按博客标题、作者或简介查找" />
      <button>搜索</button>
    </form>
    <p v-if="error" class="error" role="alert">
      {{ error }}
      <button @click="reload">重新加载</button>
    </p>
    <p v-else-if="loading" class="empty loading-state" role="status">正在读取博客…</p>
    <template v-else-if="data">
      <div class="site-grid">
        <article v-for="b in data.items" class="creator" :key="b.name">
          <RouterLink class="site-card author-card" :to="blogPath(b.name)">
            <div class="author-banner blog-cover" :data-theme="b.theme">
              <img v-if="b.background_url" class="cover-photo" :src="b.background_url" alt="" />
              <span>{{ b.theme.toUpperCase() }}</span>
              <ArrowUpRight :size="22" />
            </div>
            <div class="site-info">
              <img v-if="b.avatar_url" :src="b.avatar_url" class="author-avatar" alt="" />
              <i v-else class="author-avatar">{{ (b.nickname || b.name).slice(0, 1) }}</i>
              <h2>{{ b.blog_title || b.nickname || b.name }}<OfficialBadge v-if="b.official" /></h2>
              <small v-if="b.blog_title">{{ b.nickname || b.name }}</small>
              <p>{{ b.bio || '社区写作者' }}</p>
              <div class="meta">
                <span>
                  <NotebookText :size="14" />
                  {{ b.posts }} 篇文章
                </span>
                <span>
                  <UsersRound :size="14" />
                  {{ b.followers }} 位关注者
                </span>
              </div>
            </div>
          </RouterLink>
          <button
            v-if="user && !user.delegated && user.name !== b.name"
            class="follow-toggle"
            :disabled="pending.has(b.name)"
            :aria-pressed="b.following"
            @click="follow(b)"
          >
            {{ b.following ? '取消关注' : '关注作者' }}
          </button>
        </article>
      </div>
      <p v-if="!data.items.length" class="empty">没有匹配的公开博客。</p>
      <div v-if="data.count > 12" class="pager">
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
    </template>
  </div>
</template>
