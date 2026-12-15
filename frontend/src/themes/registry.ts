import Classic from './Classic.vue'
import Cyber from './Cyber.vue'
import Garden from './Garden.vue'
import Academic from './Academic.vue'

export const themeRegistry = {
  Classic: { layout: Classic, color: '#49609C', description: '横幅主页 · 图文列表' },
  Cyber: { layout: Cyber, color: '#4CB8A7', description: '终端侧栏 · 发布日志' },
  Garden: { layout: Garden, color: '#609271', description: '花园名片 · 卡片画廊' },
  Academic: { layout: Academic, color: '#A07850', description: '学术履历 · 文章索引' },
}
export const themeNames = Object.keys(themeRegistry) as (keyof typeof themeRegistry)[]
export function themeFor(name: string) {
  return themeRegistry[themeNames.find((key) => key === name) || 'Classic']
}
