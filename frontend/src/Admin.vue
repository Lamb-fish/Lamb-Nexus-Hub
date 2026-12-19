<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Orbit,
  PanelLeftClose,
  PanelLeftOpen,
  ChevronRight,
  RefreshCw,
  ExternalLink,
  Moon,
  Sun,
  X,
  ShieldCheck,
} from 'lucide-vue-next'
import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import { user, dark } from './api'
import { menu, type Tab, type Resource } from './admin/menu'
import IdentityMenu from './components/IdentityMenu.vue'
import Dashboard from './admin/Dashboard.vue'
import ManagementTable from './admin/ManagementTable.vue'
import './admin/admin.css'
const router = useRouter(),
  route = useRoute()
const compact = ref(matchMedia('(max-width: 760px)').matches)
const allowed = computed(() =>
  (Object.keys(menu) as Tab[]).filter(
    (k) => user.value?.role === 'admin' || !['members', 'announcements'].includes(k),
  ),
)
const active = computed<Tab>(() => allowed.value.find((k) => k === route.query.tab) || 'overview')
const tabs = ref<Tab[]>(['overview'])
const pane = ref<{ reload: () => void }>()
const strip = ref<HTMLElement>()
watch(
  active,
  async (k) => {
    if (!tabs.value.includes(k)) tabs.value.push(k)
    await nextTick()
    strip.value
      ?.querySelector('[aria-selected=true]')
      ?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
  },
  { immediate: true },
)
function select(tab: Tab, target?: number) {
  router.push({ path: '/admin', query: { tab, target } })
  if (matchMedia('(max-width:760px)').matches) compact.value = true
}
function close(tab: Tab) {
  const index = tabs.value.indexOf(tab)
  if (index < 1) return
  tabs.value.splice(index, 1)
  if (active.value === tab) select(tabs.value[index - 1])
}
</script>
<template>
  <div v-if="!user?.staff" class="subpage">
    <h1>需要管理权限</h1>
    <RouterLink to="/">返回社区</RouterLink>
  </div>
  <div v-else class="console" :class="{ compact }">
    <button v-if="!compact" class="nav-mask" aria-label="关闭菜单" @click="compact = true" />
    <aside class="console-side">
      <RouterLink class="console-brand" to="/" title="Lamb Nexus Hub">
        <Orbit :size="26" />
        <b>Lamb Nexus</b>
      </RouterLink>
      <nav aria-label="管理菜单">
        <button
          v-for="key in allowed"
          :key="key"
          :title="menu[key].label"
          :aria-label="menu[key].label"
          :aria-current="active === key ? 'page' : undefined"
          @click="select(key)"
        >
          <component :is="menu[key].icon" :size="18" />
          <span>{{ menu[key].label }}</span>
        </button>
      </nav>
      <a
        v-if="user.role === 'admin'"
        href="/maintenance/"
        target="_blank"
        rel="noopener noreferrer"
        title="Django 维护"
      >
        <ShieldCheck :size="18" />
        <span>Django 维护 ↗</span>
      </a>
    </aside>
    <div class="console-main">
      <header class="console-top">
        <button :aria-label="compact ? '展开侧栏' : '折叠侧栏'" @click="compact = !compact">
          <component :is="compact ? PanelLeftOpen : PanelLeftClose" :size="19" />
        </button>
        <nav aria-label="面包屑">
          <button @click="select('overview')">社区管理</button>
          <ChevronRight :size="14" />
          <strong>{{ menu[active].label }}</strong>
        </nav>
        <div class="top-tools">
          <button aria-label="刷新数据" @click="pane?.reload()"><RefreshCw :size="16" /></button>
          <button aria-label="切换深浅色" @click="dark = !dark">
            <component :is="dark ? Sun : Moon" :size="17" />
          </button>
          <RouterLink to="/" aria-label="返回社区">
            <ExternalLink :size="16" />
            <span>社区</span>
          </RouterLink>
          <IdentityMenu v-if="user.role === 'admin'" />
          <RouterLink v-else class="operator" to="/account">
            <b>{{ user.name.slice(0, 1).toUpperCase() }}</b>
            <span>{{ user.nickname || user.name }}</span>
          </RouterLink>
        </div>
      </header>
      <div class="console-tabs" ref="strip" role="tablist" aria-label="打开的页面">
        <div v-for="key in tabs" :key="key" :class="{ chosen: active === key }">
          <button role="tab" :aria-selected="active === key" @click="select(key)">
            <component :is="menu[key].icon" :size="14" />
            {{ menu[key].label }}
          </button>
          <button
            v-if="key !== 'overview'"
            :aria-label="'关闭' + menu[key].label"
            @click="close(key)"
          >
            <X :size="13" />
          </button>
        </div>
      </div>
      <div class="console-body">
        <KeepAlive :max="9">
          <Dashboard v-if="active === 'overview'" ref="pane" @select="select" />
          <ManagementTable
            v-else
            :key="active"
            ref="pane"
            :resource="active as Resource"
            :target="Number(route.query.target) || undefined"
            @select="select"
          />
        </KeepAlive>
      </div>
    </div>
  </div>
</template>
