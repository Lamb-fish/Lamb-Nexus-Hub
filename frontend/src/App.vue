<script setup lang="ts">
import { ref, watchEffect, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Orbit,
  Search,
  Moon,
  Sun,
  PenLine,
  UserRound,
  Menu,
  X,
  ArrowUpRight,
} from 'lucide-vue-next'
import { user, dark, icpNumber } from './api'
import IdentityMenu from './components/IdentityMenu.vue'
import { Button } from './components/ui/button'
const route = useRoute(),
  router = useRouter(),
  search = ref(''),
  input = ref<HTMLInputElement>(),
  menu = ref(false)
const shortcutLabel = /Mac|iPhone|iPad/.test(navigator.platform) ? '⌘ K' : 'Ctrl K'
watchEffect(() => {
  document.documentElement.classList.toggle('dark', dark.value)
  document.documentElement.dataset.mode = dark.value ? 'dark' : 'light'
  localStorage.setItem('hub-mode', dark.value ? 'dark' : 'light')
})
watchEffect(() => {
  search.value = String(route.query.q || '')
  void route.fullPath
  menu.value = false
})
function find() {
  router.push({ path: '/', query: search.value.trim() ? { q: search.value.trim() } : {} })
  input.value?.blur()
}
function shortcut(e: KeyboardEvent) {
  if (input.value && (e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    input.value?.focus()
    input.value?.select()
  }
}
onMounted(() => window.addEventListener('keydown', shortcut))
onBeforeUnmount(() => window.removeEventListener('keydown', shortcut))
</script>
<template>
  <header v-if="!route.meta.console" class="mast">
    <div class="bar wrap">
      <RouterLink class="wordmark" to="/">
        <img class="mark" src="./assets/favicon-96.webp" width="36" height="36" alt="" />
        Lamb Nexus
        <b>Hub</b>
      </RouterLink>
      <nav class="topnav">
        <RouterLink to="/" :class="{ selected: route.path === '/' }">社区广场</RouterLink>
        <RouterLink to="/explore" active-class="selected">文章探索</RouterLink>
        <RouterLink to="/blogs" active-class="selected">博客广场</RouterLink>
        <RouterLink to="/directory" active-class="selected">博客导航</RouterLink>
      </nav>
      <form class="searchbar" @submit.prevent="find">
        <Search :size="16" />
        <input
          ref="input"
          aria-label="全局搜索"
          maxlength="100"
          v-model="search"
          placeholder="搜索社区…"
        />
        <kbd>{{ shortcutLabel }}</kbd>
      </form>
      <Button variant="ghost" size="icon" aria-label="切换深浅色" @click="dark = !dark">
        <Sun v-if="dark" :size="18" />
        <Moon v-else :size="18" />
      </Button>
      <RouterLink class="write-link" to="/write">
        <PenLine :size="15" />
        写文章
      </RouterLink>
      <IdentityMenu v-if="user?.role === 'admin' || user?.delegated" />
      <RouterLink v-else :to="user ? '/account' : '/auth'" class="authlink">
        <img v-if="user?.avatar_url" class="nav-avatar" :src="user.avatar_url" alt="" />
        <UserRound v-else :size="16" />
        {{ user?.nickname || user?.name || '登录' }}
      </RouterLink>
      <button class="mobile-menu" aria-label="导航菜单" :aria-expanded="menu" @click="menu = !menu">
        <component :is="menu ? X : Menu" :size="20" />
      </button>
    </div>
    <div v-if="menu" class="mobile-nav">
      <RouterLink to="/">社区广场</RouterLink>
      <RouterLink to="/explore">文章探索</RouterLink>
      <RouterLink to="/blogs">博客广场</RouterLink>
      <RouterLink to="/directory">博客导航</RouterLink>
      <RouterLink to="/studio">创作中心</RouterLink>
      <RouterLink :to="user ? '/account' : '/auth'">
        {{ user ? '账户设置' : '登录 / 注册' }}
      </RouterLink>
    </div>
  </header>
  <main :class="route.meta.console ? 'console-root' : 'wrap main'">
    <RouterView v-slot="{ Component, route: current }">
      <Transition v-if="Component" name="page" mode="out-in">
        <component :is="Component" :key="current.path" />
      </Transition>
    </RouterView>
  </main>
  <footer v-if="!route.meta.console" class="wrap foot">
    <span>
      <Orbit :size="15" />
      Lamb Nexus Hub
    </span>
    <RouterLink to="/studio">创作中心</RouterLink>
    <RouterLink to="/docs/">API 文档</RouterLink>
    <a href="https://lamb-fish.github.io/" target="_blank" rel="noopener noreferrer">
      站长博客
      <ArrowUpRight :size="14" />
    </a>
    <a v-if="icpNumber" href="https://beian.miit.gov.cn/" target="_blank" rel="noopener noreferrer">
      {{ icpNumber }}
    </a>
  </footer>
</template>
