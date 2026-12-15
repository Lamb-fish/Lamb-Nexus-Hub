<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import artwork from './assets/mascot-login-540.webp'
import { api, readable, user, blogPath, type User } from './api'
import { Button } from './components/ui/button'
const router = useRouter(),
  register = ref(false),
  name = ref(''),
  password = ref(''),
  code = ref(''),
  otp = ref(false),
  error = ref(''),
  busy = ref(false)
const enrollmentSecret = ref(''),
  qr = ref(''),
  recovery = ref<string[]>([])
async function submit() {
  busy.value = true
  error.value = ''
  try {
    const result = await api<{
      user: User
      requires_totp?: boolean
      qr?: string
      secret?: string
      recovery_codes?: string[]
    }>('auth/' + (register.value ? 'register' : 'login') + '/', 'POST', {
      username: name.value,
      password: password.value,
      ...(code.value ? { code: code.value } : {}),
    })
    if (result.requires_totp) {
      enrollmentSecret.value = result.secret || ''
      qr.value = result.qr || ''
      otp.value = true
      return
    }
    user.value = result.user
    password.value = ''
    code.value = ''
    qr.value = ''
    recovery.value = result.recovery_codes || []
    if (recovery.value.length) return
    await router.replace(blogPath(result.user.name))
  } catch (e) {
    error.value = readable(e)
  } finally {
    busy.value = false
  }
}
function toggle() {
  qr.value = enrollmentSecret.value = ''
  register.value = !register.value
  otp.value = false
  code.value = ''
  error.value = ''
}
</script>
<template>
  <div class="auth-shell">
    <img class="auth-art" :src="artwork" alt="" width="540" height="675" />
    <section class="form-card auth-card">
      <h1>{{ register ? '创建社区账号' : '登录社区' }}</h1>
      <div v-if="recovery.length">
        <h2>保存一次性恢复码</h2>
        <p>每个恢复码只能使用一次。请离线保存。</p>
        <pre>{{ recovery.join('\n') }}</pre>
        <Button @click="router.replace(blogPath(user!.name))">已保存，进入博客</Button>
      </div>
      <form v-else @submit.prevent="submit">
        <label>
          用户名
          <input required v-model="name" autocomplete="username" maxlength="150" />
        </label>
        <label>
          密码
          <input
            type="password"
            required
            v-model="password"
            :autocomplete="register ? 'new-password' : 'current-password'"
            :minlength="register ? 8 : 1"
            maxlength="512"
          />
        </label>
        <p v-if="qr">请用身份验证器扫描二维码，或输入下方密钥。</p>
        <code v-if="qr" data-enrollment>{{ enrollmentSecret }}</code>
        <img v-if="qr" :src="qr" width="210" alt="管理员首次绑定二维码" />
        <label v-if="otp">
          动态码或一次性恢复码
          <input
            v-model="code"
            autocomplete="one-time-code"
            pattern="([0-9]{6}|[a-f0-9]{24})"
            required
          />
        </label>
        <p class="error" role="alert" v-if="error">{{ error }}</p>
        <Button :disabled="busy">{{ register ? '注册并登录' : '登录' }}</Button>
      </form>
      <button v-if="!recovery.length" class="text-btn" @click="toggle">
        {{ register ? '已有账号，去登录' : '创建新账号' }}
      </button>
    </section>
  </div>
</template>
