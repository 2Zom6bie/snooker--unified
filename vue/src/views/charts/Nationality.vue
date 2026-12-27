<template>
  <div>
    <div class="page-head">
      <h2>{{ t('chart.nat.title') }}</h2>
      <p>
        {{ t('chart.nat.sub', { n: players.length }) }}
      </p>
    </div>
    <ChartNav />

    <div class="note">
      {{ t('chart.nat.note') }}
    </div>

    <div v-if="!loaded" class="muted">{{ t('common.loading') }}</div>
    <div v-else>
      <div class="grid grid-4" style="margin-bottom:20px">
        <div class="card">
          <div class="stat">{{ groups.length }}</div>
          <div class="stat-label">{{ t('chart.nat.countries') }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ players.length }}</div>
          <div class="stat-label">{{ t('chart.nat.totalPlayers') }}</div>
        </div>
        <div class="card">
          <div class="stat" style="font-size:18px">{{ mostPlayers ? mostPlayers.nationality : '—' }}</div>
          <div class="stat-label">{{ t('chart.nat.mostPlayers', { n: mostPlayers ? mostPlayers.count : 0 }) }}</div>
        </div>
        <div class="card">
          <div class="stat" style="font-size:18px">{{ mostTitles ? mostTitles.nationality : '—' }}</div>
          <div class="stat-label">{{ t('chart.nat.mostTitles', { n: mostTitles ? mostTitles.titles : 0 }) }}</div>
        </div>
      </div>

      <div class="card">
        <h3>{{ t('chart.nat.vs') }}</h3>
        <Chart :option="option" :height="chartHeight" />
      </div>

      <div class="card">
        <h3>{{ t('chart.nat.detail') }}</h3>
        <div class="scroll-x">
          <table>
            <thead>
              <tr>
                <th>{{ t('chart.col.nat') }}</th><th style="width:110px">{{ t('chart.nat.totalPlayers') }}</th>
                <th style="width:130px">{{ t('chart.col.ranking') }}</th><th style="width:130px">{{ t('chart.col.triple') }}</th><th style="width:110px">{{ t('chart.col.total') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="g in groups" :key="g.nationality">
                <td>{{ g.nationality }}</td>
                <td><b>{{ g.count }}</b></td>
                <td>{{ g.ranking }}</td>
                <td><span class="pill pill-red" v-if="g.triple">{{ g.triple }}</span><span v-else class="muted">0</span></td>
                <td>{{ g.titles }}</td>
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
import { api } from '../../api'
import Chart from '../../components/Chart.vue'
import ChartNav from '../../components/ChartNav.vue'
import { t, dNat } from '../../utils/i18n'

const players = ref([])
const loaded = ref(false)

// 按国籍聚合
const groups = computed(() => {
  const m = new Map()
  for (const p of players.value) {
    const n = p.nationality ? dNat(p.nationality) : t('chart.nat.unknown')
    if (!m.has(n)) m.set(n, { nationality: n, count: 0, ranking: 0, triple: 0, titles: 0 })
    const g = m.get(n)
    g.count += 1
    g.ranking += p.rankingTitles || 0
    g.triple += p.tripleCrownTitles || 0
    g.titles = g.ranking + g.triple
  }
  return [...m.values()].sort((a, b) => b.count - a.count)
})

const mostPlayers = computed(() => groups.value[0] || null)
const mostTitles = computed(() =>
  [...groups.value].sort((a, b) => b.titles - a.titles)[0] || null
)
// 只画前 18 名，避免图表过高；其余在表格中查看
const shown = computed(() => groups.value.slice(0, 18))
const chartHeight = computed(() => Math.max(460, shown.value.length * 36 + 120))

const option = computed(() => ({
  backgroundColor: 'transparent',
  tooltip: {
    trigger: 'axis',
    axisPointer: { type: 'shadow' },
  },
  legend: { textStyle: { color: '#8aa0b3' }, top: 0 },
  grid: { left: 150, right: 60, top: 40, bottom: 30 },
  xAxis: {
    type: 'value', name: t('chart.axisCount'), nameTextStyle: { color: '#8aa0b3' },
    axisLabel: { color: '#8aa0b3' }, splitLine: { lineStyle: { color: '#243845' } },
  },
  yAxis: {
    type: 'category', inverse: true, data: shown.value.map((g) => g.nationality),
    axisLabel: { color: '#e6edf3', fontSize: 12 },
  },
  series: [
    {
      name: t('chart.nat.totalPlayers'), type: 'bar', barMaxWidth: 12,
      data: shown.value.map((g) => g.count),
      itemStyle: { color: '#2fa4a4', borderRadius: [0, 4, 4, 0] },
    },
    {
      name: t('chart.col.total'), type: 'bar', barMaxWidth: 12,
      data: shown.value.map((g) => g.titles),
      itemStyle: { color: '#d4af37', borderRadius: [0, 4, 4, 0] },
    },
  ],
}))

onMounted(async () => {
  try {
    const { data: r } = await api.listPlayers()
    players.value = r.data || []
  } catch (e) { /* 忽略 */ }
  loaded.value = true
})
</script>
