<template>
  <div v-if="ready">
    <div class="row wrap" style="align-items:center; gap:10px; margin-bottom:14px">
      <router-link class="btn-ghost" to="/seasons">{{ t('edition.back') }}</router-link>
      <div v-if="editionName" class="muted">
        <router-link :to="`/events/${edition.eventId}`">{{ t('edition.overview') }}</router-link>
      </div>
    </div>

    <h2>
      {{ eventNameCn }}
      <span class="muted" v-if="eventNameCn !== editionName">{{ editionName }}</span>
      <span class="pill pill-gold" style="margin-left:8px">{{ edition.year }}{{ t('edition.season') }}</span>
    </h2>
    <p class="muted" style="margin:-6px 0 16px">
      {{ dVenue(edition.venue) || t('edition.venueUnknown') }}
      <span v-if="edition.prizeFundGbp"> · {{ t('event.prize') }} {{ fmtShort(edition.prizeFundGbp) }}</span>
      <span v-if="bracket && bracket.champion"> · {{ t('player.champion') }} <b>{{ bracket.champion }}</b></span>
    </p>

    <div v-if="bracket && bracket.champion" class="card champion-banner">
      <div class="row wrap" style="align-items:center; gap:14px">
        <span class="tag gold">{{ t('edition.champion') }}</span>
        <router-link v-if="bracket.championId" :to="`/players/${bracket.championId}`" class="big">{{ bracket.champion }}</router-link>
        <span v-else class="big">{{ bracket.champion }}</span>
        <template v-if="runnerUp">
          <span class="muted">{{ t('edition.finalScore') }}</span>
          <b class="score">{{ finalScore }}</b>
          <span class="muted">{{ t('edition.runnerUp') }}</span>
          <router-link v-if="runnerUpId" :to="`/players/${runnerUpId}`">{{ runnerUp }}</router-link>
          <span v-else>{{ runnerUp }}</span>
        </template>
      </div>
    </div>

    <div class="card">
      <div class="row wrap" style="align-items:center; gap:10px; margin-bottom:12px">
        <h3 style="margin:0">{{ t('edition.fullBracket') }}</h3>
        <span class="muted" style="font-size:13px">{{ t('edition.bracketHint2') }}</span>
      </div>
      <Bracket :rounds="rounds" />
    </div>
  </div>
  <div v-else class="muted" style="padding:24px">{{ t('common.loading') }}</div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import Bracket from '../components/Bracket.vue'
import { t, dEvt, dVenue } from '../utils/i18n'
import { fmtShort } from '../utils/format'

const route = useRoute()
const ready = ref(false)
const edition = ref({})
const eventNameCn = ref('')
const editionName = ref('')
const bracket = ref(null)
const runnerUp = ref('')
const runnerUpId = ref(null)
const finalScore = ref('')

const rounds = computed(() => (bracket.value && bracket.value.rounds) || [])

onMounted(async () => {
  const id = route.params.editionId
  try {
    const { data: ev } = await api.edition(id)
    edition.value = ev.data || {}
  } catch (e) {}
  try {
    const { data: r } = await api.listEvents()
    const map = {}
    for (const e of (r.data.data || [])) map[e.eventId] = e.name
    const nm = map[edition.value.eventId]
    if (nm) {
      editionName.value = nm
      eventNameCn.value = dEvt(nm)
    }
  } catch (e) {}
  try {
    const { data: rb } = await api.bracket(id)
    const d = (rb && rb.code === 0) ? rb.data : null
    if (d) {
      bracket.value = d
      const finalRound = (d.rounds || []).find(r => r.name === 'Final')
      const fm = finalRound?.matches?.[0]
      if (fm) {
        const winnerIsP1 = fm.winnerId === fm.player1Id
        runnerUp.value = winnerIsP1 ? fm.player2 : fm.player1
        runnerUpId.value = winnerIsP1 ? fm.player2Id : fm.player1Id
        // score 存 player1-player2；winner=p2 时交换成冠军在前展示
        const sp = String(fm.score || '').split('-')
        finalScore.value = fm.score && sp.length === 2 && !winnerIsP1
          ? `${sp[1]}-${sp[0]}` : (fm.score || '')
      }
    }
  } catch (e) {}
  ready.value = true
})
</script>

<style scoped>
.champion-banner { background: linear-gradient(135deg, #103b28 0%, #1a5a40 100%); color: #fff; }
.champion-banner .tag.gold { background: #c8a951; color: #103b28; font-weight: 700; }
.champion-banner .big { color: #fff; font-size: 20px; font-weight: 700; text-decoration: none; }
.champion-banner .muted { color: rgba(255,255,255,.8); }
.champion-banner .score { color: #c8a951; font-size: 18px; font-weight: 700; }
.champion-banner a { color: #fff; text-decoration: none; }
.champion-banner a:hover { color: #c8a951; }
</style>
