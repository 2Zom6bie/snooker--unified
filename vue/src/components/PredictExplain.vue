<template>
  <div class="pex">
    <!-- 依据说明（核心可解释性）：一句话结论 + 数据来源 -->
    <div class="card explain-hero">
      <div class="row" style="align-items:center; gap:10px; margin-bottom:8px">
        <span class="badge-gold">{{ t('predict.basis') }}</span>
        <span class="muted" style="font-size:12px">{{ t('predict.basisSub') }}</span>
      </div>
      <p class="narr">{{ narrative }}</p>
      <div v-if="llmComment" class="llm-comment">💡 {{ llmComment }}</div>
      <div class="basis-chips">
        <span v-for="b in basisChips" :key="b.k" class="chip">
          <b>{{ b.label }}</b><template v-if="b.v != null"> · {{ b.v }}</template>
        </span>
      </div>
      <div v-if="!eventMatched" class="event-note warn">
        ⚠️ {{ t('predict.eventNotMatched') }}
      </div>
      <div v-else class="event-note ok">
        🏆 {{ t('predict.eventUsed') }}：{{ event.name }}
      </div>
    </div>

    <!-- 六维加权拆解 -->
    <div class="card">
      <h3>{{ t('predict.dimensions') }}
        <span class="muted" style="font-weight:400; font-size:12px"> · {{ t('predict.weightNote') }}</span>
      </h3>
      <div v-for="d in dims" :key="d.key" class="dim" :class="{ top: d.rank === 1, extra: d.extra }">
        <div class="dim-head">
          <span class="dim-name">{{ dimLabel(d.key) }}</span>
          <span class="dim-w">权重 {{ pct(d.weight) }}</span>
          <span class="favor" :class="favorCls(d.favor)">{{ favorTxt(d.favor) }}</span>
          <span v-if="d.rank === 1" class="tag-top">{{ t('predict.topDriver') }}</span>
          <span v-if="d.extra" class="muted" style="font-size:11px">· {{ t('predict.longOnly') }}</span>
        </div>
        <div class="metrics">
          <div v-for="m in d.metrics" :key="m.k" class="metric" v-show="hasVal(m)">
            <span class="m-k">{{ metricLabel(m.k) }}</span>
            <span class="m-a" :class="{ hi: isHigher(m) }">{{ fmtv(m.a) }}</span>
            <span class="m-vs">vs</span>
            <span class="m-b" :class="{ hi: isHigher(m, true) }">{{ fmtv(m.b) }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 赛事专项背景（真实校验） -->
    <div v-if="eventMatched" class="card">
      <h3>{{ t('predict.eventBg') }} · {{ event.name }}</h3>
      <div class="muted" style="font-size:12px; margin-bottom:10px">{{ eventTypeLevel }}</div>
      <div class="grid grid-2">
        <div class="kv">
          <div class="stat">{{ evRec('aRecord') }}</div>
          <div class="stat-label">{{ playerAName }} {{ t('predict.inEvent') }}</div>
        </div>
        <div class="kv">
          <div class="stat">{{ evRec('bRecord') }}</div>
          <div class="stat-label">{{ playerBName }} {{ t('predict.inEvent') }}</div>
        </div>
      </div>
      <div class="row wrap" style="gap:10px; margin-top:10px">
        <span class="chip">{{ t('predict.eventH2H') }} <b>{{ event.headToHead.winsA }}-{{ event.headToHead.winsB }}</b></span>
        <span class="chip">{{ playerAName }} {{ t('predict.eventTitles') }} <b>{{ event.aTitles }}</b></span>
        <span class="chip">{{ playerBName }} {{ t('predict.eventTitles') }} <b>{{ event.bTitles }}</b></span>
      </div>
    </div>

    <!-- 得分能力 -->
    <div v-if="scoring" class="card">
      <h3>{{ t('predict.scoring') }}</h3>
      <div class="cmp2">
        <div class="cmp-col gold"><b>{{ playerAName }}</b>
          <span>{{ t('predict.rate100') }} {{ f1(scoring.a.rate100) }}%</span>
          <span>{{ t('predict.rate50') }} {{ f1(scoring.a.rate50) }}%</span>
          <span>{{ t('predict.topBreak') }} {{ scoring.a.highestBreak }}</span>
          <span>{{ t('predict.avgPts') }} {{ f1(scoring.a.avgPoints) }}</span>
        </div>
        <div class="cmp-col teal"><b>{{ playerBName }}</b>
          <span>{{ t('predict.rate100') }} {{ f1(scoring.b.rate100) }}%</span>
          <span>{{ t('predict.rate50') }} {{ f1(scoring.b.rate50) }}%</span>
          <span>{{ t('predict.topBreak') }} {{ scoring.b.highestBreak }}</span>
          <span>{{ t('predict.avgPts') }} {{ f1(scoring.b.avgPoints) }}</span>
        </div>
      </div>
      <div class="muted" style="font-size:11px; margin-top:6px">
        {{ t('predict.frameSample') }}：A {{ scoring.a.sample || 0 }} / B {{ scoring.b.sample || 0 }}
      </div>
    </div>

    <!-- 压制对手能力 -->
    <div v-if="dominance" class="card">
      <h3>{{ t('predict.dominance') }}</h3>
      <div class="cmp2">
        <div class="cmp-col gold"><b>{{ playerAName }}</b>
          <span>{{ t('predict.avgMargin') }} {{ f1(dominance.a.avgMargin) }}</span>
          <span>{{ t('predict.sweepRate') }} {{ f1(dominance.a.sweepRate) }}%</span>
          <span>{{ t('predict.deciderRate') }} {{ dominance.a.deciderRate != null ? f1(dominance.a.deciderRate) + '%' : '—' }}</span>
        </div>
        <div class="cmp-col teal"><b>{{ playerBName }}</b>
          <span>{{ t('predict.avgMargin') }} {{ f1(dominance.b.avgMargin) }}</span>
          <span>{{ t('predict.sweepRate') }} {{ f1(dominance.b.sweepRate) }}%</span>
          <span>{{ t('predict.deciderRate') }} {{ dominance.b.deciderRate != null ? f1(dominance.b.deciderRate) + '%' : '—' }}</span>
        </div>
      </div>
    </div>

    <!-- 交手总览 -->
    <div v-if="h2h && h2h.total" class="card">
      <h3>{{ t('predict.h2hSummary') }}
        <span class="muted" style="font-weight:400"> · {{ h2h.total }} {{ t('preview.matches') }}</span>
      </h3>
      <div class="h2h-bar">
        <div class="h2h-a" :style="{ width: h2hRateA + '%' }"></div>
        <div class="h2h-b" :style="{ width: (100 - h2hRateA) + '%' }"></div>
      </div>
      <div class="muted" style="font-size:12px; margin-top:6px">
        {{ playerAName }} {{ h2h.winsA }} {{ t('center.win') }} · {{ playerBName }} {{ h2h.winsB }} {{ t('center.win') }}
      </div>
    </div>

    <!-- 近期比赛 -->
    <div v-if="recent && (recent.a.length || recent.b.length)" class="card">
      <h3>{{ t('predict.recent') }}</h3>
      <div class="grid grid-2">
        <div>
          <div class="muted" style="font-size:12px; margin-bottom:6px">{{ playerAName }}</div>
          <div v-for="(m, i) in recent.a" :key="'a' + i" class="rm" :class="m.win ? 'w' : 'l'">
            <span class="rm-wl">{{ m.win ? t('center.win') : t('center.lose') }}</span>
            <span class="rm-meta">{{ m.eventName }} · {{ m.date }}</span>
            <span class="rm-score">{{ m.score }}</span>
          </div>
          <div v-if="!recent.a.length" class="muted" style="font-size:12px">—</div>
        </div>
        <div>
          <div class="muted" style="font-size:12px; margin-bottom:6px">{{ playerBName }}</div>
          <div v-for="(m, i) in recent.b" :key="'b' + i" class="rm" :class="m.win ? 'w' : 'l'">
            <span class="rm-wl">{{ m.win ? t('center.win') : t('center.lose') }}</span>
            <span class="rm-meta">{{ m.eventName }} · {{ m.date }}</span>
            <span class="rm-score">{{ m.score }}</span>
          </div>
          <div v-if="!recent.b.length" class="muted" style="font-size:12px">—</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { t, locale } from '../utils/i18n'

// 维度 / 指标 / 数据来源 的中英文标签（随语言切换）
const DIM = {
  career: { zh: '生涯荣誉', en: 'Career honours' },
  season: { zh: '当赛季表现', en: 'Current-season form' },
  scoring: { zh: '得分能力', en: 'Scoring power' },
  dominance: { zh: '压制对手能力', en: 'Frame dominance' },
  h2h: { zh: '交手记录', en: 'Head-to-head' },
  form: { zh: '近期状态', en: 'Recent form' },
  longMatch: { zh: '长局制战绩', en: 'Long-format record' },
}
const MET = {
  tripleCrown: { zh: '三大赛冠军', en: 'Triple Crown' },
  rankingTitles: { zh: '排名赛冠军', en: 'Ranking titles' },
  totalTitles: { zh: '生涯总冠军', en: 'Total titles' },
  centuryBreaks: { zh: '生涯破百', en: 'Century breaks' },
  seasonWinRate: { zh: '当赛季胜率', en: 'Season win%' },
  seasonMatches: { zh: '当赛季场数', en: 'Season matches' },
  seasonTitles: { zh: '当赛季夺冠', en: 'Season titles' },
  rate100: { zh: '破百率', en: 'Century%' },
  rate50: { zh: '50+ 率', en: '50+%' },
  avgPoints: { zh: '单局均分', en: 'Avg pts' },
  highestBreak: { zh: '最高单杆', en: 'Top break' },
  frameSample: { zh: '样本局', en: 'Frames' },
  avgMargin: { zh: '场均净胜', en: 'Avg margin' },
  sweep: { zh: '零封次数', en: 'Shutouts' },
  sweepRate: { zh: '零封率', en: 'Shutout%' },
  deciderRate: { zh: '决胜局胜率', en: 'Decider%' },
  h2hWins: { zh: '交手胜', en: 'H2H W' },
  h2hRate: { zh: '交手胜率', en: 'H2H%' },
  h2hTotal: { zh: '交手总场', en: 'H2H total' },
  formWin: { zh: '近况胜', en: 'Rec W' },
  formLoss: { zh: '近况负', en: 'Rec L' },
  formRate: { zh: '近况胜率', en: 'Rec%' },
  longMatches: { zh: '长局场', en: 'Long matches' },
  longWinRate: { zh: '长局胜率', en: 'Long%' },
}
const BASIS = {
  srcMatches: { zh: '对阵库', en: 'Match DB' },
  srcPlayer: { zh: '球员档案', en: 'Player profiles' },
  srcCareer: { zh: '生涯荣誉库', en: 'Career honours' },
  srcEvent: { zh: '赛事库', en: 'Event DB' },
  srcH2h: { zh: '交手记录', en: 'H2H' },
  srcFrames: { zh: '逐局数据', en: 'Frame data' },
}

const props = defineProps({ result: { type: Object, required: true } })

const L = (o) => (o && o[locale.value]) || (o && o.zh) || ''
const dimLabel = (k) => L(DIM[k]) || k
const metricLabel = (k) => L(MET[k]) || k

const r = computed(() => props.result || {})
const dims = computed(() => r.value.dimensions || [])
const event = computed(() => r.value.event || {})
const eventMatched = computed(() => !!event.value.matched)
const scoring = computed(() => r.value.scoring)
const dominance = computed(() => r.value.dominance)
const h2h = computed(() => r.value.h2h)
const recent = computed(() => r.value.recent)

function nameOf(p) {
  if (!p) return 'B'
  if (locale.value === 'zh' && p.nameCn) return p.nameCn
  return p.nameEn || String(p.playerId || '')
}
const playerAName = computed(() => nameOf(r.value.player_a))
const playerBName = computed(() => nameOf(r.value.player_b))

const narrative = computed(() => {
  const n = r.value.narrative
  if (!n) return ''
  return locale.value === 'zh' ? (n.zh || n.en || '') : (n.en || n.zh || '')
})
const llmComment = computed(() => (r.value.narrative && r.value.narrative.llm) || '')
const basisChips = computed(() =>
  (r.value.basis || []).map((b) => ({ k: b.k, label: L(BASIS[b.k]) || b.k, v: b.v })))
const eventTypeLevel = computed(() =>
  [event.value.type, event.value.level].filter(Boolean).join(' · '))

function evRec(side) {
  const e = event.value[side] || {}
  return `${e.win || 0}-${e.loss || 0} (${e.rate != null ? e.rate + '%' : '—'})`
}
const h2hRateA = computed(() => {
  const h = h2h.value
  if (!h || !h.total) return 50
  return Math.round((h.winsA / h.total) * 100)
})

function pct(w) { return w != null ? Math.round(w * 100) + '%' : '—' }
function favorCls(f) { return f === 'A' ? 'a' : f === 'B' ? 'b' : 'even' }
function favorTxt(f) {
  return f === 'A' ? t('predict.favorA') : f === 'B' ? t('predict.favorB') : t('predict.even')
}
function hasVal(m) { return (m.a != null && m.a !== '') || (m.b != null && m.b !== '') }
function isHigher(m, b) {
  const a = m.a, bv = m.b
  if (typeof a !== 'number' || typeof bv !== 'number') return false
  return b ? bv > a : a > bv
}
function fmtv(v) {
  if (v == null || v === '') return '—'
  if (typeof v === 'number') return Number.isInteger(v) ? String(v) : v.toFixed(1)
  return String(v)
}
function f1(v) { return v == null ? '—' : Number(v).toFixed(1) }
</script>

<style scoped>
.badge-gold {
  background: var(--gold); color: #1a1a1a; border-radius: 20px;
  padding: 3px 12px; font-size: 12px; font-weight: 700;
}
.explain-hero { background: var(--panel-2); }
.narr { line-height: 1.8; font-size: 14px; margin: 0 0 10px; }
.llm-comment {
  background: #fff8e6; border-left: 3px solid var(--gold); padding: 8px 12px;
  border-radius: 0 8px 8px 0; font-size: 13px; margin-bottom: 10px; color: #5a4a16;
}
.basis-chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip {
  background: var(--panel); border: 1px solid var(--border); border-radius: 8px;
  padding: 5px 10px; font-size: 12px; color: var(--text);
}
.chip b { color: var(--gold); }
.event-note { margin-top: 10px; font-size: 12px; padding: 6px 10px; border-radius: 8px; }
.event-note.warn { background: #fff3e0; color: #8a5a00; border: 1px solid #ffd699; }
.event-note.ok { background: #e8f5e9; color: #1b6b2f; border: 1px solid #b2e3bb; }

.dim { border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; margin-bottom: 10px; }
.dim.top { border-color: var(--gold); background: var(--panel-2); }
.dim.extra { opacity: .85; }
.dim-head { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; flex-wrap: wrap; }
.dim-name { font-weight: 700; font-size: 14px; }
.dim-w { font-size: 12px; color: var(--muted); }
.favor { font-size: 11px; padding: 2px 8px; border-radius: 10px; font-weight: 600; }
.favor.a { background: rgba(212,175,55,.15); color: var(--gold); }
.favor.b { background: rgba(47,164,164,.15); color: var(--teal); }
.favor.even { background: var(--panel); color: var(--muted); }
.tag-top { font-size: 11px; color: var(--gold); border: 1px solid var(--gold); border-radius: 10px; padding: 1px 8px; }
.metrics { display: flex; flex-wrap: wrap; gap: 6px 14px; }
.metric { display: flex; align-items: center; gap: 6px; font-size: 12px; }
.m-k { color: var(--muted); }
.m-a { color: var(--gold); font-weight: 600; }
.m-b { color: var(--teal); font-weight: 600; }
.m-a.hi, .m-b.hi { text-decoration: underline; }
.m-vs { color: var(--muted); font-size: 10px; }

.grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.kv { background: var(--panel-2); border: 1px solid var(--border); border-radius: 12px; padding: 12px; text-align: center; }
.stat { font-size: 20px; font-weight: 800; color: var(--gold); }
.stat-label { margin-top: 4px; font-size: 12px; color: var(--muted); }

.cmp2 { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.cmp-col { border-radius: 10px; padding: 10px 12px; display: flex; flex-direction: column; gap: 3px; font-size: 12px; }
.cmp-col.gold { background: rgba(212,175,55,.08); border: 1px solid rgba(212,175,55,.4); }
.cmp-col.teal { background: rgba(47,164,164,.08); border: 1px solid rgba(47,164,164,.4); }
.cmp-col b { font-size: 13px; margin-bottom: 2px; }
.cmp-col.gold b { color: var(--gold); }
.cmp-col.teal b { color: var(--teal); }

.h2h-bar { display: flex; height: 10px; border-radius: 6px; overflow: hidden; background: #223; }
.h2h-a { background: #d4af37; }
.h2h-b { background: #2fa4a4; }

.rm { display: flex; align-items: center; gap: 8px; font-size: 12px; padding: 4px 0; border-bottom: 1px solid var(--border); }
.rm-wl { font-weight: 700; width: 18px; }
.rm.w .rm-wl { color: var(--gold); }
.rm.l .rm-wl { color: var(--teal); }
.rm-meta { color: var(--muted); flex: 1; }
.rm-score { font-weight: 600; }
</style>
