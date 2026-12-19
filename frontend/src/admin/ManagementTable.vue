<script setup lang="ts">
import { computed, onActivated, onDeactivated, ref } from 'vue'
import {
  ElButton,
  ElTable,
  ElTableColumn,
  ElPagination,
  ElDialog,
  ElInput,
  ElMessage,
  ElMessageBox,
} from 'element-plus'
import { Search, Plus } from 'lucide-vue-next'
import { api, user, readable, type Page } from '../api'
import { menu, time, type Resource } from './menu'

const props = defineProps<{ resource: Resource; target?: number }>()
defineEmits<{ select: [tab: Resource, target: number] }>()
const kind = props.resource
const root = kind === 'sites' ? 'sites/' : 'admin/' + kind + '/'
const labels: Record<string, string> = {
  admin: '管理员',
  moderator: '版主',
  member: '成员',
  pending: '待处理',
  dismissed: '已驳回',
  resolved: '已处理',
  article: '文章',
  site: '站点',
  comment: '评论',
  category: '分类',
  tag: '标签',
}
const destinations: Record<string, Resource> = {
  article: 'articles',
  comment: 'comments',
  site: 'sites',
}
const placeholders: Record<Resource, string> = {
  articles: '标题、作者、正文或分类',
  comments: '评论、作者或文章标题',
  terms: '分类或标签名称',
  reports: '举报人、举报理由或处理说明',
  announcements: '公告标题或内容',
  logs: '操作者、事件或对象',
  members: '用户名或昵称',
  sites: '站名、网址、简介或分类',
}
const createNames: Partial<Record<Resource, string>> = {
  terms: '新建词条',
  sites: '添加站点',
  announcements: '新建公告',
}
interface Row {
  id: number
  name: string
  title: string
  body: string
  text: string
  category: string
  url: string
  description: string
  kind: string
  tags: string[]
  version: number
  published: boolean
  status: string
}
const titles: Partial<Record<Resource, string>> = {
  articles: '编辑文章',
  terms: '编辑词条',
  sites: '编辑站点',
  announcements: '编辑公告',
}
function blank() {
  return {
    id: 0,
    name: '',
    title: '',
    body: '',
    text: '',
    category: '',
    url: '',
    description: '',
    kind: 'category',
    tags: [] as string[],
    version: 0,
    published: false,
    status: 'resolved',
    note: '',
  }
}
const rows = ref<Page<Row>>(),
  form = ref(blank()),
  tags = ref(''),
  q = ref(''),
  status = ref(''),
  filterId = ref<number>(),
  busy = ref(false),
  error = ref(''),
  editError = ref(''),
  opened = ref(false)
