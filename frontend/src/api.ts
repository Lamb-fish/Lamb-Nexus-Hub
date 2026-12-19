import { ref } from 'vue'
export interface BlogProfile {
  official?: boolean
  name: string
  nickname: string
  bio: string
  theme: string
  blog_title: string
  accent: string
  background_url: string
  github_url: string
  blog_url: string
  avatar_url: string
}
export interface User extends BlogProfile {
  delegated?: boolean
  id: number
  role: 'member' | 'moderator' | 'admin'
  staff: boolean
  two_factor: boolean
}
export interface Post {
  author_official?: boolean
  id: number
  title: string
  category: string
  tags: string[]
  author: string
  author_nickname: string
  author_avatar_url: string
  visibility: 'public' | 'draft'
  version: number
  cover_url: string
  published_at: string | null
  created: string
  updated: string
  excerpt: string
  likes: number
  comments: number
  liked: boolean
  saved: boolean
}
export type ArticleForm = Pick<Post, 'title' | 'category' | 'tags' | 'visibility'> & {
  body: string
  cover: string | null
}
export interface FullPost extends Post {
  body: string
  verified: boolean
  signature: string
  public_key: string
  author_id: number
  cover: string | null
}
export interface Page<T> {
  count: number
  page: number
  items: T[]
}
export interface Site {
  status: 'approved' | 'pending' | 'rejected'
  featured: boolean
  recommended: boolean
  cover_url: string
  owner_pick: boolean
  id: number
  title: string
  url: string
  description: string
  category: string
}
export interface Stats {
  views: number
  counting_since: string
  uptime_seconds: number
  articles: number
  members: number
  sites: number
  comments: number
  categories: { category: string; count: number }[]
  tags: [string, number][]
}
export const user = ref<User | null>(null)
export const icpNumber = ref('')
export const dark = ref(localStorage.getItem('hub-mode') === 'dark')
let csrf = ''
function describe(data: unknown): string {
  if (typeof data === 'string') return data
  if (Array.isArray(data)) return data.map(describe).join('，')
  if (data && typeof data === 'object')
    return Object.entries(data)
      .map(([k, v]) => (k === 'detail' ? describe(v) : k + ' · ' + describe(v)))
      .join('；')
  return '请求失败'
}
export async function api<T>(path: string, method = 'GET', data?: unknown): Promise<T> {
  const res = await fetch('/api/' + path, {
    method,
    credentials: 'same-origin',
    cache: 'no-store',
    headers:
      data instanceof FormData
        ? { 'X-CSRFToken': csrf }
        : { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
    body: data instanceof FormData ? data : data === undefined ? undefined : JSON.stringify(data),
  })
  if (res.status === 204) return undefined as T
  const json = await res.json().catch(() => ({ detail: '服务暂时不可用，请稍后重试' }))
  if (!res.ok) {
    if (res.status === 404) throw new Error('内容不存在或当前账号无权访问。')
    if (res.status === 413) throw new Error('上传内容过大，请压缩后重试。')
    throw new Error(describe(json))
  }
  if (json.csrf) csrf = json.csrf
  return json
}
export async function boot() {
  const session = await api<{ user: User | null; icp_number?: string }>('session/')
  user.value = session.user
  icpNumber.value = session.icp_number ?? ''
}
export const date = (value: string) =>
  new Date(value).toLocaleDateString('zh-CN', { year: 'numeric', month: 'short', day: 'numeric' })
export const readable = (e: unknown) => (e instanceof Error ? e.message : '操作失败')
export const blogPath = (name: string) => '/blogs/' + encodeURIComponent(name)
export const ownerUrl = 'https://lamb-fish.github.io/'
export let visitRecorded = Promise.resolve()
export function recordVisit(ready?: Promise<void>) {
  visitRecorded = Promise.resolve(ready)
    .then(() => api<void>('visits/', 'POST'))
    .catch(() => undefined)
}

export async function react(post: Post, action: 'like' | 'bookmark') {
  const on = action === 'like' ? post.liked : post.saved
  const result = await api<{ active: boolean; count: number }>(
    'articles/' + post.id + '/' + action + '/',
    on ? 'DELETE' : 'PUT',
  )
  if (action === 'like') {
    post.liked = result.active
    post.likes = result.count
  } else post.saved = result.active
}
