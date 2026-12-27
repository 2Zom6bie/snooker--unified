<template>
  <div>
    <div class="page-head">
      <h2>{{ t('chart.prize.title') }}</h2>
      <p>
        {{ t('chart.prize.sub') }}
      </p>
    </div>
    <ChartNav />

    <div v-if="!loaded" class="muted">{{ t('common.loading') }}</div>
    <div v-else>
      <div class="grid grid-4" style="margin-bottom:20px">
        <div class="card">
          <div class="stat" style="font-size:20px">{{ yearRange }}</div>
          <div class="stat-label">{{ t('chart.prize.yearRange') }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ rows.length }}</div>
          <div class="stat-label">{{ t('chart.prize.events') }}</div>
        </div>
        <div class="card">
          <div class="stat" style="font-size:18px">{{ richest ? dEvt(richest.eventName) : '—' }}</div>
          <div class="stat-label">{{ t('chart.prize.richest', { p: richest ? fmtShort(totalOf(richest)) : '—' }) }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ fmtShort(latestYearTotal) }}</div>
          <div class="stat-label">{{ t('chart.prize.latest', { y: latestYear }) }}</div>
        </div>
      </div>

      <div class="card">
        <div class="row" style="margin-bottom:14px">
          <h3 style="margin:0">{{ t('chart.prize.trend') }}</h3>
          <span style="flex:1"></span>
          <select class="input" v-model="limit" style="max-width:200px">
            <option value="10">{{ t('chart.prize.topN', { n: 10 }) }}</option>
            <option value="6">{{ t('chart.prize.topN', { n: 6 }) }}</option>
            <option value="999">{{ t('chart.prize.all') }}</option>
          </select>
        </div>
        <Chart :option="option" :height="520" :on-click="onPointClick" />
      </div>

      <div class="card">
        <div class="row wrap" style="margin-bottom:14px">
          <h3 style="margin:0">{{ t('chart.prize.detail') }}</h3>
          <span class="muted" style="font-size:13px">{{ t('chart.prize.detailCount', { n: filteredRows.length }) }}</span>
          <span style="flex:1"></span>
          <input class="input" v-model="kw" :placeholder="t('chart.prize.search')" style="max-width:220px" />
        </div>
        <div class="scroll-x">
          <table>
            <thead>
              <tr>
                <th>{{ t('chart.col.event') }}</th><th style="width:90px">{{ t('chart.col.level') }}</th>
                <th v-for="y in years" :key="y" style="width:110px">{{ y }}</th>
                <th style="width:120px">{{ t('chart.col.total') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="e in pagedRows" :key="e.eventId">
                <td><router-link :to="`/events/${e.eventId}`">{{ dEvt(e.eventName) }}</router-link></td>
                <td class="muted">{{ e.level }}</td>
                <td v-for="y in years" :key="y" class="muted">{{ prizeOf(e, y) }}</td>
                <td><b>{{ fmtShort(totalOf(e)) }}</b></td>
              </tr>
              <tr v-if="!pagedRows.length">
                <td :colspan="years.length + 3" class="muted">{{ t('chart.noMatch') }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="row" style="margin-top:14px">
          <button class="btn" :disabled="page <= 1" @click="page--">{{ t('event.prev') }}</button>
          <span class="muted" style="font-size:13px">{{ t('common.pageOf', { p: page, t: pageCount }) }}</span>
          <button class="btn" :disabled="page >= pageCount" @click="page++">{{ t('event.next') }}</button>
          <span style="flex:1"></span>
          <select class="input" v-model.number="pageSize" style="max-width:140px">
            <option :value="25">{{ t('event.perPage', { n: 25 }) }}</option>
            <option :value="50">{{ t('event.perPage', { n: 50 }) }}</option>
            <option :value="100">{{ t('event.perPage', { n: 100 }) }}</option>
          </select>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../../api'
import Chart from '../../components/Chart.vue'
import ChartNav from '../../components/ChartNav.vue'
import { t, dEvt } from '../../utils/i18n'

const router = useRouter()
const rows = ref([])
const loaded = ref(false)
const limit = ref('10')
const kw = ref('')
const page = ref(1)
const pageSize = ref(50)

// 明细表：搜索 + 分页（520 项一次性渲染会卡死）
const filteredRows = computed(() => {
  const k = kw.value.trim().toLowerCase()
  const sorted = [...rows.value].sort((a, b) => totalOf(b) - totalOf(a))
  return k ? sorted.filter((e) => (e.eventName || '').toLowerCase().includes(k)) : sorted
})
const pageCount = computed(() =>
  Math.max(1, Math.ceil(filteredRows.value.length / pageSize.value))
)
const pagedRows = computed(() => {
  const s = (page.value - 1) * pageSize.value
  return filteredRows.value.slice(s, s + pageSize.value)
})
watch([kw, pageSize], () => { page.value = 1 })

const years = computed(() =>
  [...new Set(rows.value.flatMap((e) => e.points.map((p) => p.year)))].sort()
)
const yearRange = computed(() => {
  const ys = years.value
  return ys.length ? `${ys[0]}–${ys[ys.length - 1]}` : '—'
})
const latestYear = computed(() => years.value[years.value.length - 1] || null)
const latestYearTotal = computed(() =>
  rows.value.reduce((s, e) => {
    const p = e.points.find((x) => x.year === latestYear.value)
    return s + (p ? p.prize || 0 : 0)
  }, 0)
)
const richest = computed(() =>
  [...rows.value].sort((a, b) => totalOf(b) - totalOf(a))[0] || null
)

function totalOf(e) {
  return (e.points || []).reduce((s, p) => s + (p.prize || 0), 0)
}
function prizeOf(e, y) {
  const p = (e.points || []).find((x) => x.year === y)
  return p && p.prize ? fmtShort(p.prize) : '—'
}
function fmtShort(v) {
  if (!v) return '—'
  if (v >= 1e6) return '£' + (v / 1e6).toFixed(2) + 'M'
  return '£' + Math.round(v / 1000) + 'k'
}

// 参与画线的赛事（按总奖金取前 N）
const shownRows = computed(() => {
  const n = Number(limit.value)
  const sorted = [...rows.value].sort((a, b) => totalOf(b) - totalOf(a))
  return n >= 999 ? sorted : sorted.slice(0, n)
})

const palette = ['#d4af37', '#2fa4a4', '#e0524a', '#3fb96a', '#8a7fd4', '#d98b3a',
  '#4aa3d9', '#c25fa0', '#7fbf4a', '#c9a227', '#5fb3a8', '#a8635a',
  '#6fa8dc', '#b3882f', '#59a06f', '#8f6fbf']

const option = computed(() => ({
  backgroundColor: 'transparent',
  tooltip: {
    trigger: 'axis',
    valueFormatter: (v) => fmtShort(v),
  },
  legend: { textStyle: { color: '#8aa0b3' }, top: 0, type: 'scroll' },
  grid: { left: 80, right: 30, top: 70, bottom: 40 },
  xAxis: {
    type: 'category', data: years.value, boundaryGap: false,
    axisLabel: { color: '#8aa0b3' },
  },
  yAxis: {
    type: 'value', name: t('chart.prize.axis'), nameTextStyle: { color: '#8aa0b3' },
    axisLabel: { color: '#8aa0b3', formatter: (v) => fmtShort(v) },
    splitLine: { lineStyle: { color: '#243845' } },
  },
  series: shownRows.value.map((e, i) => ({
    name: dEvt(e.eventName),
    type: 'line',
    smooth: true,
    symbolSize: 7,
    itemStyle: { color: palette[i % palette.length] },
    lineStyle: { width: 2 },
    data: years.value.map((y) => {
      const p = e.points.find((x) => x.year === y)
      return p && p.prize ? { value: p.prize, eventId: e.eventId } : null
    }),
  })),
}))

function onPointClick(params) {
  const id = params?.data?.eventId
  if (id) router.push(`/events/${id}`)
}

onMounted(async () => {
  try {
    const { data: r } = await api.prizeTrend()
    rows.value = r.data || []
  } catch (e) { /* 忽略 */ }
  loaded.value = true
})
</script>
