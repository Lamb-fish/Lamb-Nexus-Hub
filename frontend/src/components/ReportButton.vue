<script setup lang="ts">
import { ref } from 'vue'
import { api, readable } from '../api'
import { Flag } from 'lucide-vue-next'
const props = defineProps<{ kind: 'article' | 'comment' | 'site'; target: number }>()
const dialog = ref<HTMLDialogElement>(),
  reason = ref(''),
  error = ref(''),
  busy = ref(false),
  sent = ref(false)
const title = '举报' + { article: '文章', site: '站点', comment: '评论' }[props.kind]
async function send() {
  if (busy.value) return
  busy.value = true
  try {
    await api('reports/', 'POST', { kind: props.kind, target: props.target, reason: reason.value })
    sent.value = true
    dialog.value?.close()
  } catch (e) {
    error.value = readable(e)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <button
    type="button"
    class="report-btn"
    :disabled="sent"
    :aria-label="title"
    @click="dialog?.showModal()"
  >
    <Flag :size="13" />
    {{ sent ? '已举报' : '举报' }}
  </button>
  <Teleport to="body">
    <dialog ref="dialog" class="report-dialog form-card" :aria-label="title">
      <h2>{{ title }}</h2>
      <form @submit.prevent="send">
        <label>
          举报原因
          <textarea
            required
            v-model="reason"
            maxlength="500"
            placeholder="请说明需要核查的具体内容"
          />
        </label>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <div class="actions">
          <button class="write-link" :disabled="busy || !reason.trim()">提交举报</button>
          <button type="button" @click="dialog?.close()">取消</button>
        </div>
      </form>
    </dialog>
  </Teleport>
</template>
