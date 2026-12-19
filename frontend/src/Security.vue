<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, readable, user } from './api'
const password = ref(''),
  newPassword = ref(''),
  repeatPassword = ref(''),
  changing = ref(false),
  code = ref(''),
  message = ref(''),
  codes = ref<string[]>([]),
  busy = ref(false)
const titles: Record<string, string> = {
  'auth.login': '登录成功',
  'auth.logout': '退出登录',
  'totp.denied': '动态码校验失败',
  'security.password': '修改密码',
  'security.confirm': '重新认证',
  'security.revoke': '撤销其他会话',
}
const events = ref<{ event: string; created: string }[]>([])
async function load() {
  events.value = (await api<{ events: typeof events.value }>('security/')).events
}
onMounted(() => load().catch((e) => (message.value = readable(e))))
async function submit(action: string) {
  if (busy.value) return
  if (action === 'password' && newPassword.value !== repeatPassword.value) {
    message.value = '两次输入的新密码不一致'
    return
  }
  busy.value = true
  try {
    const result = await api<{ recovery_codes: string[] }>('security/', 'POST', {
      action,
      password: password.value,
      new_password: action === 'password' ? newPassword.value : undefined,
      code: code.value,
    })
    codes.value = result.recovery_codes
    message.value = action === 'revoke' ? '其他会话已撤销' : '身份已确认'
    if (action === 'password') message.value = '密码已修改，其他会话已失效'
    changing.value = false
    password.value = newPassword.value = repeatPassword.value = code.value = ''
    await load()
  } catch (e) {
    message.value = readable(e)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <section class="form-card workspace-card security-center">
    <RouterLink class="backlink" to="/account">← 账号设置</RouterLink>
    <h1>账号安全中心</h1>
    <p>确认身份后，十分钟内可以访问私密文章和执行敏感操作。</p>
    <form @submit.prevent="submit(changing ? 'password' : 'confirm')">
      <label>
        当前密码
        <input required v-model="password" type="password" autocomplete="current-password" />
      </label>
      <label v-if="user?.two_factor">
        动态码或恢复码
        <input v-model="code" autocomplete="one-time-code" />
      </label>
      <template v-if="changing">
        <label>新密码<input v-model="newPassword" type="password" required minlength="8" maxlength="512" autocomplete="new-password" /></label>
        <label>确认新密码<input v-model="repeatPassword" type="password" required maxlength="512" autocomplete="new-password" /></label>
        <div class="actions">
          <button class="write-link" :disabled="busy">保存新密码</button>
          <button type="button" @click="changing=false;newPassword=repeatPassword=''">取消</button>
        </div>
      </template>
      <div v-else class="actions">
        <button type="button" :disabled="busy" @click="changing=true">修改密码</button>
        <button class="write-link" :disabled="busy">重新认证</button>
        <button type="button" @click="submit('revoke')" :disabled="busy">撤销其他会话</button>
        <button v-if="user?.two_factor" type="button" @click="submit('recovery')" :disabled="busy">
          更换所有恢复码
        </button>
      </div>
    </form>
    <p role="status">{{ message }}</p>
    <p v-if="codes.length">请离线保存这组一次性恢复码，旧码已失效。</p>
    <pre v-if="codes.length">{{ codes.join('\n') }}</pre>
    <nav class="actions">
      <RouterLink to="/private">打开私密文章</RouterLink>
      <RouterLink to="/account">身份验证器设置</RouterLink>
    </nav>
    <h2>最近登录与认证记录</h2>
    <ul>
      <li v-for="entry in events" :key="entry.created">
        <span>{{ titles[entry.event] || entry.event }}</span>
        <time>{{ new Date(entry.created).toLocaleString() }}</time>
      </li>
    </ul>
  </section>
</template>
