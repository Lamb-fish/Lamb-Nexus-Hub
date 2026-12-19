<script setup lang="ts">
import { ref, onActivated, onDeactivated, onBeforeUnmount, watch, nextTick } from 'vue'
import { ElTable, ElTableColumn } from 'element-plus'
import {
  ArrowUpRight,
  Eye,
  UsersRound,
  FileText,
  MessageSquare,
  Globe2,
  Flag,
  Clock3,
} from 'lucide-vue-next'
import { init, use, type ECharts } from 'echarts/core'
import { LineChart, PieChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { api, readable, dark, type Page } from '../api'
import { time, type Tab } from './menu'
use([LineChart, PieChart, GridComponent, TooltipComponent, LegendComponent, CanvasRenderer])
interface Dashboard {
  stats: Record<string, number>
  trend: { days: string[]; articles: number[]; comments: number[] }
  categories: { category: string; count: number }[]
  events: Page<{ actor: string; event: string; subject: string; created: string }>
}
defineEmits<{ select: [tab: Tab] }>()
const metrics = [
  ['访问量', Eye],
  ['成员', UsersRound],
  ['文章', FileText],
  ['评论', MessageSquare],
  ['站点', Globe2],
] as const
const data = ref<Dashboard>(),
  error = ref(''),
  line = ref<HTMLElement>(),
  pie = ref<HTMLElement>()
let trend: ECharts | undefined,
  distribution: ECharts | undefined,
  observer: ResizeObserver | undefined
let generation = 0
function draw() {
  if (!line.value || !pie.value || !data.value || !line.value.isConnected) return
  const ink = dark.value ? '#bfcee4' : '#61718e'
  const palette = ['#5c75b5', '#42ae9d', '#e7aa80', '#9288ca', '#82b8dc', '#c989a2']
  const current = data.value
  const tooltip = { renderMode: 'richText' as const, confine: true }
  if (!trend || !distribution) {
    trend = init(line.value)
    distribution = init(pie.value)
    observer = new ResizeObserver(() => {
      trend?.resize()
      distribution?.resize()
    })
    observer.observe(line.value)
    observer.observe(pie.value)
  }
  trend.setOption(
    {
      color: palette,
      animationDuration: 350,
      tooltip: { ...tooltip, trigger: 'axis' },
      grid: { left: 34, right: 26, bottom: 32, top: 46 },
      legend: { top: 5, right: 8, textStyle: { color: ink } },
      xAxis: {
        type: 'category',
        data: current.trend.days.map((d) => d.slice(5)),
        axisLabel: { color: ink },
        axisTick: { show: false },
        axisLine: { show: false },
      },
      yAxis: {
        type: 'value',
        minInterval: 1,
        axisLabel: { color: ink },
        splitLine: { lineStyle: { color: ink, opacity: 0.15, type: 'dashed' } },
      },
      series: ['文章', '评论'].map((name, i) => ({
        name,
        type: 'line',
        symbolSize: 7,
        areaStyle: { opacity: 0.09 },
        data: i ? current.trend.comments : current.trend.articles,
      })),
    },
    true,
  )
  const slices = current.categories
    .slice(0, 5)
    .map((row) => ({ name: row.category, value: row.count }))
  if (current.categories.length > 5)
    slices.push({
      name: '其余分类',
      value: current.categories.slice(5).reduce((sum, row) => sum + row.count, 0),
    })
  distribution.setOption(
    {
      color: palette,
      tooltip,
      animationDuration: 350,
      legend: {
        type: 'scroll',
        bottom: 6,
        textStyle: { color: ink, width: 88, overflow: 'truncate' },
      },
      series: [
        {
          type: 'pie',
          radius: ['51%', '75%'],
          center: ['50%', '43%'],
          label: { show: false },
          padAngle: 2,
          data: slices,
        },
      ],
    },
    true,
  )
}
async function reload() {
  const serial = ++generation
  error.value = ''
  try {
    const result = await api<Dashboard>('admin/')
    if (serial !== generation) return
    data.value = result
    await nextTick()
    draw()
  } catch (e) {
    if (serial === generation) error.value = readable(e)
  }
}
function dispose() {
  generation++
  observer?.disconnect()
  trend?.dispose()
  distribution?.dispose()
  trend = distribution = undefined
}
onActivated(reload)
onDeactivated(dispose)
onBeforeUnmount(dispose)
watch(dark, draw)
defineExpose({ reload })
</script>
<template>
  <section>
    <div class="console-heading">
      <h1>管理员工作台</h1>
      <div v-if="data" class="todos">
        <button @click="$emit('select', 'sites')">
          <Clock3 :size="15" />
          待审核站点 {{ data.stats.待审核 }}
        </button>
        <button @click="$emit('select', 'reports')">
          <Flag :size="15" />
          待处理举报 {{ data.stats.待处理举报 }}
        </button>
      </div>
    </div>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <template v-if="data">
      <div class="console-metrics">
        <article v-for="[label, icon] in metrics" :key="label">
          <div>
            <span>{{ label }}</span>
            <b>{{ data.stats[label].toLocaleString() }}</b>
          </div>
          <component :is="icon" :size="21" />
        </article>
      </div>
      <div class="console-charts">
        <article class="console-box">
          <h2>近七日公开内容</h2>
          <div ref="line" class="chart" role="img" aria-label="近七日文章和评论趋势" />
        </article>
        <article class="console-box">
          <h2>文章分类分布</h2>
          <div ref="pie" class="chart" role="img" aria-label="公开文章分类统计" />
          <span v-if="!data.categories.length" class="chart-empty">暂无公开文章</span>
        </article>
      </div>
      <section class="console-box">
        <div class="console-heading">
          <h2>安全审计</h2>
          <button @click="$emit('select', 'logs')">
            全部日志
            <ArrowUpRight :size="15" />
          </button>
        </div>
        <ElTable :data="data.events.items.slice(0, 6)" empty-text="暂无记录">
          <ElTableColumn prop="actor" label="实际操作人" min-width="125" />
          <ElTableColumn prop="operating_as" label="运营身份" min-width="120" />
          <ElTableColumn prop="event" label="操作" min-width="175" />
          <ElTableColumn prop="subject" label="对象" min-width="80" />
          <ElTableColumn label="时间" min-width="180">
            <template #default="{ row }">{{ time(row.created) }}</template>
          </ElTableColumn>
        </ElTable>
      </section>
    </template>
  </section>
</template>
