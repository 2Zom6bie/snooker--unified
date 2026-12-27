<template>
  <div>
    <div class="page-head">
      <h2>{{ t('seasons.title') }}</h2>
      <p>{{ t('seasons.sub') }}</p>
    </div>

    <div class="card">
      <div class="row wrap" style="gap:12px; align-items:center">
        <input class="input" v-model="kw" :placeholder="t('seasons.search')" style="max-width:300px" />
        <select class="input" v-model="selSeason" style="max-width:200px" @change="onSeasonChange">
          <option v-for="s in seasons" :key="s" :value="s">{{ s }} {{ t('seasons.season') }}</option>
        </select>
        <select class="input" v-model="selLevel" style="max-width:180px">
          <option value="">{{ t('seasons.allLevel') }}</option>
          <option v-for="l in levels" :key="l" :value="l">{{ l }}</option>
        </select>
        <span class="muted" style="margin-left:auto">{{ t('seasons.count', { n: filteredFlat.length }) }}</span>
      </div>
      <p class="muted" style="margin:8px 0 0; font-size:12px">{{ t('seasons.lazyTip') }}</p>
    </div>

    <div v-if="loading" class="card muted" style="padding:24px">{{ t('seasons.loading') }}</div>
    <div v-else-if="!filteredFlat.length" class="card muted" style="padding:24px">{{ t('seasons.empty') }}</div>

    <div v-else class="card">
      <h3 class="season-head">{{ t('seasons.season') }} {{ selSeason }} <span class="muted">({{ filteredFlat.length }})</span></h3>
      <div class="tournament-list">
        <router-link v-for="e in filteredFlat" :key="e.editionId" class="event-item"
                     :to="`/editions/${e.editionId}`">
          <span class="event-name">
            {{ dEvt(e.eventName) }}
            <small v-if="dEvt(e.eventName) !== e.eventName" class="muted">{{ e.eventName }}</small>
          </span>
          <span class="event-info">
            <span v-if="dateLabel(e)" class="date-badge">📅 {{ dateLabel(e) }}</span>
            <span class="badge" v-if="e.eventLevel">{{ e.eventLevel }}</span>
            <span v-if="e.eventType">{{ e.eventType }}</span>
            <span v-if="e.champion">🏆 {{ cnName(e.champion) }}</span>
            <span v-if="e.score">{{ t('seasons.score') }} {{ e.score }}</span>
            <span v-if="e.venue">📍 {{ dNat(e.venue) }}</span>
            <span v-if="e.prizeFundGbp">💰 {{ fmtShort(e.prizeFundGbp) }}</span>
          </span>
        </router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { t, dEvt, dNat, dn } from '../utils/i18n'
import { fmtShort } from '../utils/format'
import { locale } from '../utils/i18n'

const loading = ref(true)
const all = ref([])
const seasons = ref([])
const kw = ref('')
const selSeason = ref('')
const selLevel = ref('')

// 当前赛季（6 月起算新赛季）
function currentSeasonLabel() {
  const n = new Date()
  const y = n.getMonth() + 1 >= 6 ? n.getFullYear() : n.getFullYear() - 1
  return `${y}-${String((y + 1) % 100).padStart(2, '0')}`
}

const levels = computed(() =>
  [...new Set(all.value.map(e => e.eventLevel).filter(Boolean))].sort())

const filteredFlat = computed(() => {
  const k = kw.value.trim().toLowerCase()
  return all.value.filter(e => {
    if (selLevel.value && e.eventLevel !== selLevel.value) return false
    if (k) {
      const hay = `${e.eventName || ''} ${e.champion || ''} ${e.season || ''} ${e.year || ''}`.toLowerCase()
      if (!hay.includes(k)) return false
    }
    return true
  }).sort((a, b) => (a.sortDate || '').localeCompare(b.sortDate || ''))
})

function dateLabel(e) {
  if (e.startDate) {
    return e.endDate && e.endDate !== e.startDate
      ? `${e.startDate} ~ ${e.endDate}` : e.startDate
  }
  return e.sortDate || ''
}

function cnName(n) {
  if (!n) return ''
  return locale.value === 'zh' ? (dn(n) || n) : n
}

async function loadSeason(s) {
  if (!s) return
  loading.value = true
  try {
    const { data: r } = await api.editionsBySeason(s)
    all.value = r.data || []
  } catch (e) { all.value = [] }
  loading.value = false
}

function onSeasonChange() { loadSeason(selSeason.value) }

onMounted(async () => {
  try {
    const { data: r } = await api.seasonList()
    seasons.value = r.data || []
  } catch (e) { seasons.value = [] }
  if (!seasons.value.length) seasons.value = [currentSeasonLabel()]
  // 默认定位到当赛季（找不到就用列表第一个，即最新赛季）
  selSeason.value = seasons.value.includes(currentSeasonLabel())
    ? currentSeasonLabel() : seasons.value[0]
  await loadSeason(selSeason.value)
})
</script>

<style scoped>
.season-head { margin: 4px 0 12px; font-size: 16px; color: var(--gold, #d4af37); }
.tournament-list { display: grid; gap: 8px; }
.event-item {
  display: flex; justify-content: space-between; align-items: center; gap: 12px;
  padding: 10px 12px; border: 1px solid rgba(212,175,55,.18); border-radius: 8px;
  text-decoration: none; color: inherit; flex-wrap: wrap;
}
.event-item:hover { border-color: var(--gold, #d4af37); background: rgba(212,175,55,.05); }
.event-name { font-weight: 600; }
.event-name small { display: block; font-size: 11px; font-weight: 400; }
.event-info { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; font-size: 12px; color: var(--muted, #8aa0b3); }
.date-badge { color: var(--teal, #2fa4a4); }
</style>
