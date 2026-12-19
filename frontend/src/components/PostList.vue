<script setup lang="ts">
import OfficialBadge from './OfficialBadge.vue'
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { Heart, Bookmark, MessageSquare, ChevronLeft, ChevronRight } from 'lucide-vue-next'
import { user, react, readable, date, blogPath, type Post, type Page } from '../api'
import Art from './Art.vue'
defineProps<{ data: Page<Post> }>()
const emit = defineEmits<{ page: [n: number]; unsaved: [] }>()
const router = useRouter(),
  pending = ref(new Set<number>()),
  error = ref('')
async function toggle(post: Post, action: 'like' | 'bookmark') {
  if (!user.value) return router.push('/auth')
  if (pending.value.has(post.id)) return
  pending.value.add(post.id)
  error.value = ''
  try {
    await react(post, action)
    if (action === 'bookmark' && !post.saved) emit('unsaved')
  } catch (e) {
    error.value = readable(e)
  } finally {
    pending.value.delete(post.id)
  }
}
</script>
<template>
  <p v-if="error" role="alert" class="error">{{ error }}</p>
  <div v-if="data.items.length" class="articles">
    <article v-for="p in data.items" :key="p.id" class="article-row">
      <div class="rowtext">
        <div class="eyeline">
          <RouterLink :to="{ path: '/', query: { category: p.category } }" class="category">
            {{ p.category }}
          </RouterLink><OfficialBadge v-if="p.author_official" />
          <span v-if="p.visibility !== 'public'" class="muted">草稿</span>
        </div>
        <RouterLink class="rowtitle" :to="'/articles/' + p.id">{{ p.title }}</RouterLink>
        <p>{{ p.excerpt.split('\n')[0] }}</p>
        <div class="meta">
          <RouterLink :to="blogPath(p.author)">
            <img v-if="p.author_avatar_url" :src="p.author_avatar_url" alt="" class="avatar" />
            <i v-else class="avatar">{{ (p.author_nickname || p.author).slice(0, 1) }}</i>
            {{ p.author_nickname || p.author }}
          </RouterLink>
          <span>·</span>
          <time>{{ date(p.published_at || p.created) }}</time>
          <template v-if="p.visibility === 'public' && !user?.delegated">
            <button
              class="quick-action"
              :aria-label="p.liked ? '取消点赞' : '点赞'"
              :aria-pressed="p.liked"
              :disabled="pending.has(p.id)"
              @click="toggle(p, 'like')"
            >
              <Heart :size="14" />
              {{ p.likes }}
            </button>
            <button
              class="quick-action"
              :aria-label="p.saved ? '取消收藏' : '收藏'"
              :aria-pressed="p.saved"
              :disabled="pending.has(p.id)"
              @click="toggle(p, 'bookmark')"
            >
              <Bookmark :size="14" />
            </button>
          </template>
          <span>
            <MessageSquare :size="13" />
            {{ p.comments }}
          </span>
        </div>
      </div>
      <RouterLink class="thumb" :to="'/articles/' + p.id" :aria-label="p.title">
        <img v-if="p.cover_url" :src="p.cover_url" alt="" class="post-thumb" loading="lazy" />
        <Art v-else :category="p.category" />
      </RouterLink>
    </article>
  </div>
  <div v-else class="empty" role="status">
    <img src="../assets/mascot-empty-290.webp" width="145" height="109" alt="" />
    暂无符合条件的文章。
  </div>
  <div class="pager" v-if="data.count > 12">
    <button :disabled="data.page === 1" @click="$emit('page', data.page - 1)">
      <ChevronLeft :size="16" />
      上一页
    </button>
    <span>{{ data.page }} / {{ Math.ceil(data.count / 12) }}</span>
    <button :disabled="data.page * 12 >= data.count" @click="$emit('page', data.page + 1)">
      下一页
      <ChevronRight :size="16" />
    </button>
  </div>
</template>
