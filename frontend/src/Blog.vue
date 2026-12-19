<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, readable, user, type Post, type Page, type BlogProfile } from './api'
import BlogSurface from './themes/BlogSurface.vue'
import { Button } from './components/ui/button'
interface Blog extends BlogProfile {
  followers: number
  following: boolean
}
const route = useRoute(),
  router = useRouter(),
  name = String(route.params.name),
  endpoint = 'blogs/' + encodeURIComponent(name) + '/',
  blog = ref<Blog>(),
  data = ref<Page<Post>>(),
  error = ref(''),
  busy = ref(false)
async function posts(n: number) {
  try {
    data.value = await api<Page<Post>>(
      'articles/?author=' + encodeURIComponent(name) + '&page=' + n,
    )
  } catch (e) {
    error.value = readable(e)
  }
}
onMounted(async () => {
  try {
    blog.value = await api<Blog>(endpoint)
    await posts(1)
  } catch (e) {
    error.value = readable(e)
  }
})
async function follow() {
  if (!user.value) return router.push('/auth')
  busy.value = true
  try {
    blog.value = await api<Blog>(endpoint, blog.value?.following ? 'DELETE' : 'PUT')
  } catch (e) {
    error.value = readable(e)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <div class="subpage">
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-if="!blog && !error" role="status" class="loading-state empty">正在读取博客…</p>
    <BlogSurface v-if="blog" :profile="blog" :page="data" @page="posts">
      <template #actions>
        <span>{{ blog.followers }} 位关注者</span>
        <Button
          v-if="!user?.delegated && user?.name !== name"
          size="sm"
          :aria-pressed="blog.following"
          @click="follow"
          :disabled="busy"
        >
          {{ blog.following ? '取消关注' : '关注作者' }}
        </Button>
        <template v-else-if="user?.name === name">
          <RouterLink to="/account">编辑资料 ↗</RouterLink>
          <RouterLink to="/studio">创作中心 ↗</RouterLink>
        </template>
      </template>
    </BlogSurface>
  </div>
</template>
