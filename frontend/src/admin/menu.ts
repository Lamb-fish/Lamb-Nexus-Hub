import {
  LayoutDashboard,
  UsersRound,
  FileText,
  MessageSquare,
  Tags,
  Globe2,
  Flag,
  ScrollText,
  Megaphone,
} from 'lucide-vue-next'
export const menu = {
  overview: { label: '工作台', icon: LayoutDashboard },
  members: { label: '用户管理', icon: UsersRound },
  articles: { label: '文章管理', icon: FileText },
  comments: { label: '评论管理', icon: MessageSquare },
  terms: { label: '分类标签', icon: Tags },
  sites: { label: '站点管理', icon: Globe2 },
  reports: { label: '举报处理', icon: Flag },
  announcements: { label: '公告管理', icon: Megaphone },
  logs: { label: '操作日志', icon: ScrollText },
}
export type Tab = keyof typeof menu
export type Resource = Exclude<Tab, 'overview'>
export const time = (s: string) =>
  s ? new Date(s).toLocaleString('zh-CN', { hour12: false }) : '—'
