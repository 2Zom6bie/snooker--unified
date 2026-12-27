<template>
  <div>
    <div class="page-head">
      <h2>{{ t('dash.title') }}</h2>
      <p>{{ t('dash.sub') }}</p>
    </div>

    <div v-if="!loaded" class="muted">{{ t('dash.loading') }}</div>
    <div v-else>
      <!-- 当赛季比赛：首屏第一优先展示 -->
      <div class="card season-hero" style="margin-bottom:24px">
        <div class="row" style="justify-content:space-between; align-items:center; margin-bottom:12px">
          <h3 style="margin:0">{{ t('dash.curSeason') }} · {{ curSeason }} <span class="muted" style="font-size:14px;font-weight:400">({{ curSeasonEvents.length }})</span></h3>
          <router-link to="/seasons" class="btn-ghost">{{ t('dash.viewAllSeasons') }} →</router-link>
        </div>
        <div v-if="curLoading" class="muted">{{ t('common.loading') }}</div>
        <div v-else-if="!curSeasonEvents.length" class="muted">{{ t('dash.noCurSeason') }}</div>
        <div v-else class="cur-grid">
          <router-link v-for="e in curSeasonEvents" :key="e.editionId" class="cur-item"
                       :to="`/editions/${e.editionId}`">
            <div class="cur-name">{{ dEvt(e.eventName) }}</div>
            <div class="cur-meta">
              <span v-if="e.startDate" class="date-badge">📅 {{ e.endDate && e.endDate !== e.startDate ? e.startDate + '~' + e.endDate : e.startDate }}</span>
              <span v-if="e.champion">🏆 {{ cnName(e.champion) }}</span>
              <span v-if="e.eventLevel" class="badge">{{ e.eventLevel }}</span>
            </div>
          </router-link>
        </div>
      </div>

      <div class="grid grid-4" style="margin-bottom:24px">
        <div class="card">
          <div class="stat">{{ seasons }}</div>
          <div class="stat-label">{{ t('dash.seasons') }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ no1Count }}</div>
          <div class="stat-label">{{ t('dash.no1') }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ tripleTotal }}</div>
          <div class="stat-label">{{ t('dash.tripleTotal') }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ eventCount }}</div>
          <div class="stat-label">{{ t('dash.events') }}</div>
        </div>
      </div>

      <div class="grid grid-3">
        <router-link class="hub-card" to="/charts/titles">
          <h3>{{ t('dash.hubTitles') }}</h3>
          <p>
            {{ t('dash.hubTitlesDesc') }}<br />
            <span class="muted">{{ t('dash.rankTotal', { n: rankTotal }) }}</span>
          </p>
        </router-link>

        <router-link class="hub-card" to="/charts/world-no1">
          <h3>{{ t('dash.hubNo1') }}</h3>
          <p>
            {{ t('dash.hubNo1Desc') }}<br />
            <span class="muted">{{ t('dash.hubNo1Sub', { n: seasons }) }}</span>
          </p>
        </router-link>

        <router-link class="hub-card" to="/charts/triple-crown">
          <h3>{{ t('dash.hubTriple') }}</h3>
          <p>
            {{ t('dash.hubTripleDesc') }}<br />
            <span class="muted">{{ t('dash.hubTripleSub', { n: tripleCount }) }}</span>
          </p>
        </router-link>

        <router-link class="hub-card" to="/charts/nationality">
          <h3>{{ t('dash.hubNation') }}</h3>
          <p>
            {{ t('dash.hubNationDesc', { n: playerCount }) }}<br />
            <span class="muted">{{ t('dash.hubNationSub', { n: nationCount }) }}</span>
          </p>
        </router-link>

        <router-link class="hub-card" to="/charts/prize-trend">
          <h3>{{ t('dash.hubPrize') }}</h3>
          <p>
            {{ t('dash.hubPrizeDesc') }}<br />
            <span class="muted">{{ t('dash.hubPrizeSub', { n: eventCount }) }}</span>
          </p>
        </router-link>
      </div>

      <div class="note" style="margin-top:22px">
        {{ t('dash.note') }}
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { t, dEvt, dn, locale } from '../utils/i18n'

const data = ref(null)
const events = ref([])
const loaded = ref(false)
const curSeasonEvents = ref([])
const curLoading = ref(true)

function currentSeasonLabel() {
  const n = new Date()
  const y = n.getMonth() + 1 >= 6 ? n.getFullYear() : n.getFullYear() - 1
  return `${y}-${String((y + 1) % 100).padStart(2, '0')}`
}
const curSeason = currentSeasonLabel()
function cnName(n) { return n && locale.value === 'zh' ? (dn(n) || n) : n }

const seasons = computed(() => data.value?.worldNo1?.length || 0)
const no1Count = computed(() => {
  const rows = data.value?.worldNo1 || []
  return new Set(rows.map((r) => r.playerId)).size
})
const tripleCount = computed(() => data.value?.tripleCrown?.length || 0)
const tripleTotal = computed(() =>
  (data.value?.tripleCrown || []).reduce((s, r) => s + (r.tripleCrown || 0), 0)
)
const nationCount = computed(() => data.value?.heatmap?.length || 0)
const rankTotal = computed(() => data.value?.rankTotal ?? 0)
const playerCount = computed(() => data.value?.playerCount ?? 0)
const eventCount = computed(() => events.value.length)

onMounted(async () => {
  try {
    // 只取聚合后的大屏数据 + 赛事列表；球员统计已并入 overview，不再拉全量 1.4 万球员
    const [{ data: d }, { data: de }] = await Promise.all([
      api.dashboardOverview(),
      api.listEvents(),
    ])
    data.value = d.data
    events.value = de.data || []
  } catch (e) { /* 忽略 */ }
  loaded.value = true
  // 当赛季赛事（独立于主数据，失败不影响大屏其它区块）
  try {
    const { data: r } = await api.editionsBySeason(curSeason)
    curSeasonEvents.value = r.data || []
  } catch (e) { curSeasonEvents.value = [] }
  curLoading.value = false
})
</script>

<style scoped>
.season-hero { border-left: 3px solid var(--gold); }
.cur-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 10px; }
.cur-item {
  display: block; padding: 10px 12px; border: 1px solid rgba(200,169,81,.2);
  border-radius: 8px; text-decoration: none; color: inherit; transition: border-color .15s;
}
.cur-item:hover { border-color: var(--gold); background: rgba(200,169,81,.05); }
.cur-name { font-weight: 600; font-size: 14px; margin-bottom: 6px; }
.cur-meta { display: flex; gap: 8px; flex-wrap: wrap; font-size: 12px; color: var(--muted); }
.date-badge { color: #2fa4a4; }
.badge { background: rgba(200,169,81,.15); border-radius: 4px; padding: 0 6px; }
.btn-ghost { color: var(--gold); text-decoration: none; font-size: 13px; }
</style>
