<template>
  <div>
    <h2>{{ t('h2h.title') }}</h2>
    <p class="muted" style="margin:-6px 0 16px">
      {{ t('h2h.sub') }}
    </p>

    <div class="card">
      <div class="grid grid-2">
        <PlayerPicker :label="t('predict.playerA')" v-model="a" />
        <PlayerPicker :label="t('predict.playerB')" v-model="b" />
      </div>
      <div class="row" style="margin-top:12px; align-items:center; gap:10px">
        <button class="btn" :disabled="!a || !b || a.playerId === b.playerId" @click="run">
          {{ loading ? t('h2h.querying') : t('h2h.query') }}
        </button>
        <button class="btn-ghost" v-if="a && b" @click="swap">{{ t('h2h.swap') }}</button>
        <span v-if="a && b && a.playerId === b.playerId" class="muted">{{ t('h2h.same') }}</span>
      </div>
    </div>

    <div v-if="error" class="card"><span class="pill pill-red">{{ error }}</span></div>

    <div v-if="res" class="grid grid-2">
      <div class="card">
        <h3>{{ t('h2h.total') }}</h3>
        <div class="score-line">
          <div class="side-a">
            <router-link :to="`/players/${res.playerAId}`">{{ dn(res.playerA) }}</router-link>
            <div class="big">{{ res.winsA }}</div>
          </div>
          <div class="vs">
            <div class="muted">{{ res.matches }}{{ t('h2h.matches') }}</div>
            <div class="ratio">{{ res.winRateA }}% : {{ res.winRateB }}%</div>
            <div v-if="res.matchesLogged != null && res.matchesLogged < res.matches" class="muted" style="font-size:11px">
              {{ t('h2h.logged', { n: res.matchesLogged }) }}
            </div>
          </div>
          <div class="side-b">
            <router-link :to="`/players/${res.playerBId}`">{{ dn(res.playerB) }}</router-link>
            <div class="big">{{ res.winsB }}</div>
          </div>
        </div>
        <Chart :option="ringOption" :height="230" />
        <div v-if="res.lastEvent" class="muted" style="font-size:12px">
          {{ t('h2h.last') }}{{ res.lastEvent }}
        </div>
      </div>

      <div class="card">
        <h3>{{ t('h2h.byYear') }}</h3>
        <Chart v-if="res.byYear && res.byYear.length" :option="yearOption" :height="300" />
        <div v-else class="muted">{{ t('h2h.noYear') }}</div>
      </div>
    </div>

    <div v-if="res" class="grid grid-2">
      <div class="card">
        <h3>{{ t('h2h.byEvent') }}</h3>
        <div v-if="res.byEvent && res.byEvent.length" class="scroll-box" style="max-height:300px">
          <div v-for="e in res.byEvent" :key="e.event" class="ev-row">
            <span style="flex:1">{{ dEvt(e.event) }}</span>
            <b class="wa">{{ e.winsA }}</b>
            <span class="muted">-</span>
            <b class="wb">{{ e.winsB }}</b>
          </div>
        </div>
        <div v-else class="muted">{{ t('h2h.noEvent') }}</div>
      </div>

      <div class="card">
        <h3>{{ t('h2h.recent') }}</h3>
        <div class="scroll-box" style="max-height:300px">
          <div v-for="m in res.recentMatches || []" :key="m.matchId" class="mt-row">
            <span class="muted y">{{ m.year }}</span>
            <span class="ev">{{ dEvt(m.event) }}</span>
            <span class="tag rd">{{ roundCn(m.round) }}</span>
            <span class="nm" :class="{ w: m.winnerId === res.playerAId }">{{ dn(m.player1) }}</span>
            <b class="sc">{{ m.score || '—' }}</b>
            <span class="nm" :class="{ w: m.winnerId === res.playerBId }">{{ dn(m.player2) }}</span>
          </div>
          <div v-if="!(res.recentMatches || []).length" class="muted">{{ t('h2h.noDetail') }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api'
import Chart from '../components/Chart.vue'
import PlayerPicker from '../components/PlayerPicker.vue'
import { t, dn, dEvt, locale } from '../utils/i18n'

const route = useRoute()
const router = useRouter()

const a = ref(null)
const b = ref(null)
const res = ref(null)
const loading = ref(false)
const error = ref('')
const totalMatchesAll = ref(0)

const ROUND_CN = {
  Final: '决赛', SF: '半决赛', QF: '八强', R16: '16强', R32: '32强',
  R64: '64强', R128: '128强', Qualifying: '资格赛', Group: '小组赛',
}
const roundCn = (n) => (locale.value === 'en' ? (n || '—') : (ROUND_CN[n] || n || '—'))

const ringOption = computed(() => ({
  backgroundColor: 'transparent',
  tooltip: { trigger: 'item' },
  legend: { bottom: 0, textStyle: { color: '#8aa0b3' } },
  series: [{
    type: 'pie', radius: ['55%', '75%'], center: ['50%', '45%'],
    label: { color: '#e6edf3', formatter: '{b}\n{c}' + t('h2h.winSuffix') },
    data: [
      { name: dn(res.value?.playerA) || 'A', value: res.value?.winsA || 0, itemStyle: { color: '#d4af37' } },
      { name: dn(res.value?.playerB) || 'B', value: res.value?.winsB || 0, itemStyle: { color: '#2fa4a4' } },
    ],
  }],
}))

const yearOption = computed(() => {
  const ys = res.value?.byYear || []
  return {
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis' },
    legend: { data: [t('h2h.winA'), t('h2h.winB')], textStyle: { color: '#8aa0b3' }, top: 0 },
    grid: { left: 40, right: 16, top: 34, bottom: 26 },
    xAxis: {
      type: 'category', data: ys.map(y => y.year),
      axisLabel: { color: '#8aa0b3', fontSize: 11 },
      axisLine: { lineStyle: { color: '#243845' } },
    },
    yAxis: {
      type: 'value', minInterval: 1,
      axisLabel: { color: '#8aa0b3' }, splitLine: { lineStyle: { color: '#1c2b36' } },
    },
    series: [
      { name: t('h2h.winA'), type: 'bar', stack: 'h', data: ys.map(y => y.winsA), itemStyle: { color: '#d4af37' } },
      { name: t('h2h.winB'), type: 'bar', stack: 'h', data: ys.map(y => y.winsB), itemStyle: { color: '#2fa4a4' } },
    ],
  }
})

async function query(aid, bid) {
  if (!aid || !bid || aid === bid) return
  loading.value = true
  error.value = ''
  try {
    const { data: r } = await api.headToHead(aid, bid)
    res.value = (r && r.code === 0) ? r.data : null
    if (!res.value) error.value = (r && r.message) || t('predict.fail')
  } catch (e) {
    error.value = t('predict.fail') + '：' + ((e.response?.data?.message) || e.message)
    res.value = null
  } finally {
    loading.value = false
  }
}

async function run() {
  if (!a.value || !b.value) return
  router.replace({ query: { a: a.value.playerId, b: b.value.playerId } })
  await query(a.value.playerId, b.value.playerId)
}

function swap() {
  const tv = a.value; a.value = b.value; b.value = tv
  if (res.value) run()
}

async function pickByName(name, slot) {
  const { data: r } = await api.listPlayers(name)
  const p = (r?.data || [])[0]
  if (!p) return null
  if (slot === 'a') a.value = p; else b.value = p
  return p
}

onMounted(async () => {
  const qa = route.query.a
  const qb = route.query.b
  if (qa || qb) {
    const one = async (id) => {
      try {
        const { data: r } = await api.playerDetail(id)
        return (r && r.code === 0) ? (r.data?.player || r.data) : null
      } catch (e) { return null }
    }
    if (qa) a.value = await one(qa)
    if (qb) b.value = await one(qb)
    if (a.value && b.value) await query(qa, qb)
    return
  }
  // 默认给一组经典对决
  const pa = await pickByName("Ronnie O'Sullivan", 'a')
  const pb = await pickByName('John Higgins', 'b')
  if (pa && pb) await query(pa.playerId, pb.playerId)
})
</script>

<style scoped>
.score-line {
  display: flex; align-items: center; justify-content: space-around;
  gap: 12px; margin: 6px 0 10px;
}
.side-a, .side-b { text-align: center; }
.big { font-size: 34px; font-weight: 700; color: #d4af37; line-height: 1.1; }
.side-b .big { color: #2fa4a4; }
.vs { text-align: center; }
.ratio { font-size: 15px; font-weight: 600; }
.ev-row, .mt-row {
  display: flex; align-items: center; gap: 8px;
  padding: 5px 0; border-bottom: 1px solid #1c2b36; font-size: 13px;
}
.wa { color: #d4af37; min-width: 22px; text-align: right; }
.wb { color: #2fa4a4; min-width: 22px; }
.mt-row .y { min-width: 36px; }
.mt-row .ev { flex: 1; }
.mt-row .rd { font-size: 11px; }
.mt-row .nm { min-width: 90px; }
.mt-row .nm.w { font-weight: 600; color: #d4af37; }
.mt-row .sc { font-variant-numeric: tabular-nums; min-width: 46px; text-align: center; }
</style>
