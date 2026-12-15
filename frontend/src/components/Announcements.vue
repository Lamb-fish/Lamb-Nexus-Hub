<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Megaphone } from 'lucide-vue-next'
import { api, date, type Page, readable } from '../api'
interface Notice {
  id: number
  title: string
  text: string
  updated: string
}
const data = ref<Page<Notice>>(),
  error = ref('')
async function load(n = 1) {
  try {
    data.value = await api<Page<Notice>>('announcements/?page=' + n)
  } catch (e) {
    error.value = readable(e)
  }
}
onMounted(() => load())
</script>
<template>
  <section v-if="data?.count || error" class="panel announcements">
    <h3>
      <Megaphone :size="16" />
      社区公告
    </h3>
    <p v-if="error">{{ error }}</p>
    <details v-for="a in data?.items" :key="a.id">
      <summary>{{ a.title }}</summary>
      <p>{{ a.text }}</p>
      <small>{{ date(a.updated) }}</small>
    </details>
    <div class="pager" v-if="data && data.count > 12">
      <button :disabled="data.page === 1" @click="load(data.page - 1)">上一页</button>
      <button :disabled="data.page * 12 >= data.count" @click="load(data.page + 1)">下一页</button>
    </div>
  </section>
</template>
