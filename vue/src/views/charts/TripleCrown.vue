<template>
  <div>
    <div class="page-head">
      <h2>{{ t('chart.triple.title') }}</h2>
      <p>
        {{ t('chart.triple.sub') }}
      </p>
    </div>
    <ChartNav />

    <div v-if="!loaded" class="muted">{{ t('common.loading') }}</div>
    <div v-else>
      <div class="grid grid-4" style="margin-bottom:20px">
        <div class="card">
          <div class="stat">{{ rows.length }}</div>
          <div class="stat-label">{{ t('chart.triple.players') }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ totalTitles }}</div>
          <div class="stat-label">{{ t('chart.triple.total') }}</div>
        </div>
        <div class="card">
          <div class="stat" style="font-size:18px">{{ top ? dn(top.name) : '—' }}</div>
          <div class="stat-label">{{ t('chart.triple.top', { n: top ? top.tripleCrown : 0 }) }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ seasonRange }}</div>
          <div class="stat-label">{{ t('chart.triple.window') }}</div>
        </div>
      </div>

      <div class="card">
        <h3>{{ t('chart.triple.rank') }}</h3>
        <Chart :option="option" :height="chartHeight" :on-click="onBarClick" />
      </div>

      <div class="card">
        <h3>{{ t('chart.triple.detail') }}</h3>
        <div class="scroll-x">
          <table>
            <thead>
              <tr>
                <th>{{ t('chart.col.player') }}</th><th>{{ t('chart.col.nat') }}</th><th>{{ t('chart.col.year') }}</th>
                <th style="width:120px">{{ t('chart.col.ranking') }}</th><th style="width:120px">{{ t('chart.col.triple') }}</th><th style="width:160px">{{ t('chart.col.oper') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in enriched" :key="r.playerId">
                <td><router-link :to="`/players/${r.playerId}`">{{ dn(r.name) }}</router-link></td>
                <td class="muted">{{ dNat(r.nationality) }}</td>
                <td class="muted">{{ r.bornYear || '—' }}</td>
                <td>{{ r.rankingTitles ?? '—' }}</td>
                <td><span class="pill pill-red">{{ r.tripleCrown }}</span></td>
                <td><router-link class="muted" :to="`/players/${r.playerId}`">{{ t('chart.viewIntro') }}</router-link></td>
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
const rows = ref([])
const allPlayers = ref([])
const loaded = ref(false)

const sorted = computed(() => [...rows.value].sort((a, b) => b.tripleCrown - a.tripleCrown))
const totalTitles = computed(() => rows.value.reduce((s, r) => s + (r.tripleCrown || 0), 0))
const top = computed(() => sorted.value[0] || null)
const seasonRange = computed(() => '1968–2026')
const chartHeight = computed(() => Math.max(420, sorted.value.length * 40 + 100))

// 与球员档案拼接，补充国籍 / 出生年 / 排名赛冠军
const enriched = computed(() => {
  const map = new Map(allPlayers.value.map((p) => [p.playerId, p]))
  return sorted.value.map((r) => {
    const p = map.get(r.playerId) || {}
    return { ...r, nationality: p.nationality, bornYear: p.bornYear, rankingTitles: p.rankingTitles }
  })
})

const option = computed(() => ({
  backgroundColor: 'transparent',
  tooltip: {
    trigger: 'item',
    formatter: (p) => `${p.data.name}<br/>${t('chart.triple.tip')}<b>${p.data.value}</b><br/><span style="color:#8aa0b3">${t('chart.clickTip')}</span>`,
  },
  grid: { left: 150, right: 70, top: 20, bottom: 30 },
  xAxis: {
    type: 'value', name: t('chart.axisTitles'), minInterval: 1, nameTextStyle: { color: '#8aa0b3' },
    axisLabel: { color: '#8aa0b3' }, splitLine: { lineStyle: { color: '#243845' } },
  },
  yAxis: {
    type: 'category', inverse: true, data: sorted.value.map((r) => dn(r.name)),
    axisLabel: { color: '#e6edf3', fontSize: 12 },
  },
  series: [{
    type: 'bar', barMaxWidth: 24,
    data: sorted.value.map((r) => ({ value: r.tripleCrown, name: dn(r.name), playerId: r.playerId })),
    itemStyle: { color: '#2fa4a4', borderRadius: [0, 4, 4, 0] },
    label: { show: true, position: 'right', color: '#e6edf3', formatter: (p) => p.data.value },
  }],
}))

function onBarClick(params) {
  const id = params?.data?.playerId
  if (id) router.push(`/players/${id}`)
}

onMounted(async () => {
  try {
    const [{ data: r1 }, { data: r2 }] = await Promise.all([api.tripleCrown(), api.listPlayers()])
    rows.value = r1.data || []
    allPlayers.value = r2.data || []
  } catch (e) { /* 忽略 */ }
  loaded.value = true
})
</script>
