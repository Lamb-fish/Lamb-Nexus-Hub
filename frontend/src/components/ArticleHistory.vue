<script setup lang="ts">
import { ref } from 'vue'
import { api, readable, type Page, type ArticleForm } from '../api'
interface Entry {
  number: number
  saved: string
  title: string
  visibility: string
}
const props = defineProps<{ id: number; version: number }>()
const emit = defineEmits<{ restore: [draft: ArticleForm] }>()
const history = ref<Page<Entry>>(),
  selected = ref<ArticleForm & Entry>(),
  error = ref(''),
  busy = ref(false)
const path = 'articles/' + props.id + '/versions/'
async function list(n: number) {
  busy.value = true
  error.value = ''
  try {
    history.value = await api<Page<Entry>>(path + '?page=' + n)
  } catch (e) {
    error.value = readable(e)
  } finally {
    busy.value = false
  }
}
async function inspect(n: number) {
  busy.value = true
  error.value = ''
  selected.value = undefined
  try {
    selected.value = await api<ArticleForm & Entry>(path + n + '/')
  } catch (e) {
    error.value = readable(e)
  } finally {
    busy.value = false
  }
}
function opened(event: Event) {
  if ((event.target as HTMLDetailsElement).open && !history.value) list(1)
}
</script>
<template>
  <details class="history-box" @toggle="opened">
    <summary>版本历史 · 当前 v{{ version }}</summary>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <template v-if="history"
      ><p v-if="!history.count" class="muted">首次修改后，这里会保留之前的版本。</p>
      <button
        v-for="r in history.items"
        :key="r.number"
        type="button"
        class="revision-row"
        :disabled="busy"
        @click="inspect(r.number)"
      >
        <b>v{{ r.number }}</b
        ><span>{{ r.title }}</span
        ><small
          >{{ r.visibility === 'public' ? '公开' : '草稿' }} ·
          {{ new Date(r.saved).toLocaleString('zh-CN') }}</small
        >
      </button>
      <div v-if="history.count > 12" class="pager">
        <button
          type="button"
          :disabled="busy || history.page === 1"
          @click="list(history.page - 1)"
        >
          上一页</button
        ><button
          type="button"
          :disabled="busy || history.page * 12 >= history.count"
          @click="list(history.page + 1)"
        >
          下一页
        </button>
      </div></template
    >
    <div v-if="selected" class="revision-preview">
      <strong>v{{ selected.number }} · {{ selected.title }}</strong>
      <p>{{ selected.category }} · {{ selected.tags.join(' / ') }}</p>
      <pre>{{ selected.body }}</pre>
      <button type="button" class="text-btn" @click="emit('restore', selected)">
        恢复到编辑器
      </button>
    </div>
  </details>
</template>
