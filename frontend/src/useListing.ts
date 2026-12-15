import { ref, type Ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, readable, type Page } from './api'

export function useListing<T>(endpoint: string, base: Record<string, string> = {}) {
  const route = useRoute(),
    router = useRouter(),
    path = route.path
  const data = ref() as Ref<Page<T> | undefined>,
    error = ref(''),
    loading = ref(true)
  let latest = 0
  function filter(changes: Record<string, string>) {
    const query: Record<string, string> = {}
    for (const [key, value] of Object.entries({ ...route.query, page: '', ...changes })) {
      if (value) query[key] = String(value)
    }
    return router.push({ path, query })
  }
  async function reload() {
    if (route.path !== path) return
    const version = ++latest
    loading.value = true
    error.value = ''
    const params = new URLSearchParams(base)
    for (const [key, value] of Object.entries(route.query)) {
      if (typeof value === 'string' && !(key in base)) params.set(key, value)
    }
    try {
      const result = await api<Page<T>>(endpoint + '?' + params)
      if (version === latest) data.value = result
    } catch (e) {
      if (version === latest) error.value = readable(e)
    } finally {
      if (version === latest) loading.value = false
    }
  }
  watch(() => route.fullPath, reload, { immediate: true })
  return { route, data, error, loading, filter, reload }
}
