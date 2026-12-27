<template>
  <div>
    <h2>{{ t('preview.title') }}</h2>
    <p class="muted" style="margin:-6px 0 16px">{{ t('preview.subtitle') }}</p>

    <div class="grid grid-2">
      <!-- 左：整赛季赛程（还没打完的） -->
      <div>
        <h3>
          {{ t('preview.season') }}
          <span class="muted" style="font-size:13px; font-weight:400">· {{ events.length }}</span>
        </h3>
        <div v-if="loadingEvents" class="muted" style="padding:12px">{{ t('common.loading') }}</div>
        <div v-else-if="!events.length" class="muted" style="padding:12px">{{ t('preview.empty') }}</div>
        <div v-for="ev in events" :key="ev.id" class="card ev"
             :class="{ active: sel && sel.id === ev.id }" @click="selectEvent(ev)">
          <div class="ev-name">{{ dEvt(ev.name) }}</div>
          <div class="muted" style="font-size:13px; margin-top:4px">
            📅 {{ ev.startDate }}<template v-if="ev.endDate && ev.endDate !== ev.startDate"> – {{ ev.endDate }}</template>
          </div>
          <div class="muted" style="font-size:13px">
            📍 {{ dNat(ev.city) || '—' }}<template v-if="ev.country"> · {{ dNat(ev.country) }}</template>
            <template v-if="ev.venue"> · {{ ev.venue }}</template>
          </div>
          <div class="row wrap" style="gap:8px; margin-top:8px; align-items:center">
            <span class="tag" :class="ev.hasDraw ? 'tag-on' : 'tag-off'">
              {{ ev.hasDraw ? t('preview.hasDraw') : t('preview.pendingDraw') }}
            </span>
            <span v-if="ev.matchCount" class="tag">{{ ev.matchCount }} {{ t('preview.matches') }}</span>
            <span v-if="ev.prizeFund" class="tag">{{ t('preview.prize') }}: {{ fmtShort(ev.prizeFund) }}</span>
            <a v-if="ev.ticketingLink" class="btn-ghost" :href="ev.ticketingLink" target="_blank" rel="noopener" @click.stop>{{ t('preview.tickets') }} ↗</a>
            <router-link v-if="ev.eventId" class="btn-ghost" :to="`/events/${ev.eventId}`" @click.stop>{{ t('preview.info') }}</router-link>
            <a v-else-if="ev.informationPage" class="btn-ghost" :href="ev.informationPage" target="_blank" rel="noopener" @click.stop>{{ t('preview.info') }} ↗</a>
          </div>
        </div>
      </div>

      <!-- 右：签表 + 一键预测 -->
      <div>
        <h3>
          {{ t('preview.drawTitle') }}
          <span v-if="sel" class="muted" style="font-size:13px; font-weight:400">· {{ dEvt(sel.name) }}</span>
        </h3>

        <div v-if="!sel" class="card muted">{{ t('preview.selectEvent') }}</div>
        <div v-else-if="loadingDraw" class="card muted">{{ t('common.loading') }}</div>

        <template v-else-if="matches.length">
          <div class="row" style="justify-content:space-between; align-items:center; margin-bottom:8px">
            <span class="muted" style="font-size:13px">{{ matches.length }} {{ t('preview.matches') }}</span>
            <div class="row" style="gap:8px">
              <button class="btn-ghost" @click="predictAll" :disabled="busy">
                {{ busy ? t('preview.predicting') : t('preview.predictAll') }}
              </button>
            </div>
          </div>

          <div v-for="grp in grouped" :key="grp.round" class="round-block">
            <h4 class="round-h">{{ dRound(grp.round) }}<span class="muted" style="font-weight:400"> · {{ grp.items.length }}</span></h4>
            <div v-for="m in grp.items" :key="m.matchId" class="card m-row">
              <div class="m-main">
                <div class="m-teams">
                  <router-link v-if="m.home.playerId" class="p link" :to="`/players/${m.home.playerId}`">{{ pname(m.home) }}</router-link>
                  <span v-else class="p">{{ pname(m.home) }}</span>
                  <span class="vs">{{ t('preview.vs') }}</span>
                  <router-link v-if="m.away.playerId" class="p link" :to="`/players/${m.away.playerId}`">{{ pname(m.away) }}</router-link>
                  <span v-else class="p">{{ pname(m.away) }}</span>
                </div>
                <div class="muted m-meta">
                  <template v-if="m.allocated">
                    <span v-if="m.startDateTime">🕐 {{ fmtDT(m.startDateTime) }}</span>
                    <span v-if="m.frames"> · {{ m.frames }} 局</span>
                    <span v-if="m.status"> · {{ m.status }}</span>
                  </template>
                  <span v-else>{{ t('preview.noMatch') }}</span>
                </div>
              </div>

              <div class="m-actions">
                <button v-if="m.allocated" class="btn-sm" :disabled="m.loading" @click="predict(m)">
                  {{ m.loading ? t('preview.predicting') : t('preview.predictMatch') }}
                </button>
                <button v-if="m.result" class="btn-ghost" @click="m.expanded = !m.expanded">
                  {{ m.expanded ? t('preview.collapse') : t('preview.explain') }}
                </button>
                <router-link v-if="m.home.playerId && m.away.playerId"
                             class="muted m-h2h"
                             :to="`/h2h?a=${m.home.playerId}&b=${m.away.playerId}`">{{ t('preview.history') }} →</router-link>
              </div>

              <div v-if="m.result" class="m-result">
                <div class="wr-bar">
                  <div class="wr-a" :style="{ width: m.result.win_rate_a + '%' }"></div>
                  <div class="wr-b" :style="{ width: m.result.win_rate_b + '%' }"></div>
                </div>
                <div class="wr-legend">
                  <span><b class="gold">{{ m.result.win_rate_a }}%</b> {{ pname(m.home) }}</span>
                  <span><b class="teal">{{ m.result.win_rate_b }}%</b> {{ pname(m.away) }}</span>
                  <span class="muted" style="font-size:11px">{{ t('predict.model') }}: {{ m.result.model }}</span>
                </div>
              </div>
              <PredictExplain v-if="m.expanded && m.result" :result="m.result" />
              <div v-if="m.err" class="m-err"><span class="pill pill-red">{{ m.err }}</span></div>
            </div>
          </div>
        </template>

        <div v-else class="card muted">{{ t('preview.noDraw') }}</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ai } from '../api'
