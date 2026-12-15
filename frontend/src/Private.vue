<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { api, readable, type Page } from './api'
interface Entry {
  id: number
  version: number
  updated?: string
}
interface Note {
  title: string
  summary: string
  body: string
}
const blank = (): Note => ({ title: '', summary: '', body: '' })
const form = ref(blank()),
  selection = ref<Entry>(),
  shown = ref(0),
  rows = ref<Page<Entry>>(),
  feedback = ref(''),
  busy = ref(false)
async function load(page = 1) {
  rows.value = await api<Page<Entry>>('private/?page=' + page)
}
async function run(task: () => Promise<void>) {
  if (busy.value) return
  busy.value = true
  feedback.value = ''
  try {
    await task()
  } catch (e) {
    feedback.value = readable(e)
  } finally {
    busy.value = false
  }
}
function reset() {
  selection.value = undefined
  shown.value = 0
  form.value = blank()
}
async function open(entry: Entry, n = entry.version) {
  const note = await api<Note>('private/' + entry.id + '/versions/' + n + '/')
  form.value = { title: note.title, summary: note.summary, body: note.body }
  selection.value = entry
  shown.value = n
}
async function save() {
  const entry = selection.value
  const saved = await api<Entry>(
    entry ? 'private/' + entry.id + '/' : 'private/',
    entry ? 'PUT' : 'POST',
    { ...form.value, base_version: entry?.version || 0 },
  )
  selection.value = saved
  shown.value = saved.version
  await load()
  feedback.value = '加密版本已保存'
}
async function remove() {
  if (!selection.value || !window.confirm('删除这篇私密文章及其全部版本？')) return
  await api('private/' + selection.value.id + '/', 'DELETE')
  reset()
  await load()
}
onMounted(() => run(() => load()))
</script>
<template>
  <section class="form-card workspace-card private-editor">
    <RouterLink class="backlink" to="/studio">← 创作中心</RouterLink>
    <h1>私密文章</h1>
    <p>标题、摘要和正文在服务端加密保存。此编辑器仅接受文本。</p>
    <RouterLink to="/security">前往账号安全中心重新认证</RouterLink>
    <p v-if="rows?.count === 0" class="muted">还没有私密文章，在下方写下第一篇。</p>
    <div class="actions vault-list">
      <button :aria-pressed="!selection" @click="reset" :disabled="busy">新建文章</button>
      <button
        v-for="r in rows?.items"
        :key="r.id"
        :aria-pressed="selection?.id === r.id"
        @click="run(() => open(r))"
        :disabled="busy"
      >
        #{{ r.id }} · v{{ r.version }}
      </button>
    </div>
    <div v-if="rows && rows.count > 12">
      <button :disabled="busy || rows.page === 1" @click="run(() => load(rows!.page - 1))">
        上一页
      </button>
      <button
        :disabled="busy || rows.page * 12 >= rows.count"
        @click="run(() => load(rows!.page + 1))"
      >
        下一页
      </button>
    </div>
    <div v-if="selection" class="actions">
      <span>版本 {{ shown }} / {{ selection.version }}</span>
      <button :disabled="busy || shown <= 1" @click="run(() => open(selection!, shown - 1))">
        上一版本
      </button>
      <button
        :disabled="busy || shown >= selection.version"
        @click="run(() => open(selection!, shown + 1))"
      >
        下一版本
      </button>
    </div>
    <p v-if="feedback" role="status">{{ feedback }}</p>
    <form v-if="rows" @submit.prevent="run(save)">
      <label>
        私密标题
        <input required :disabled="busy" v-model="form.title" maxlength="140" />
      </label>
      <label>
        摘要
        <textarea :disabled="busy" v-model="form.summary" maxlength="500" />
      </label>
      <label>
        正文
        <textarea required rows="12" :disabled="busy" v-model="form.body" maxlength="100000" />
      </label>
      <div class="actions">
        <button class="write-link" :disabled="busy">保存为新版本</button>
        <button v-if="selection" type="button" :disabled="busy" @click="run(remove)">
          删除文章
        </button>
      </div>
    </form>
    <p v-if="!rows && busy" class="loading-state">正在读取版本…</p>
  </section>
</template>
