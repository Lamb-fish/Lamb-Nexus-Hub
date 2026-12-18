<script setup lang="ts">
import OfficialBadge from '../components/OfficialBadge.vue'
import { computed } from 'vue'
import { ArrowUpRight } from 'lucide-vue-next'
import { themeFor } from './registry'
import PostList from '../components/PostList.vue'
import { ownerUrl, type BlogProfile, type Page, type Post } from '../api'
import './themes.css'
const props = defineProps<{ profile: BlogProfile; page?: Page<Post>; preview?: boolean }>()
defineEmits<{ page: [number: number] }>()
const entry = computed(() => themeFor(props.profile.theme))
const accent = computed(() =>
  /^#[0-9a-f]{6}$/i.test(props.profile.accent) ? props.profile.accent : entry.value.color,
)
</script>
<template>
  <div
    class="personal-blog"
    :class="{ 'theme-preview': preview }"
    :data-blog-theme="profile.theme"
    :style="{ '--blog-color': accent }"
    :inert="preview"
  >
    <component
      :is="entry.layout"
      v-bind="profile.theme === 'Academic' ? { posts: page?.items || [] } : {}"
    >
      <template #identity>
        <header
          class="blog-cover identity"
          :data-theme="profile.theme"
          :class="{ 'has-photo': !!profile.background_url }"
        >
          <img
            v-if="profile.background_url"
            class="cover-photo"
            :src="profile.background_url"
            alt=""
          />
          <div class="portrait">
            <img v-if="profile.avatar_url" :src="profile.avatar_url" alt="作者头像" />
            <strong v-else>{{ (profile.nickname || profile.name).slice(0, 1) }}</strong>
          </div>
          <div class="identity-copy">
            <div v-if="profile.blog_title || profile.nickname" class="byline">
              <template v-if="profile.blog_title && profile.nickname">
                {{ profile.nickname }} ·
              </template>
              @{{ profile.name }}<OfficialBadge v-if="profile.official" />
            </div>
            <component :is="preview ? 'h3' : 'h1'">
              {{ profile.blog_title || profile.nickname || profile.name }}
            </component>
            <p>{{ profile.bio || '个人博客' }}</p>
            <div class="profile-links">
              <a
                v-if="profile.github_url"
                :href="profile.github_url"
                target="_blank"
                rel="noopener noreferrer me"
              >
                GitHub ↗
              </a>
              <a
                v-if="profile.blog_url && profile.blog_url !== ownerUrl"
                :href="profile.blog_url"
                target="_blank"
                rel="noopener noreferrer me"
              >
                独立博客 ↗
              </a>
              <a
                :href="ownerUrl"
                target="_blank"
                rel="noopener noreferrer"
                class="owner-recommendation"
              >
                站长推荐 · Lamb Fish
                <ArrowUpRight :size="13" />
              </a>
            </div>
          </div>
          <div class="identity-actions" v-if="!preview"><slot name="actions" /></div>
        </header>
      </template>
      <PostList v-if="page" :data="page" @page="$emit('page', $event)" />
    </component>
  </div>
</template>