import { t, locale, dn, dNat, dEvt, dRound } from '../utils/i18n'
import { fmtShort } from '../utils/format'
import PredictExplain from '../components/PredictExplain.vue'

const events = ref([])
const loadingEvents = ref(true)
const sel = ref(null)
const draw = ref(null)
const loadingDraw = ref(false)
const busy = ref(false)

/** 签表对阵：过滤掉已完结（Completed）的场次，只保留未打 / 正在打的，供预测 */
const matches = computed(() => {
  const all = (draw.value && draw.value.matches) || []
  return all.filter((m) => !m.status || String(m.status).toLowerCase() !== 'completed')
})

/** 按轮次分组（后端已按轮次先后排序） */
const grouped = computed(() => {
  const out = []
  let cur = null
  for (const m of matches.value) {
    const r = m.round || ''
    if (!cur || cur.round !== r) { cur = { round: r, items: [] }; out.push(cur) }
    cur.items.push(m)
  }
  return out
})

/** 中文模式优先用库里中文名，其次走全局汉化映射 */
function pname(p) {
  if (!p) return '—'
  return locale.value === 'zh' ? (p.nameCn || dn(p.name)) : p.name
}

function fmtDT(s) {
  if (!s) return ''
  const x = String(s)
  const m = x.match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/)
  return m ? `${m[2]}-${m[3]} ${m[4]}:${m[5]}` : x
}

async function selectEvent(ev) {
  if (sel.value && sel.value.id === ev.id) return
  sel.value = ev
  draw.value = null
  loadingDraw.value = true
  try {
    const r = await ai.eventDraw(ev.id)
    // 给每场对阵补上可写的响应式字段
      draw.value = {
        ...r,
        matches: (r.matches || []).map((m) => ({ ...m, result: null, loading: false, err: '', expanded: false })),
      }
  } catch (e) {
    draw.value = { matches: [], error: String(e.message || e) }
  } finally {
    loadingDraw.value = false
  }
}

async function predict(m) {
  if (!m.allocated) return
  m.loading = true; m.err = ''; m.result = null
  try {
    const r = await ai.predict({
      player_a: m.home.name,
      player_b: m.away.name,
      event_context: sel.value ? sel.value.name : '',
    })
    if (r && r.win_rate_a != null) m.result = r
    else m.err = t('predict.fail')
  } catch (e) {
    m.err = t('predict.connErr')
  } finally {
    m.loading = false
  }
}

async function predictAll() {
  busy.value = true
  try {
    for (const m of matches.value) {
      if (m.allocated && !m.result) await predict(m)
    }
  } finally { busy.value = false }
}

async function loadEvents() {
  try {
    const r = await ai.upcomingEvents()
    events.value = (r && r.events) || []
    if (events.value.length) selectEvent(events.value[0])
  } catch (e) {
    events.value = []
  } finally { loadingEvents.value = false }
}

loadEvents()
</script>

<style scoped>
.ev { cursor: pointer; transition: border-color .15s; }
.ev.active { border-color: var(--gold); }
.ev-name { font-weight: 700; font-size: 15px; }
.tag-on { border-color: var(--teal); color: var(--teal); }
.tag-off { opacity: .6; }
.round-block { margin-bottom: 14px; }
.round-h { margin: 14px 0 8px; font-size: 14px; color: var(--gold); }
.m-row { padding: 10px 12px; }
.m-main { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; flex-wrap: wrap; }
.m-teams { font-weight: 600; font-size: 14px; }
.m-teams .vs { color: var(--muted, #8aa0b3); font-size: 12px; margin: 0 8px; font-weight: 400; }
.m-teams .link { color: inherit; text-decoration: none; border-bottom: 1px dashed rgba(212,175,55,.5); }
.m-teams .link:hover { color: var(--gold); }
.m-meta { font-size: 12px; margin-top: 2px; }
.m-actions { display: flex; align-items: center; gap: 12px; margin-top: 8px; }
.m-h2h { font-size: 12px; }
.btn-sm {
  padding: 4px 12px; font-size: 12px; border-radius: 6px; cursor: pointer;
  background: var(--gold); color: #1a1a1a; border: none; font-weight: 600;
}
.btn-sm:disabled { opacity: .5; cursor: default; }
.m-result { margin-top: 10px; }
.wr-bar { display: flex; height: 10px; border-radius: 6px; overflow: hidden; background: #223; }
.wr-a { background: #d4af37; }
.wr-b { background: #2fa4a4; }
.wr-legend { display: flex; justify-content: space-between; gap: 10px; font-size: 12px; margin-top: 6px; flex-wrap: wrap; }
.gold { color: #d4af37; }
.teal { color: #2fa4a4; }
.m-err { margin-top: 8px; }
</style>