const admin = computed(() => user.value?.role === 'admin')
let serial = 0
async function load(n = 1): Promise<void> {
  const token = ++serial
  error.value = ''
  const params = new URLSearchParams({ page: String(n), q: q.value.trim() })
  if (kind === 'sites') params.set('scope', 'review')
  if (status.value) params.set('status', status.value)
  if (filterId.value) params.set('id', String(filterId.value))
  try {
    const result = await api<Page<Row>>(root + '?' + params)
    if (token !== serial) return
    if (result.page > 1 && !result.items.length)
      return load(Math.max(1, Math.ceil(result.count / 12)))
    rows.value = result
  } catch (e) {
    if (token === serial) {
      error.value = readable(e)
      rows.value = undefined
    }
  }
}
function reload() {
  return load(rows.value?.page || 1)
}
function reset() {
  q.value = ''
  status.value = ''
  search()
}
function search() {
  filterId.value = undefined
  void load()
}
onActivated(() => {
  if (props.target) {
    filterId.value = props.target
    q.value = ''
    void load()
  } else if (filterId.value) search()
  else void reload()
})
onDeactivated(() => {
  serial++
  opened.value = false
})
defineExpose({ reload })
async function mutate(path: string, method: string, data?: unknown, confirmation?: string) {
  if (busy.value) return
  if (confirmation) {
    try {
      await ElMessageBox.confirm(confirmation, '确认操作', {
        type: 'warning',
        confirmButtonText: '确认',
        cancelButtonText: '取消',
      })
    } catch {
      return
    }
  }
  busy.value = true
  editError.value = ''
  try {
    await api(path, method, data)
    opened.value = false
    await reload()
    ElMessage.success('操作已保存')
  } catch (e) {
    if (opened.value) editError.value = readable(e)
    else error.value = readable(e)
  } finally {
    busy.value = false
  }
}
function remove(id: number) {
  const msg =
    kind === 'terms'
      ? '确认删除词条？关联的公开文章将移除此标签，正在使用的分类需要先迁移。'
      : '确认永久删除这条记录？'
  return mutate(root + id + '/', 'DELETE', undefined, msg)
}
async function edit(id = 0) {
  const row = rows.value?.items.find((item) => item.id === id)
  editError.value = ''
  try {
    const item = kind === 'articles' ? await api<Row>(root + id + '/') : row
    form.value = { ...blank(), ...item }
    if (kind === 'reports') form.value.status = 'resolved'
    tags.value = item?.tags?.join('，') || ''
    opened.value = true
  } catch (e) {
    error.value = readable(e)
  }
}
function save() {
  const {
    id,
    title,
    category,
    url,
    description,
    body,
    name,
    version,
    text,
    published,
    status,
    note,
  } = form.value
  const path = id ? root + id + '/' : root
  const method = id ? 'PUT' : 'POST'
  switch (kind) {
    case 'articles':
      return mutate(path, 'PUT', {
        title,
        body,
        category,
        base_version: version,
        tags: tags.value
          .split(/[,，]/)
          .map((t) => t.trim())
          .filter(Boolean),
      })
    case 'sites':
      return mutate(path, method, { title, category, url, description })
    case 'terms':
      return mutate(
        path,
        method,
        { kind: form.value.kind, name },
        id ? '确认更新所有关联的公开文章，并生成对应修订记录？' : undefined,
      )
    case 'announcements':
      return mutate(path, method, { title, text, published })
    case 'reports':
      return mutate(path, 'PATCH', { status, note })
  }
}
</script>
<template>
  <section class="management">
    <div class="console-heading">
      <h1>{{ menu[kind].label }}</h1>
      <ElButton v-if="createNames[kind]" type="primary" @click="edit()">
        <Plus :size="16" />
        {{ createNames[kind] }}
      </ElButton>
    </div>
    <div class="console-box">
      <form class="console-search" @submit.prevent="search">
        <ElInput
          v-model="q"
          :placeholder="placeholders[kind]"
          aria-label="表格搜索"
          clearable
          maxlength="100"
          @clear="search"
        >
          <template #prefix><Search :size="16" /></template>
        </ElInput>
        <select v-if="kind === 'reports'" v-model="status" aria-label="处理状态" @change="search">
          <option value="">全部状态</option>
          <option value="pending">待处理</option>
          <option value="resolved">已处理</option>
          <option value="dismissed">已驳回</option>
        </select>
        <ElButton type="primary" native-type="submit">搜索</ElButton>
        <ElButton @click="reset">重置</ElButton>
        <span v-if="filterId">目标 #{{ filterId }}</span>
      </form>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <ElTable v-if="rows" :data="rows.items" row-key="id" empty-text="暂无匹配记录">
        <ElTableColumn prop="id" label="ID" width="68" />
        <template v-if="kind === 'members'">
          <ElTableColumn prop="name" label="用户名" min-width="135" />
          <ElTableColumn label="角色" width="100">
            <template #default="{ row }">{{ row.official ? '官方栏目' : labels[row.role] }}</template>
          </ElTableColumn>
          <ElTableColumn label="账号状态" width="95">
            <template #default="{ row }">{{ row.active ? '正常' : '已停用' }}</template>
          </ElTableColumn>
          <ElTableColumn label="注册时间" min-width="175">
            <template #default="{ row }">{{ time(row.joined) }}</template>
          </ElTableColumn>
          <ElTableColumn label="操作" min-width="200">
            <template #default="{ row }">
              <template v-if="row.role !== 'admin'">
                <ElButton
                  v-if="row.role === 'member' && (row.active || row.official)"
                  text type="primary" :disabled="busy"
                  @click="mutate(root + row.id + '/official/', 'PUT', { official: !row.official },
                    row.official ? '撤销官方标识并终止该栏目的运营授权？' : '确认授予该账号官方栏目标识？超级管理员将可运营其文章、草稿和主页。')"
                >
                  {{ row.official ? '撤销官方' : '授予官方' }}
                </ElButton>
                <ElButton
                  v-if="!row.official"
                  text
                  type="primary"
                  :disabled="busy"
                  @click="
                    mutate(
                      root + row.id + '/role/',
                      'PUT',
                      { role: row.role === 'moderator' ? 'member' : 'moderator' },
                      '确认调整该成员的管理权限？',
                    )
                  "
                >
                  {{ row.role === 'moderator' ? '撤销版主' : '设为版主' }}
                </ElButton>
                <ElButton
                  text
                  :type="row.active ? 'danger' : 'primary'"
                  :disabled="busy"
                  @click="
                    mutate(
                      root + row.id + '/active/',
                      'PUT',
                      { active: !row.active },
                      '确认更改此账号的登录权限？',
                    )
                  "
                >
                  {{ row.active ? '停用' : '启用' }}
                </ElButton>
              </template>
              <span v-else>受保护</span>
            </template>
          </ElTableColumn>
        </template>
        <template v-if="kind === 'articles' || kind === 'comments'">
          <ElTableColumn label="公开文章" min-width="210">
            <template #default="{ row }">
              <RouterLink :to="'/articles/' + (row.article || row.id)" target="_blank">
                {{ row.title }} ↗
              </RouterLink>
            </template>
          </ElTableColumn>
          <ElTableColumn prop="author" label="作者" min-width="110" />
          <ElTableColumn v-if="kind === 'comments'" prop="text" label="评论内容" min-width="230" />
          <ElTableColumn v-else label="分类与标签" min-width="160">
            <template #default="{ row }">
              {{ row.category }}
              <small>{{ row.tags.join(' · ') }}</small>
            </template>
          </ElTableColumn>
          <ElTableColumn label="时间" min-width="170">
            <template #default="{ row }">{{ time(row.updated || row.created) }}</template>
          </ElTableColumn>
        </template>
        <template v-if="kind === 'terms'">
          <ElTableColumn label="类型" width="95">
            <template #default="{ row }">{{ labels[row.kind] }}</template>
          </ElTableColumn>
          <ElTableColumn prop="name" label="名称" min-width="170" />
          <ElTableColumn prop="count" label="公开文章数" min-width="115" />
        </template>
        <template v-if="kind === 'sites'">
          <ElTableColumn label="博客资料" min-width="245">
            <template #default="{ row }">
              <a :href="row.url" target="_blank" rel="noopener noreferrer nofollow">
                {{ row.title }} ↗
              </a>
              <small>{{ row.url }}</small>
              <p>{{ row.category }} · {{ row.description }}</p>
              <a
                v-if="row.cover_url"
                :href="row.cover_url"
                target="_blank"
                rel="noopener noreferrer"
              >
                <img class="review-cover" :src="row.cover_url" alt="提交截图" />
              </a>
            </template>
          </ElTableColumn>
          <ElTableColumn label="审核状态" width="120">
            <template #default="{ row }">
              {{
                row.owner_pick || row.recommended
                  ? '站长推荐'
                  : row.featured
                    ? '精选'
                    : row.status === 'approved'
                      ? '已通过'
                      : row.status === 'pending'
                        ? '待审核'
                        : '已拒绝'
              }}
            </template>
          </ElTableColumn>
          <ElTableColumn label="审核与推荐" min-width="235">
            <template #default="{ row }">
              <div v-if="!row.owner_pick" class="review-actions">
                <ElButton
                  v-if="row.status !== 'approved'"
                  :disabled="busy"
                  text
                  type="primary"
                  @click="mutate(root + row.id + '/', 'PATCH', { status: 'approved' })"
                >
                  通过
                </ElButton>
                <ElButton
                  v-if="row.status !== 'rejected'"
                  :disabled="busy"
                  text
                  @click="mutate(root + row.id + '/', 'PATCH', { status: 'rejected' })"
                >
                  {{ row.status === 'pending' ? '拒绝' : '下架' }}
                </ElButton>
                <ElButton
                  v-if="row.status === 'approved'"
                  :disabled="busy"
                  text
                  @click="
                    mutate(root + row.id + '/', 'PATCH', {
                      status: 'approved',
                      featured: !row.featured,
                    })
                  "
                >
                  {{ row.featured ? '取消精选' : '设为精选' }}
                </ElButton>
                <ElButton
                  v-if="admin && row.status === 'approved'"
                  :disabled="busy"
                  text
                  @click="mutate(root + row.id + '/', 'PATCH', { recommended: !row.recommended })"
                >
                  {{ row.recommended ? '取消站长推荐' : '站长推荐' }}
                </ElButton>
              </div>
              <span v-else>固定外链</span>
            </template>
          </ElTableColumn>
        </template>
        <template v-if="kind === 'reports'">
          <ElTableColumn label="举报人" prop="reporter" min-width="110" />
          <ElTableColumn label="对象" min-width="115">
            <template #default="{ row }">
              <button
                v-if="row.available"
                class="link-btn"
                @click="$emit('select', destinations[row.kind], row.target)"
              >
                {{ labels[row.kind] }} #{{ row.target }} ↗
              </button>
              <span v-else>{{ labels[row.kind] }}已不可用</span>
            </template>
          </ElTableColumn>
          <ElTableColumn prop="reason" label="举报原因" min-width="170" />
          <ElTableColumn label="提交时间" min-width="170">
            <template #default="{ row }">{{ time(row.created) }}</template>
          </ElTableColumn>
          <ElTableColumn label="处理结果" min-width="180">
            <template #default="{ row }">
              {{ labels[row.status] }} {{ row.note }}
              <small v-if="row.handler">{{ row.handler }} · {{ time(row.handled) }}</small>
            </template>
          </ElTableColumn>
          <ElTableColumn label="操作" width="92">
            <template #default="{ row }">
              <ElButton v-if="row.status === 'pending'" text type="primary" @click="edit(row.id)">
                处理
              </ElButton>
            </template>
          </ElTableColumn>
        </template>
        <template v-if="kind === 'announcements'">
          <ElTableColumn prop="title" label="标题" min-width="170" />
          <ElTableColumn prop="text" label="公告正文" min-width="245" />
          <ElTableColumn label="状态" width="90">
            <template #default="{ row }">{{ row.published ? '已发布' : '草稿' }}</template>
          </ElTableColumn>
        </template>
        <template v-if="kind === 'logs'">
          <ElTableColumn prop="actor" label="实际操作人" min-width="135" />
          <ElTableColumn prop="operating_as" label="运营身份" min-width="135" />
          <ElTableColumn prop="event" label="事件" min-width="170" />
          <ElTableColumn prop="subject" label="对象" min-width="110" />
          <ElTableColumn label="时间" min-width="170">
            <template #default="{ row }">{{ time(row.created) }}</template>
          </ElTableColumn>
        </template>
        <ElTableColumn
          v-if="['articles', 'terms', 'sites', 'announcements', 'comments'].includes(kind)"
          label="操作"
          min-width="160"
        >
          <template #default="{ row }">
            <template v-if="!row.owner_pick && (!(row.recommended || row.author_official) || admin)">
              <ElButton
                v-if="kind !== 'comments'"
                type="primary"
                text
                :disabled="busy"
                @click="edit(row.id)"
              >
                编辑
              </ElButton>
              <ElButton type="danger" text :disabled="busy" @click="remove(row.id)">删除</ElButton>
            </template>
          </template>
        </ElTableColumn>
      </ElTable>
      <div class="console-pages" v-if="rows">
        <span>共 {{ rows.count }} 条</span>
        <ElPagination
          :page-size="12"
          :pager-count="5"
          :current-page="rows.page"
          :total="rows.count"
          layout="prev,pager,next"
          @current-change="load"
        />
      </div>
    </div>
    <ElDialog
      v-model="opened"
      :title="kind === 'reports' ? '处理举报' : form.id ? titles[kind] : createNames[kind]"
      width="min(620px,94vw)"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <form class="manage-form" @submit.prevent="save">
        <label v-if="['articles', 'sites', 'announcements'].includes(kind)">
          {{ kind === 'sites' ? '站名' : '标题' }}
          <input required v-model="form.title" :maxlength="kind === 'articles' ? 140 : 100" />
        </label>
        <template v-if="kind === 'sites'">
          <label>
            地址
            <input required type="url" v-model="form.url" maxlength="200" />
          </label>
          <label>
            简介
            <textarea required v-model="form.description" maxlength="300" />
          </label>
        </template>
        <label v-if="kind === 'articles' || kind === 'sites'">
          分类
          <input required v-model="form.category" maxlength="48" />
        </label>
        <template v-if="kind === 'articles'">
          <label>
            标签
            <input v-model="tags" placeholder="多个标签用逗号分隔" />
          </label>
          <label>
            Markdown 正文
            <textarea rows="10" required v-model="form.body" maxlength="100000" />
          </label>
        </template>
        <template v-if="kind === 'terms'">
          <label>
            类型
            <select v-model="form.kind" :disabled="!!form.id">
              <option value="category">分类</option>
              <option value="tag">标签</option>
            </select>
          </label>
          <label>
            名称
            <input required v-model="form.name" :maxlength="form.kind === 'tag' ? 32 : 48" />
          </label>
        </template>
        <template v-if="kind === 'announcements'">
          <label>
            公告正文
            <textarea rows="5" required v-model="form.text" maxlength="2000" />
          </label>
          <label class="publish-check">
            <input v-model="form.published" type="checkbox" />
            在首页发布
          </label>
        </template>
        <template v-if="kind === 'reports'">
          <label>
            处理结论
            <select v-model="form.status">
              <option value="resolved">已处理</option>
              <option value="dismissed">驳回</option>
            </select>
          </label>
          <label>
            处理说明
            <textarea
              required
              v-model="form.note"
              maxlength="500"
              placeholder="记录核查结果和已执行的操作"
            />
          </label>
        </template>
        <p class="error" v-if="editError" role="alert">{{ editError }}</p>
        <div>
          <ElButton native-type="submit" :disabled="busy" type="primary">保存</ElButton>
          <ElButton @click="opened = false">取消</ElButton>
        </div>
      </form>
    </ElDialog>
  </section>
</template>
