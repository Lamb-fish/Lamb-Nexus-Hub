<script setup lang="ts">
import { PenLine, NotebookPen, ArrowUpRight } from 'lucide-vue-next'
import { user, date, blogPath, type Post } from './api'
import { useListing } from './useListing'
const { route, data, error, loading, filter, reload } = useListing<Post>('articles/', {
  scope: 'mine',
})
const statuses: Record<string, string> = {
  '': '全部',
  draft: '草稿',
  public: '公开',
}
</script>
<template>
  <div class="subpage collection">
    <div class="collection-title">
      <div>
        <div class="eyeline">
          <NotebookPen :size="15" />
          WRITING STUDIO
        </div>
        <h1>创作中心</h1>
        <p class="subtitle">管理草稿和已发布的文章。</p>
      </div>
      <RouterLink v-if="!user?.delegated" to="/private">私密文章</RouterLink>
      <RouterLink class="write-link" to="/write">
        <PenLine :size="16" />
        写文章
      </RouterLink>
    </div>
    <section class="stream">
      <div class="tabs">
        <button
          v-for="(name, key) in statuses"
          :key="key"
          :class="{ on: (route.query.visibility || '') === key }"
          @click="filter({ visibility: key })"
        >
          {{ name }}
        </button>
        <span>{{ data?.count || 0 }} 篇</span>
      </div>
      <p v-if="error" class="error" role="alert">
        {{ error }}
        <button @click="reload">重新加载</button>
      </p>
      <p v-else-if="loading" class="empty loading-state" role="status">正在读取作品…</p>
      <template v-else-if="data">
        <p v-if="!data.items.length" class="empty">
          这里还没有文章。
          <RouterLink to="/write" class="text-btn">开始写作 →</RouterLink>
        </p>
        <article v-for="p in data.items" :key="p.id" class="studio-row">
          <div>
            <span class="category">{{ statuses[p.visibility] }}</span>
            <RouterLink class="rowtitle" :to="'/articles/' + p.id">{{ p.title }}</RouterLink>
            <small class="muted">{{ p.category }} · {{ date(p.updated) }}</small>
          </div>
          <RouterLink class="text-btn" :to="'/write/' + p.id">编辑</RouterLink>
        </article>
        <div v-if="data.count > 12" class="pager">
          <button :disabled="data.page === 1" @click="filter({ page: String(data.page - 1) })">
            上一页
          </button>
          <button
            :disabled="data.page * 12 >= data.count"
            @click="filter({ page: String(data.page + 1) })"
          >
            下一页
          </button>
        </div>
      </template>
    </section>
    <RouterLink v-if="user" class="backlink" :to="blogPath(user.name)">
      查看我的博客
      <ArrowUpRight :size="15" />
    </RouterLink>
  </div>
</template>
