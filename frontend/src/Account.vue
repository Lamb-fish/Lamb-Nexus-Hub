<script setup lang="ts">
import { computed, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api, readable, user, blogPath, type User, type Page, type Post } from './api'
import BlogSurface from './themes/BlogSurface.vue'
import { themeNames, themeFor } from './themes/registry'
import { Button } from './components/ui/button'
const router = useRouter(),
  nickname = ref(user.value?.nickname || ''),
  github = ref(user.value?.github_url || ''),
  website = ref(user.value?.blog_url || ''),
  bio = ref(user.value?.bio || ''),
  theme = ref(user.value?.theme || 'Classic'),
  blogTitle = ref(user.value?.blog_title || ''),
  accent = ref(user.value?.accent || ''),
  background = ref<File>(),
  clearBackground = ref(false),
  objectUrl = ref(''),
  preview = ref(false),
  page = ref<Page<Post>>(),
  pass = ref(''),
  secret = ref(''),
  code = ref(''),
  message = ref(''),
  error = ref(''),
  busy = ref(false)
const draft = computed(() => ({
  ...user.value!,
  nickname: nickname.value,
  bio: bio.value,
  theme: theme.value,
  blog_title: blogTitle.value,
  accent: accent.value,
  background_url:
    objectUrl.value || (clearBackground.value ? '' : user.value?.background_url || ''),
}))
function removeBackground() {
  if (objectUrl.value) URL.revokeObjectURL(objectUrl.value)
  objectUrl.value = ''
  background.value = undefined
  clearBackground.value = true
}
onUnmounted(removeBackground)
function selectBackground(event: Event) {
  const input = event.target as HTMLInputElement,
    file = input.files?.[0]
  input.value = ''
  if (!file) return
  error.value = ''
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 4194304) {
    error.value = '背景仅支持 4 MiB 以内的 JPEG、PNG 或 WebP'
    return
  }
  removeBackground()
  background.value = file
  objectUrl.value = URL.createObjectURL(file)
  clearBackground.value = false
}
async function showPreview() {
  preview.value = !preview.value
  if (!preview.value || page.value) return
  try {
    page.value = await api<Page<Post>>('articles/?author=' + encodeURIComponent(user.value!.name))
  } catch (e) {
    error.value = readable(e)
  }
}
function resetTheme() {
  theme.value = 'Classic'
  accent.value = ''
  removeBackground()
  message.value = '已载入默认外观，点击保存设置后生效。'
}
async function changeAvatar(file?: File) {
  busy.value = true
  message.value = ''
  error.value = ''
  try {
    const data = new FormData()
    if (file) data.append('avatar', file)
    user.value = await api<User>(
      'account/avatar/',
      file ? 'PUT' : 'DELETE',
      file ? data : undefined,
    )
    message.value = file ? '头像已更新' : '头像已移除'
  } catch (e) {
    error.value = readable(e)
  } finally {
    busy.value = false
  }
}
function selectAvatar(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (file) void changeAvatar(file)
}
async function action(kind: string) {
  busy.value = true
  error.value = ''
  message.value = ''
  try {
    if (kind === 'profile') {
      const form = new FormData()
      for (const [key, value] of Object.entries({
        nickname: nickname.value,
        bio: bio.value,
        theme: theme.value,
        github_url: github.value,
        blog_url: website.value,
        blog_title: blogTitle.value,
        accent: accent.value,
      })) {
        form.append(key, value)
      }
      if (background.value) form.append('background', background.value)
      if (clearBackground.value) form.append('clear_background', 'true')
      user.value = await api<User>('account/', 'PUT', form)
      removeBackground()
      clearBackground.value = false
      message.value = '个人博客设置已保存'
    } else if (kind === 'logout') {
      await api('auth/logout/', 'POST')
      user.value = null
      await router.push('/')
    } else if (kind === 'begin') {
      const enrollment = await api<{ secret: string; qr: string }>('account/totp/', 'POST', {
        action: kind,
        password: pass.value,
      })
      secret.value = enrollment.secret
      qr.value = enrollment.qr
    } else {
      const result = await api<User & { recovery_codes: string[] }>('account/totp/', 'POST', {
        action: kind,
        password: pass.value,
        code: code.value,
      })
      const { recovery_codes, ...account } = result
      user.value = account
      recovery.value = recovery_codes
      qr.value = ''
      secret.value = ''
      pass.value = ''
      code.value = ''
      message.value = '双因素认证设置已更新'
    }
  } catch (e) {
    error.value = readable(e)
  } finally {
    busy.value = false
  }
}
const qr = ref(''),
  recovery = ref<string[]>([])
