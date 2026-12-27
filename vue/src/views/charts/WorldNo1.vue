<template>
  <div>
    <div class="page-head">
      <h2>{{ t('chart.no1.title') }}</h2>
      <p>
        {{ t('chart.no1.sub') }}
      </p>
    </div>
    <ChartNav />

    <div v-if="!loaded" class="muted">{{ t('common.loading') }}</div>
    <div v-else>
      <div class="grid grid-4" style="margin-bottom:20px">
        <div class="card">
          <div class="stat">{{ rows.length }}</div>
          <div class="stat-label">{{ t('dash.seasons') }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ players.length }}</div>
          <div class="stat-label">{{ t('chart.no1.players') }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ top ? top.seasons : 0 }}</div>
          <div class="stat-label">{{ t('chart.no1.longest') }} · {{ top ? dn(top.name) : '—' }}</div>
        </div>
        <div class="card">
          <div class="stat" style="font-size:18px">{{ latest ? dn(latest.playerName) : '—' }}</div>
          <div class="stat-label">{{ t('chart.no1.latest', { s: latest ? latest.season : '—' }) }}</div>
        </div>
      </div>

      <div class="card">
        <h3>{{ t('chart.no1.rank') }}</h3>
        <Chart :option="option" :height="chartHeight" :on-click="onBarClick" />
      </div>

      <div class="card">
        <h3>{{ t('chart.no1.bySeason', { n: rows.length }) }}</h3>
        <div class="scroll-x">
          <table>
            <thead>
              <tr><th style="width:160px">{{ t('chart.col.season') }}</th><th>{{ t('chart.col.no1') }}</th><th style="width:220px">{{ t('chart.col.oper') }}</th></tr>
            </thead>
            <tbody>
              <tr v-for="r in rows" :key="r.season">
                <td class="muted">{{ r.season }}</td>
                <td><router-link :to="`/players/${r.playerId}`">{{ dn(r.playerName) }}</router-link></td>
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
import { t, dn } from '../../utils/i18n'

const router = useRouter()
const rows = ref([])
const loaded = ref(false)

// 按球员聚合：登顶过的赛季数 / 首次 / 末次
const players = computed(() => {
  const m = new Map()
  for (const r of rows.value) {
    if (!m.has(r.playerId)) {
      m.set(r.playerId, { playerId: r.playerId, name: r.playerName, seasons: 0, from: r.season, to: r.season })
    }
    const o = m.get(r.playerId)
    o.seasons += 1
    o.to = r.season
  }
  return [...m.values()]
})

const sorted = computed(() => [...players.value].sort((a, b) => b.seasons - a.seasons))
const top = computed(() => sorted.value[0] || null)
const latest = computed(() => rows.value[rows.value.length - 1] || null)
const chartHeight = computed(() => Math.max(420, sorted.value.length * 34 + 100))

const option = computed(() => ({
  backgroundColor: 'transparent',
  tooltip: {
    trigger: 'item',
    formatter: (p) => `${p.data.name}<br/>${t('chart.no1.tip')}<b>${p.data.value}</b><br/><span style="color:#8aa0b3">${t('chart.clickTip')}</span>`,
  },
  grid: { left: 150, right: 70, top: 20, bottom: 30 },
  xAxis: {
    type: 'value', name: t('chart.seasonCount'), minInterval: 1, nameTextStyle: { color: '#8aa0b3' },
    axisLabel: { color: '#8aa0b3' }, splitLine: { lineStyle: { color: '#243845' } },
  },
  yAxis: {
    type: 'category', inverse: true, data: sorted.value.map((p) => dn(p.name)),
    axisLabel: { color: '#e6edf3', fontSize: 12 },
  },
  series: [{
    type: 'bar', barMaxWidth: 22,
    data: sorted.value.map((p) => ({ value: p.seasons, name: dn(p.name), playerId: p.playerId })),
    itemStyle: { color: '#d4af37', borderRadius: [0, 4, 4, 0] },
    label: { show: true, position: 'right', color: '#e6edf3', formatter: (p) => p.data.value },
  }],
}))

function onBarClick(params) {
  const id = params?.data?.playerId
  if (id) router.push(`/players/${id}`)
}

onMounted(async () => {
  try {
    const { data: r } = await api.worldNo1()
    rows.value = r.data || []
  } catch (e) { /* 忽略 */ }
  loaded.value = true
})
</script>
