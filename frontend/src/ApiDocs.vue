<script setup lang="ts">
import { onMounted, ref } from 'vue'
import bundle from 'swagger-ui-dist/swagger-ui-bundle.js?url'
import 'swagger-ui-dist/swagger-ui.css'
import { api, readable } from './api'

const viewer = ref<HTMLElement>()
const error = ref('')
type SwaggerWindow = Window & { SwaggerUIBundle?: (options: object) => unknown }

onMounted(async () => {
  const runtime = window as SwaggerWindow
  try {
    if (!runtime.SwaggerUIBundle) {
      await new Promise<void>((resolve, reject) => {
        const script = document.createElement('script')
        script.src = bundle
        script.onload = () => resolve()
        script.onerror = () => reject(Error('接口文档组件加载失败'))
        document.head.append(script)
      })
    }
    if (!viewer.value) return
    runtime.SwaggerUIBundle!({
      domNode: viewer.value,
      url: '/api/openapi.json',
      validatorUrl: null,
      docExpansion: 'list',
      defaultModelsExpandDepth: -1,
      filter: true,
      requestInterceptor: async (request: {
        url: string
        method?: string
        headers: Record<string, string>
      }) => {
        if (new URL(request.url, location.origin).origin !== location.origin)
          throw Error('仅支持同源 API')
        if (!['GET', 'HEAD', 'OPTIONS'].includes(request.method?.toUpperCase() ?? 'GET')) {
          const session = await api<{ csrf: string }>('session/')
          request.headers['X-CSRFToken'] = session.csrf
        }
        return request
      },
    })
  } catch (e) {
    error.value = readable(e)
  }
})
</script>
<template>
  <div class="api-reference">
    <a href="/api/openapi.json">打开 OpenAPI JSON ↗</a>
    <p v-if="error" class="error">{{ error }}</p>
    <div ref="viewer"></div>
  </div>
</template>
<style scoped>
.api-reference {
  background: white;
  color: #243452;
  border: 1px solid var(--line);
  border-radius: 14px;
  margin: 24px 0;
  padding: clamp(12px, 3vw, 32px);
  overflow: auto;
  color-scheme: light;
}
.api-reference > a {
  font-size: 14px;
  color: #3f548d;
}
.api-reference :deep(.swagger-ui .info) {
  margin: 24px 0;
}
.api-reference :deep(.swagger-ui .info .title) {
  font-size: clamp(22px, 3vw, 34px);
}
:global([data-mode='dark'] .api-reference) {
  filter: invert(0.9) hue-rotate(180deg);
}
</style>