</script>
<template>
  <div class="narrow" v-if="user">
    <div class="section-head">
      <h1>账户设置</h1>
      <RouterLink :to="blogPath(user.name)">我的博客 ↗</RouterLink>
    </div>
    <section class="form-card">
      <div class="section-head">
        <h2>博客资料</h2>
        <RouterLink to="/studio">创作中心 ↗</RouterLink>
      </div>
      <div class="profile-avatar-controls">
        <img v-if="user.avatar_url" :src="user.avatar_url" alt="当前头像" />
        <label>
          上传头像
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            :disabled="busy"
            @change="selectAvatar"
          />
        </label>
        <small>PNG、JPEG 或 WebP，最多 768 KiB</small>
        <button v-if="user.avatar_url" :disabled="busy" @click="changeAvatar()">移除头像</button>
      </div>
      <form @submit.prevent="action('profile')">
        <label>
          昵称
          <input v-model="nickname" maxlength="60" :placeholder="user.name" />
        </label>
        <label>
          GitHub 主页
          <input
            v-model="github"
            type="url"
            maxlength="300"
            placeholder="https://github.com/username"
          />
        </label>
        <label>
          独立博客地址
          <input v-model="website" type="url" maxlength="500" placeholder="https://" />
        </label>
        <label>
          博客标题
          <input v-model="blogTitle" maxlength="80" placeholder="留空使用昵称或用户名" />
        </label>
        <label>
          个人简介
          <textarea v-model="bio" maxlength="240" />
        </label>
        <label>
          博客主题
          <select v-model="theme">
            <option v-for="t in themeNames" :key="t">{{ t }}</option>
          </select>
        </label>
        <div class="theme-choice">
          <small>{{ themeFor(theme).description }}</small>
          <label>
            主色
            <input
              type="color"
              :value="accent || themeFor(theme).color"
              @input="accent = ($event.target as HTMLInputElement).value"
            />
          </label>
          <button type="button" @click="accent = ''">使用主题色</button>
        </div>
        <label>
          博客背景
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            @change="selectBackground"
            :disabled="busy"
          />
        </label>
        <small class="muted">PNG、JPEG 或 WebP，最多 4 MiB。保存后背景将公开展示。</small>
        <div class="actions" v-if="draft.background_url">
          <img class="background-sample" :src="draft.background_url" alt="当前背景" />
          <button type="button" @click="removeBackground">移除背景</button>
        </div>
        <div class="actions">
          <Button :disabled="busy">保存设置</Button>
          <Button variant="outline" type="button" :aria-expanded="preview" @click="showPreview">
            {{ preview ? '关闭预览' : '预览主题' }}
          </Button>
          <button type="button" @click="resetTheme">恢复默认外观</button>
        </div>
      </form>
    </section>
    <BlogSurface v-if="preview" :profile="draft" :page="page" preview />
    <section v-if="!user.delegated" class="form-card">
      <h2>双因素认证</h2>
      <div class="actions">
        <RouterLink to="/security">账号安全中心 ↗</RouterLink>
        <RouterLink to="/private">私密文章 ↗</RouterLink>
      </div>
      <img v-if="qr" :src="qr" width="210" alt="身份验证器绑定二维码" />
      <div v-if="recovery.length">
        <h3>请离线保存一次性恢复码</h3>
        <pre>{{ recovery.join('\n') }}</pre>
        <button @click="recovery = []">已保存</button>
      </div>
      <p class="muted">
        {{ user.two_factor ? '已启用动态码验证' : '使用身份验证器为账号添加六位动态码。' }}
      </p>
      <form
        v-if="user.role !== 'admin' || !user.two_factor"
        @submit.prevent="action(user.two_factor ? 'disable' : secret ? 'enable' : 'begin')"
      >
        <label>
          当前密码
          <input required type="password" v-model="pass" autocomplete="current-password" />
        </label>
        <p v-if="secret">
          将此密钥添加到身份验证器：
          <code class="key">{{ secret }}</code>
        </p>
        <label v-if="user.two_factor || secret">
          六位动态码
          <input
            required
            v-model="code"
            pattern="[0-9]{6}"
            autocomplete="one-time-code"
            inputmode="numeric"
          />
        </label>
        <Button :disabled="busy" variant="outline">
          {{ user.two_factor ? '关闭双因素认证' : secret ? '确认启用' : '设置身份验证器' }}
        </Button>
      </form>
    </section>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="message" role="status">{{ message }}</p>
    <div class="actions">
      <RouterLink v-if="user.staff" class="write-link" to="/admin">管理员工作台</RouterLink>
      <Button variant="outline" :disabled="busy" @click="action('logout')">退出登录</Button>
    </div>
  </div>
</template>
