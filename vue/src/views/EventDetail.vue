<template>
  <div v-if="event">
    <h2>{{ dEvt(event.name) }}
      <span class="muted" v-if="dEvt(event.name) !== event.name">{{ event.name }} · </span>
      <span class="muted">{{ event.type }} / {{ event.level }}</span>
    </h2>
    <p class="muted" style="margin:-6px 0 16px">
      {{ t('event.summary', { e: editions.length, c: championRows.length }) }}<span v-if="yearRange">（{{ yearRange }}）</span>
    </p>

    <div class="card">
      <div class="row wrap" style="align-items:center; gap:10px; margin-bottom:14px">
        <h3 style="margin:0">{{ t('event.champions') }}</h3>
        <span class="muted" style="font-size:13px">{{ t('event.newestFirst') }}</span>
        <span style="flex:1"></span>
        <input class="input" v-model="kw" :placeholder="t('event.search')" style="max-width:200px" />
        <select class="input" v-model.number="pageSize" style="max-width:120px">
          <option :value="20">{{ t('event.perPage', { n: 20 }) }}</option>
          <option :value="50">{{ t('event.perPage', { n: 50 }) }}</option>
          <option :value="100">{{ t('event.perPage', { n: 100 }) }}</option>
        </select>
      </div>

      <div class="scroll-x">
        <table>
          <thead>
            <tr>
              <th style="width:70px">{{ t('event.col.year') }}</th>
              <th style="width:160px">{{ t('event.col.venue') }}</th>
              <th>{{ t('event.col.champion') }}</th>
              <th>{{ t('event.col.runner') }}</th>
              <th style="width:80px">{{ t('event.col.score') }}</th>
              <th style="width:110px">{{ t('event.col.prize') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="c in pagedRows" :key="c.editionId">
              <td>{{ c.year }}</td>
              <td class="muted">{{ dVenue(c.venue) }}</td>
              <td>
                <router-link v-if="c.championId" :to="`/players/${c.championId}`"><b>{{ c.champion }}</b></router-link>
                <span v-else class="muted">{{ c.champion }}</span>
              </td>
              <td>
                <router-link v-if="nameMap[c.runnerUp]" :to="`/players/${nameMap[c.runnerUp]}`">{{ c.runnerUp }}</router-link>
                <span v-else class="muted">{{ c.runnerUp || '—' }}</span>
              </td>
              <td>{{ c.score || '—' }}</td>
              <td>{{ fmtShort(c.prizeFundGbp) }}</td>
            </tr>
            <tr v-if="!pagedRows.length">
              <td colspan="6" class="muted">{{ t('event.noMatch') }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-if="totalPages > 1" class="row" style="margin-top:12px; align-items:center; gap:8px">
        <button class="btn-ghost" :disabled="page <= 1" @click="page--">{{ t('event.prev') }}</button>
        <span class="muted" style="font-size:13px">{{ t('common.pageOf', { p: page, t: totalPages }) }}</span>
        <button class="btn-ghost" :disabled="page >= totalPages" @click="page++">{{ t('event.next') }}</button>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="card">
        <h3>{{ t('event.multiWin') }}</h3>
        <div v-if="multiWinners.length" class="scroll-box" style="max-height:280px">
          <div v-for="(w, i) in multiWinners" :key="w.name" class="row"
               style="margin-bottom:8px; align-items:center; gap:8px">
            <span class="tag">{{ i + 1 }}</span>
            <router-link v-if="w.id" :to="`/players/${w.id}`" style="flex:1">{{ w.name }}</router-link>
            <span v-else style="flex:1">{{ w.name }}</span>
            <b>{{ w.count }}{{ t('event.times') }}</b>
          </div>
        </div>
        <div v-else class="muted">{{ t('event.noMulti') }}</div>
      </div>
    </div>

    <div class="card" style="margin-top:16px">
      <div class="row wrap" style="align-items:center; gap:10px; margin-bottom:12px">
        <h3 style="margin:0">{{ t('event.bracket') }}</h3>
        <span class="muted" style="font-size:13px">{{ t('event.bracketHint') }}</span>
        <span style="flex:1"></span>
        <select class="input" v-model="selEdition" @change="loadBracket" style="max-width:280px">
          <option v-for="e in editionsDesc" :key="e.editionId" :value="e.editionId">
            {{ e.year }} {{ dVenue(e.venue) }}
          </option>
        </select>
      </div>
      <div v-if="bracket && bracket.champion" class="row" style="align-items:center; gap:8px; margin-bottom:10px">
        <span class="tag">{{ t('player.champion') }}</span>
        <router-link :to="`/players/${bracket.championId}`"><b>{{ bracket.champion }}</b></router-link>
        <span v-if="bracket.year" class="muted">{{ bracket.year }}</span>
        <span v-if="bracket.venue" class="muted">{{ dVenue(bracket.venue) }}</span>
      </div>
      <Bracket :rounds="bracket ? bracket.rounds || [] : []" />
    </div>
  </div>
  <div v-else class="muted" style="padding:24px">{{ t('common.loading') }}</div>
</template>

<script setup>
import { ref, onMounted, computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import Bracket from '../components/Bracket.vue'
import { t, dEvt, dVenue } from '../utils/i18n'
import { fmtShort } from '../utils/format'

const route = useRoute()
const event = ref(null)
const editions = ref([])
const champions = ref([])
const selEdition = ref(null)
const bracket = ref(null)
const nameMap = ref({})
const kw = ref('')
const page = ref(1)
const pageSize = ref(20)

const editionsDesc = computed(() =>
  [...editions.value].sort((a, b) => (b.year || 0) - (a.year || 0)))

const championRows = computed(() =>
  champions.value.filter((c) => c.championId)
    .sort((a, b) => (b.year || 0) - (a.year || 0)))

const yearRange = computed(() => {
  const ys = championRows.value.map((c) => c.year).filter(Boolean)
  if (!ys.length) return ''
  return `${Math.min(...ys)}–${Math.max(...ys)}`
})

const filtered = computed(() => {
  const k = kw.value.trim().toLowerCase()
  if (!k) return championRows.value
  return championRows.value.filter((c) =>
    String(c.year || '').includes(k) ||
    (c.champion || '').toLowerCase().includes(k) ||
    (c.runnerUp || '').toLowerCase().includes(k))
})

const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize.value)))
const pagedRows = computed(() => {
  const s = (page.value - 1) * pageSize.value
  return filtered.value.slice(s, s + pageSize.value)
})

const multiWinners = computed(() => {
  const m = new Map()
  for (const c of championRows.value) {
    if (!c.championId) continue
    const cur = m.get(c.champion) || { name: c.champion, id: c.championId, count: 0 }
    cur.count += 1
    m.set(c.champion, cur)
  }
  return [...m.values()].filter((w) => w.count > 1)
    .sort((a, b) => b.count - a.count).slice(0, 20)
})

watch([kw, pageSize], () => { page.value = 1 })

async function loadBracket() {
  if (!selEdition.value) return
  bracket.value = null
  try {
    const { data: r } = await api.bracket(selEdition.value)
    bracket.value = (r && r.code === 0) ? r.data : null
  } catch (e) { bracket.value = null }
}

onMounted(async () => {
  const id = route.params.id
  try {
    const ev = await api.listEvents()
    event.value = (ev.data.data || []).find(e => e.eventId == id) || null
    const { data: r1 } = await api.eventEditions(id); editions.value = r1.data || []
    const { data: r2 } = await api.eventChampions(id); champions.value = r2.data || []
    try {
      const { data: rp } = await api.listPlayers()
      const m = {}
      for (const p of rp.data || []) {
        if (p.nameEn) m[p.nameEn] = p.playerId
        if (p.nameCn) m[p.nameCn] = p.playerId
      }
      nameMap.value = m
    } catch (e) { /* 忽略 */ }
    if (editionsDesc.value.length) {
      selEdition.value = editionsDesc.value[0].editionId
      await loadBracket()
    }
  } catch (e) {}
})
</script>
