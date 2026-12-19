<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import { useRoute } from 'vue-router'
import { BadgeCheck, ChevronDown, CircleUserRound, PenLine, Settings2, Undo2 } from 'lucide-vue-next'
import { api, blogPath, readable, user, type User } from '../api'

type Column = Pick<User, 'id' | 'name' | 'nickname' | 'avatar_url'>
const route = useRoute()
const open = ref(false), busy = ref(false), loading = ref(false), error = ref('')
const root = ref<HTMLElement>(), toggle = ref<HTMLButtonElement>()
const columns = ref<Column[]>([])
function close() { open.value = false }
function outside(e: Event) {
  if (!root.value?.contains(e.target as Node)) close()
}
watch(() => route.fullPath, close)
onMounted(() => document.addEventListener('pointerdown', outside))
onBeforeUnmount(() => document.removeEventListener('pointerdown', outside))
async function show() {
  open.value = !open.value
  if (!open.value) return
  error.value = ''
  columns.value = []
  loading.value = true
  try {
    columns.value = await api<Column[]>('identity/')
  } catch (e) {
    error.value = readable(e)
  } finally {
    loading.value = false
  }
}
async function operate(column: number | null) {
  if (busy.value) return
  if (['/write', '/private', '/account'].some(path => route.path.startsWith(path)) &&
      !window.confirm('切换后将离开此页，未保存的更改会丢失。继续切换？')) return
  busy.value = true
  error.value = ''
  try {
    const data = await api<{ user: User }>('identity/', 'POST', { column })
    // Destroy the previous identity's cached pages and in-memory form state.
    try {
      localStorage.setItem('hub-identity-change', String(Date.now()))
    } catch {
      // A restricted browser can disable storage. Session and CSRF rotation still apply.
    }
    window.location.replace(blogPath(data.user.name))
  } catch (e) {
    busy.value = false
    error.value = readable(e)
    open.value = true
  }
}
</script>

<template>
  <div ref="root" class="identity-menu" v-if="user" @keydown.esc="close(); toggle?.focus()">
    <button ref="toggle" class="identity-trigger" :aria-expanded="open" aria-label="切换官方栏目身份" @click="show">
      <img v-if="user.avatar_url" :src="user.avatar_url" alt="" />
      <CircleUserRound v-else :size="23" />
      <span>{{ user.nickname || user.name }}</span>
      <ChevronDown :size="14" />
    </button>
    <div v-if="open" class="identity-pop" aria-label="栏目运营身份">
      <strong>{{ user.delegated ? '当前运营身份' : '个人身份' }}</strong>
      <div class="current">{{ user.nickname || user.name }} · @{{ user.name }}</div>
      <button v-if="user.delegated" :disabled="busy" class="return" @click="operate(null)">
        <Undo2 :size="16" />返回个人身份
      </button>
      <div class="shortcuts">
        <RouterLink to="/account"><Settings2 :size="15" />{{ user.delegated ? '栏目设置' : '账号设置' }}</RouterLink>
        <RouterLink to="/studio"><PenLine :size="15" />创作中心</RouterLink>
      </div>
      <RouterLink v-if="!user.delegated" to="/admin">管理员工作台</RouterLink>
      <strong class="section"><BadgeCheck :size="15" />切换官方栏目</strong>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <RouterLink v-if="error && !user.delegated" to="/security">前往重新认证</RouterLink>
      <p v-if="loading">正在读取栏目…</p>
      <p v-else-if="!error && !columns.length">暂无可用栏目</p>
      <button v-for="c in columns" :key="c.id" :disabled="busy || user.id === c.id"
        :class="{ selected: user.id === c.id }" @click="operate(c.id)">
        <img v-if="c.avatar_url" :src="c.avatar_url" alt="" />
        <CircleUserRound v-else :size="24" />
        <span>{{ c.nickname }}<small>@{{ c.name }}</small></span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.identity-menu { position:relative; color:var(--ink); font-size:13px }
.identity-menu :is(button,a,strong) { display:flex; align-items:center; gap:8px; text-align:left }
.identity-trigger span { max-width:125px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
.identity-menu img { width:29px; height:29px; border-radius:50%; object-fit:cover; flex:none }
.identity-pop { position:absolute; right:0; top:calc(100% + 12px); z-index:55; width:min(300px,92vw);
  padding:12px; background:var(--surface); border:1px solid var(--line); border-radius:16px;
  box-shadow:0 16px 44px #18223826; max-height:calc(100dvh - 90px); overflow-y:auto; overflow-wrap:anywhere }
.identity-pop :is(button,a,strong,p,.current) { padding:7px 9px; border-radius:9px }
.identity-pop :is(button,a) { width:100%; font-weight:500 }
.identity-pop :is(button:hover,a:hover,.return,.selected) { background:var(--tint); color:var(--accent) }
.identity-pop .section { border-top:1px solid var(--line); border-radius:0; margin-top:8px; padding-top:12px }
.current,small { color:var(--muted); display:block; font-size:12px }
.shortcuts { display:flex; margin-top:4px }
@media(max-width:1100px){ .identity-trigger span {display:none} }
@media(max-width:760px){ .identity-pop {position:fixed; top:60px; right:10px} .identity-trigger svg:last-child {display:none} }
</style>
