import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import Home from './Home.vue'
import './style.css'
import './collection.css'
import './community.css'
import './polish.css'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: Home },
    { path: '/directory', component: () => import('./Directory.vue') },
    { path: '/articles/:id(\\d+)', component: () => import('./Reading.vue') },
    { path: '/write/:id(\\d+)?', component: () => import('./Editor.vue'), meta: { auth: true } },
    { path: '/docs', component: () => import('./ApiDocs.vue') },
    { path: '/explore', component: () => import('./Explore.vue') },
    { path: '/blogs', component: () => import('./Plaza.vue') },
    { path: '/studio', component: () => import('./Studio.vue'), meta: { auth: true } },
    { path: '/blogs/:name', component: () => import('./Blog.vue') },
    { path: '/security', component: () => import('./Security.vue'), meta: { auth: true } },
    { path: '/private', component: () => import('./Private.vue'), meta: { auth: true } },
    { path: '/account', component: () => import('./Account.vue'), meta: { auth: true } },
    { path: '/admin', component: () => import('./Admin.vue'), meta: { auth: true, console: true } },
    { path: '/auth', component: () => import('./Auth.vue') },
    { path: '/:pathMatch(.*)*', component: () => import('./Missing.vue') },
  ],
  scrollBehavior(to, from, saved) {
    if (saved) return saved
    if (to.path !== from.path) return { top: 0 }
  },
})
import { boot, user, recordVisit } from './api'
let ready: Promise<void> | undefined
router.beforeEach(async (to) => {
  ready ??= boot().catch(() => {
    ready = undefined
  })
  if (to.meta.auth || to.path === '/auth') await ready
  if (to.meta.auth && !user.value) return { path: '/auth' }
  if (user.value?.delegated && ['/security', '/admin', '/private', '/auth'].includes(to.path))
    return { path: '/studio' }
})
router.afterEach((to, from, failure) => {
  if (failure || !to.matched.length || to.meta.console || ['/docs', '/docs/'].includes(to.path))
    return
  if (to.matched[0].path.includes('pathMatch')) return
  if (from.matched.length && to.fullPath.split('#')[0] === from.fullPath.split('#')[0]) return
  recordVisit(ready)
})
window.addEventListener('storage', event => {
  if (event.key === 'hub-identity-change') window.location.reload()
})
window.addEventListener('pageshow', event => {
  if (event.persisted) window.location.reload()
})
createApp(App).use(router).mount('#app')
