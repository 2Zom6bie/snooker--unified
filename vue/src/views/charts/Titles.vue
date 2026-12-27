<template>
  <div>
    <div class="page-head">
      <h2>{{ t('chart.titles.title') }}</h2>
      <p>
        {{ t('chart.titles.sub') }}
      </p>
    </div>
    <ChartNav />

    <div v-if="!loaded" class="muted">{{ t('common.loading') }}</div>
    <div v-else>
      <div class="grid grid-5" style="margin-bottom:20px">
        <div class="card">
          <div class="stat" style="color:#d4af37">{{ fmt(totalTitlesSum) }}</div>
          <div class="stat-label">{{ t('chart.titles.totalSum') }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ fmt(rankingTotal) }}</div>
          <div class="stat-label">{{ t('chart.titles.rankingSum') }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ fmt(tripleTotal) }}</div>
          <div class="stat-label">{{ t('chart.titles.tripleSum') }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ fmt(centuryTotal) }}</div>
          <div class="stat-label">{{ t('chart.titles.centurySum') }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ players.length }}</div>
          <div class="stat-label">{{ t('chart.titles.players') }}</div>
        </div>
      </div>

      <div class="card">
        <div class="row wrap" style="margin-bottom:14px">
          <h3 style="margin:0">{{ metricLabel }}</h3>
          <span style="flex:1"></span>
          <button class="btn" :class="{ active: metric === 'total' }" @click="metric = 'total'">
            {{ t('chart.m.total') }}
          </button>
          <button class="btn" :class="{ active: metric === 'ranking' }" @click="metric = 'ranking'">
            {{ t('chart.m.ranking') }}
          </button>
          <button class="btn" :class="{ active: metric === 'triple' }" @click="metric = 'triple'">
            {{ t('chart.m.triple') }}
          </button>
          <button class="btn" :class="{ active: metric === 'century' }" @click="metric = 'century'">
            {{ t('chart.m.century') }}
          </button>
        </div>
        <Chart :option="option" :height="520" :on-click="onBarClick" />
      </div>

      <div class="card">
        <div class="row wrap" style="margin-bottom:14px">
          <h3 style="margin:0">{{ t('chart.titles.topList', { m: metricLabel, n: tableRows.length }) }}</h3>
          <span class="muted" style="font-size:13px">{{ t('chart.titles.onlyWith') }}</span>
          <span style="flex:1"></span>
          <input class="input" v-model="kw" :placeholder="t('players.search')" style="max-width:200px" />
          <select class="input" v-model.number="topN" style="max-width:140px">
            <option :value="20">{{ t('chart.titles.topN', { n: 20 }) }}</option>
            <option :value="50">{{ t('chart.titles.topN', { n: 50 }) }}</option>
            <option :value="100">{{ t('chart.titles.topN', { n: 100 }) }}</option>
          </select>
        </div>
        <div class="scroll-x">
          <table>
            <thead>
              <tr>
                <th style="width:60px">#</th>
                <th>{{ t('chart.col.player') }}</th>
                <th style="width:100px">{{ t('chart.col.nat') }}</th>
                <th style="width:80px">{{ t('chart.col.year') }}</th>
                <th style="width:100px">{{ t('chart.col.totalTitles') }}</th>
                <th style="width:100px">{{ t('chart.col.ranking') }}</th>
                <th style="width:100px">{{ t('chart.col.triple') }}</th>
                <th style="width:100px">{{ t('chart.col.century') }}</th>
                <th style="width:100px">{{ t('chart.col.oper') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(p, i) in tableRows" :key="p.playerId">
                <td class="muted">{{ i + 1 }}</td>
                <td><router-link :to="`/players/${p.playerId}`">{{ dn(p.nameEn) }}</router-link></td>
                <td class="muted">{{ dNat(p.nationality) }}</td>
                <td class="muted">{{ p.bornYear || '—' }}</td>
                <td><b style="color:#d4af37">{{ p.totalTitles || 0 }}</b></td>
                <td><b>{{ p.rankingTitles || 0 }}</b></td>
                <td><b>{{ p.tripleCrownTitles || 0 }}</b></td>
                <td class="muted">{{ p.centuryBreaks || 0 }}</td>
                <td><router-link class="muted" :to="`/players/${p.playerId}`">{{ t('chart.viewIntro') }}</router-link></td>
              </tr>
              <tr v-if="!tableRows.length">
                <td colspan="9" class="muted">{{ t('chart.noMatch') }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../../api'
import Chart from '../../components/Chart.vue'
import ChartNav from '../../components/ChartNav.vue'
import { t, dn, dNat } from '../../utils/i18n'

const router = useRouter()
const players = ref([])
const loaded = ref(false)
const metric = ref('total')
const kw = ref('')
const topN = ref(50)

const METRIC = {
  total: { labelKey: 'chart.m.total', key: 'totalTitles', color: '#d4af37' },
  ranking: { labelKey: 'chart.m.ranking', key: 'rankingTitles', color: '#e0524a' },
  triple: { labelKey: 'chart.m.triple', key: 'tripleCrownTitles', color: '#c0653f' },
  century: { labelKey: 'chart.m.century', key: 'centuryBreaks', color: '#2fa4a4' },
}
const metricLabel = computed(() => t(METRIC[metric.value].labelKey))

const totalTitlesSum = computed(() =>
  players.value.reduce((s, p) => s + (p.totalTitles || 0), 0))
const rankingTotal = computed(() =>
  players.value.reduce((s, p) => s + (p.rankingTitles || 0), 0))
const tripleTotal = computed(() =>
  players.value.reduce((s, p) => s + (p.tripleCrownTitles || 0), 0))
const centuryTotal = computed(() =>
  players.value.reduce((s, p) => s + (p.centuryBreaks || 0), 0))

// 有该项记录的球员，按数值降序
const ranked = computed(() => {
  const key = METRIC[metric.value].key
  return players.value
    .filter((p) => (p[key] || 0) > 0)
    .sort((a, b) => (b[key] || 0) - (a[key] || 0))
})

const tableRows = computed(() => {
  const k = kw.value.trim().toLowerCase()
  const base = k
    ? ranked.value.filter((p) =>
        (p.nameEn || '').toLowerCase().includes(k) ||
        (p.nameCn || '').includes(k))
    : ranked.value
  return base.slice(0, topN.value)
})

const chartRows = computed(() => ranked.value.slice(0, 20).reverse())

const option = computed(() => {
  const key = METRIC[metric.value].key
  const color = METRIC[metric.value].color
  return {
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'item',
      formatter: (p) => {
        const d = p.data
        return `${d.name}<br/>${metricLabel.value}：<b>${d.value}</b>`
      },
    },
    grid: { left: 150, right: 60, top: 20, bottom: 40 },
    xAxis: {
      type: 'value', name: metricLabel.value, nameTextStyle: { color: '#8aa0b3' },
      axisLabel: { color: '#8aa0b3' },
      splitLine: { lineStyle: { color: '#243845' } },
      minInterval: 1,
    },
    yAxis: {
      type: 'category',
      data: chartRows.value.map((p) => dn(p.nameEn)),
      axisLabel: { color: '#8aa0b3', fontSize: 12 },
      axisLine: { lineStyle: { color: '#243845' } },
    },
    series: [{
      type: 'bar',
      barMaxWidth: 20,
      itemStyle: { color, borderRadius: [0, 4, 4, 0] },
      label: { show: true, position: 'right', color: '#8aa0b3', fontSize: 11 },
      data: chartRows.value.map((p) => ({ value: p[key] || 0, name: dn(p.nameEn), playerId: p.playerId })),
    }],
  }
})

function onBarClick(params) {
  const id = params?.data?.playerId
  if (id) router.push(`/players/${id}`)
}

function fmt(v) {
  return (v || 0).toLocaleString('en-US')
}

onMounted(async () => {
  try {
    const { data: r } = await api.listPlayers()
    players.value = r.data || []
  } catch (e) { /* 忽略 */ }
  loaded.value = true
})
</script>
