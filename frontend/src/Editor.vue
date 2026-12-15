<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { MdEditor, config, type UploadImgCallBack, type ToolbarNames } from 'md-editor-v3'
import { markdownProps } from './markdown'
import Cropper from 'cropperjs'
import 'cropperjs/dist/cropper.css'
import { importMarkdown, exportMarkdown } from './articleFiles'
import ArticleHistory from './components/ArticleHistory.vue'
import { api, readable, user, dark, type FullPost, type ArticleForm } from './api'
import { Button } from './components/ui/button'
config({ editorExtensions: { cropper: { instance: Cropper } } })
const vocabulary = ref<{ categories: string[]; tags: string[] }>({ categories: [], tags: [] })
onMounted(async () => {
  try {
    vocabulary.value = await api('vocabulary/')
  } catch (e) {
    error.value = readable(e)
  }
})
const route = useRoute(),
  router = useRouter(),
  id = Number(route.params.id),
  title = ref(''),
  body = ref(''),
  category = ref('开发手记'),
  tags = ref(''),
  visibility = ref<'draft' | 'public'>('draft'),
  cover = ref<string | null>(null),
  version = ref(1),
  uploading = ref(0),
  notice = ref(''),
  busy = ref(false),
  ready = ref(!id),
  error = ref('')
const tools: ToolbarNames[] = [
  'bold',
  'italic',
  'title',
  'quote',
  'unorderedList',
  'orderedList',
  'code',
  'link',
  'image',
  'table',
  'mermaid',
  'katex',
  'revoke',
  'next',
  'preview',
]
onMounted(async () => {
  if (!id) return
  try {
    const a = await api<FullPost>('articles/' + id + '/')
    if (a.author !== user.value?.name) throw Error('仅作者可以编辑')
    populate(a)
    version.value = a.version
    ready.value = true
  } catch (e) {
    error.value = readable(e)
  }
})
function populate(a: ArticleForm) {
  title.value = a.title
  body.value = a.body
  category.value = a.category
  tags.value = a.tags.join('，')
  cover.value = a.cover
  visibility.value = a.visibility
}
function restore(a: ArticleForm) {
  if (!confirm('将历史版本载入编辑器？当前未保存的修改将被替换。')) return
  populate({ ...a, visibility: 'draft' })
  notice.value = '历史版本已载入。保存草稿或发布后才会创建新版本。'
}
async function readFile(event: Event) {
  const input = event.target as HTMLInputElement,
    file = input.files?.[0]
  input.value = ''
  if (!file) return
  error.value = ''
  try {
    const imported = await importMarkdown(file)
    if (body.value && !confirm('用导入文件替换当前编辑器中的正文？')) return
    body.value = imported
    if (!title.value) title.value = file.name.replace(/\.(md|markdown)$/i, '').slice(0, 140)
    notice.value = 'Markdown 已导入，可以继续编辑。'
  } catch (e) {
    error.value = readable(e)
  }
}
async function upload(file: File) {
  if (file.size > 4 * 1024 * 1024) throw Error('文章图片最多 4 MiB')
  const form = new FormData()
  form.append('image', file)
  return api<{ id: string; url: string }>('article-images/', 'POST', form)
}
async function coverFile(event: Event) {
  const input = event.target as HTMLInputElement,
    file = input.files?.[0]
  input.value = ''
  if (!file) return
  uploading.value++
  error.value = ''
  try {
    cover.value = (await upload(file)).id
  } catch (e) {
    error.value = readable(e)
  } finally {
    uploading.value--
  }
}
async function insertImages(files: File[], done: UploadImgCallBack) {
  uploading.value++
  error.value = ''
  try {
    const urls: string[] = []
    for (const file of files) urls.push((await upload(file)).url)
    done(urls)
  } catch (e) {
    error.value = readable(e)
  } finally {
    uploading.value--
  }
}
async function save() {
  if (busy.value || uploading.value || !ready.value) return
  busy.value = true
  error.value = ''
  try {
    const a = await api<{ id: number }>(
      id ? 'articles/' + id + '/' : 'articles/',
      id ? 'PUT' : 'POST',
      {
        title: title.value,
        body: body.value,
        category: category.value,
        tags: [
          ...new Set(
            tags.value
              .split(/[,，]/)
              .map((t) => t.trim())
              .filter(Boolean),
          ),
        ],
        visibility: visibility.value,
        cover: cover.value,
        ...(id ? { base_version: version.value } : {}),
      },
    )
    await router.push('/articles/' + a.id)
  } catch (e) {
    error.value = readable(e)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <div class="subpage">
    <div class="eyeline">WRITING STUDIO</div>
    <h1>{{ id ? '编辑文章' : '写文章' }}</h1>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="!ready && !error" class="loading-state" role="status">正在读取文章…</p>
    <form v-if="ready" class="editor-form" @submit.prevent="save">
      <label>
        标题
        <input required maxlength="140" v-model="title" placeholder="给文章起个标题" />
      </label>
      <div class="form-row">
        <label>
          分类
          <input aria-label="分类" required maxlength="48" list="categories" v-model="category" />
          <datalist id="categories">
            <option v-for="c in vocabulary.categories" :key="c">
              {{ c }}
            </option>
          </datalist>
        </label>
        <label>
          标签
          <input placeholder="多个标签用逗号分隔" list="tag-options" v-model="tags" />
          <datalist id="tag-options">
            <option v-for="tag in vocabulary.tags" :key="tag" :value="tag" />
          </datalist>
        </label>
        <label>
          可见性
          <select v-model="visibility">
            <option value="draft">草稿</option>
            <option value="public">公开</option>
          </select>
        </label>
      </div>
      <div class="asset-tools">
        <label>
          文章封面
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            :disabled="busy || !!uploading"
            @change="coverFile"
          />
        </label>
        <template v-if="cover">
          <img :src="'/api/article-images/' + cover + '/'" alt="封面预览" />
          <button type="button" @click="cover = null">移除封面</button>
        </template>
        <label>
          导入 Markdown
          <input type="file" accept=".md,.markdown" @change="readFile" />
        </label>
        <Button
          variant="outline"
          type="button"
          :disabled="!body"
          @click="exportMarkdown(title, body)"
        >
          导出 Markdown
        </Button>
      </div>
      <ArticleHistory v-if="id" :id="id" :version="version" @restore="restore" />
      <p v-if="notice" role="status">{{ notice }}</p>
      <span>Markdown 正文</span>
      <MdEditor
        v-model="body"
        :theme="dark ? 'dark' : 'light'"
        v-bind="markdownProps"
        @on-upload-img="insertImages"
        :toolbars="tools"
        no-prettier
        @on-save="save"
      />
      <div class="actions">
        <Button :disabled="busy || !!uploading || !body.trim()">
          {{ busy ? '保存中…' : visibility === 'public' ? '发布文章' : '保存文章' }}
        </Button>
      </div>
    </form>
  </div>
</template>
