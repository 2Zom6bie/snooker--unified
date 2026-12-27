<template>
  <div v-if="detail">
    <!-- 头部：官方头像 + 基本信息 + 当前排名 + 外链 -->
    <div class="card hero">
      <img v-if="player.photo" class="hero-ava" :src="photoUrl(player.photo)" :alt="player.nameEn" />
      <div v-else class="hero-ava hero-ph">{{ (dn(player.nameEn) || '?').slice(0, 1) }}</div>
      <div style="flex:1; min-width:0">
        <h2 style="margin:0 0 4px">
          {{ dn(player.nameEn) }}
          <span v-if="locale === 'zh' && player.nameCn" class="muted" style="font-size:15px; font-weight:400">{{ player.nameEn }}</span>
        </h2>
        <div v-if="player.nickname" class="nick">“{{ player.nickname }}”</div>
        <div class="muted" style="font-size:13px; margin-top:6px">
          {{ dNat(player.nationality) }}
          <span v-if="player.dob"> · {{ player.dob }}</span>
          <span v-else-if="player.bornYear"> · {{ player.bornYear }} {{ t('player.born') }}</span>
          <span v-if="player.turnedPro"> · {{ player.turnedPro }} {{ t('player.turnedPro') }}</span>
          <span v-if="firstYear"> · {{ firstYear }}–{{ lastYear }} {{ t('player.titles') }}</span>
        </div>
        <div class="row wrap" style="gap:8px; margin-top:12px; align-items:center">
          <span v-if="rank" class="rank-badge">
            {{ t('player.wr') }} {{ rank.position }}
            <span style="font-weight:400; opacity:.75">· {{ fmtMoney(rank.prizeMoney) }}</span>
          </span>
          <a v-if="player.wstUuid" class="btn-ghost"
             :href="`https://www.wst.tv/players/${player.wstUuid}`" target="_blank" rel="noopener">
            {{ t('player.wstProfile') }}
          </a>
          <router-link class="btn-ghost" :to="`/h2h?a=${player.playerId}`">{{ t('player.h2h') }}</router-link>
          <button class="btn-ghost follow-btn" :class="{ following: followed }" :disabled="followLoading" @click="toggleFollow">
            {{ followed ? t('player.following') : t('player.follow') }}
          </button>
          <router-link class="btn-ghost" to="/rankings">{{ t('player.toRankings') }}</router-link>
        </div>
      </div>
    </div>

    <div class="grid grid-4">
      <div class="card">
        <div class="stat" style="color:#d4af37">{{ player.totalTitles || titleCount }}</div>
        <div class="stat-label">{{ t('player.titles') }}</div>
      </div>
      <div class="card"><div class="stat">{{ player.rankingTitles || 0 }}</div><div class="stat-label">{{ t('player.rankingTitles') }}</div></div>
      <div class="card"><div class="stat">{{ player.tripleCrownTitles || 0 }}</div><div class="stat-label">{{ t('player.tripleCrown') }}</div></div>
      <div class="card"><div class="stat">{{ fmt(player.centuryBreaks) }}</div><div class="stat-label">{{ t('player.centuryBreaks') }}</div></div>
    </div>

    <!-- 单杆统计（50+ / 最高单杆 / 147 / 本赛季破百） -->
    <div class="card" v-if="hasBreakStats" style="margin-top:14px">
      <h3>{{ t('player.breakStats') }}</h3>
      <div class="grid grid-4">
        <div class="card">
          <div class="stat" style="color:#2fa4a4">{{ fmt(player.career50Plus) }}</div>
          <div class="stat-label">{{ t('player.career50Plus') }}</div>
        </div>
        <div class="card">
          <div class="stat" :style="player.careerHighBreak >= 147 ? 'color:#d4af37' : ''">{{ player.careerHighBreak || '—' }}</div>
          <div class="stat-label">{{ t('player.careerHighBreak') }}</div>
        </div>
        <div class="card">
          <div class="stat" style="color:#d4af37">{{ player.career147 || 0 }}</div>
          <div class="stat-label">{{ t('player.career147') }}</div>
        </div>
        <div class="card">
          <div class="stat">{{ player.seasonCenturies || 0 }}</div>
          <div class="stat-label">{{ t('player.seasonCenturies') }}</div>
        </div>
      </div>
      <p class="muted" style="font-size:12px; margin-top:8px">{{ t('player.breakStatsHint') }}</p>
    </div>

    <!-- 生涯简介（由多源数据综合生成，随语言切换；不再照抄单一数据源的自由文本） -->
    <div class="card" v-if="player.nameEn">
      <h3>{{ t('player.bio') }}</h3>
      <p class="bio">{{ bioText }}</p>
      <blockquote v-if="player.bioQuote" class="quote">
        “{{ player.bioQuote }}”
        <span class="muted" v-if="player.bioQuoteSource">— {{ player.bioQuoteSource }}</span>
      </blockquote>
    </div>

    <!-- 生涯大事记（官方 Career History） -->
    <div class="card" v-if="highlights.length">
      <h3>{{ t('player.highlights') }} <span class="muted" style="font-size:13px; font-weight:400">{{ t('common.all') }} {{ highlights.length }}</span></h3>
      <div class="timeline">
        <div v-for="(h, i) in highlights" :key="i" class="tl-item">
          <div class="tl-year">{{ h.year || '—' }}</div>
          <div class="tl-line"><span class="tl-dot"></span></div>
          <div class="tl-desc">{{ hlDesc(h) }}</div>
        </div>
      </div>
    </div>

    <div class="card" style="margin-bottom:20px">
      <div class="row wrap" style="align-items:center; gap:10px; margin-bottom:14px">
        <h3 style="margin:0">{{ t('player.trajectory') }}</h3>
        <span class="muted" style="font-size:13px">
          {{ t('player.trajectoryHint', { n: titleCount }) }}
        </span>
        <span style="flex:1"></span>
        <button class="btn-ghost" :class="{ active: filter === 'all' }" @click="filter = 'all'">
          {{ t('common.all') }} ({{ titleCount }})
        </button>
        <button v-for="t in types" :key="t" class="btn-ghost" :class="{ active: filter === t }" @click="filter = t">
          {{ t }} ({{ countOf(t) }})
        </button>
      </div>

      <div v-if="shownTitles.length" class="scroll-box" style="max-height:460px">
        <div v-for="(c, i) in shownTitles" :key="c.careerId" class="row"
             style="margin-bottom:8px; align-items:center; gap:8px; padding:6px 0; border-bottom:1px solid var(--border)">
          <span class="tag" style="min-width:52px">{{ t('player.champion') }} {{ c.no }}</span>
          <span class="tag">{{ c.year || '—' }}</span>
          <span class="tag" :style="typeStyle(c.type)">{{ c.type }}</span>
          <b style="flex:1">{{ dEvt(c.title) }}
            <span v-if="locale === 'zh' && dEvt(c.title) !== c.title" class="muted" style="font-weight:400; font-size:12px">
              {{ c.title }}
            </span>
          </b>
          <span class="pill pill-red">{{ t('player.champion') }}</span>
        </div>
      </div>
      <div v-else class="muted">{{ t('player.noTitles') }}</div>
    </div>

    <div class="grid grid-2">
      <div class="card">
        <h3>{{ t('player.yearDist') }}</h3>
        <Chart v-if="titleYearOption" :option="titleYearOption" :height="260" />
        <div v-else class="muted">{{ t('player.noTitles') }}</div>
      </div>
      <div class="card">
        <h3>{{ t('player.rankTraj') }}</h3>
        <Chart v-if="rankOption" :option="rankOption" :height="260" />
        <div v-else class="muted">{{ t('player.noTitles') }}</div>
      </div>
    </div>

    <!-- 生涯数据（综合 WST 官方档案 + CueTracker 生涯统计 + 本站对阵库） -->
    <div class="card" v-if="hasCareerStats">
      <h3>{{ t('player.careerStats') }}</h3>
      <div class="stat-grid">
        <div class="kv" v-if="worldNo1.length">
          <div class="stat">{{ worldNo1.length }}</div>
          <div class="stat-label">{{ t('player.worldNo1Seasons') }}</div>
        </div>
        <div class="kv" v-if="rank">
          <div class="stat">{{ rank.position }}</div>
          <div class="stat-label">{{ t('player.wr') }}</div>
        </div>
        <div class="kv" v-if="careerRecord.win || careerRecord.loss">
          <div class="stat">{{ careerRecord.win }}<span class="dash">–</span>{{ careerRecord.loss }}</div>
          <div class="stat-label">{{ t('player.wl') }}</div>
        </div>
        <div class="kv" v-if="player.turnedPro">
          <div class="stat">{{ player.turnedPro }}</div>
          <div class="stat-label">{{ t('player.turnedPro') }}</div>
        </div>
      </div>
      <div class="muted src-note">{{ t('player.careerStatsSrc') }}</div>
    </div>
    <div class="muted" v-if="worldNo1.length" style="margin-top:8px">
      {{ t('player.worldNo1') }}（{{ worldNo1.length }}）：{{ worldNo1.join('、') }}
    </div>
  </div>
  <div v-else class="muted" style="padding:24px">{{ t('player.loading') }}</div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'
import { ensureToken } from '../api/http'
import Chart from '../components/Chart.vue'
import { t, dn, dNat, dEvt, locale } from '../utils/i18n'

const PHOTO = 'https://images.gc.wstservices.co.uk/600x600/'

const route = useRoute()
const detail = ref(null)
const player = ref({})
const career = ref([])
const worldNo1 = ref([])
const highlights = ref([])
const rank = ref(null)
const careerRecord = ref({ win: 0, loss: 0, total: 0 })
const filter = ref('all')

// 关注状态（个人中心）
const playerId = computed(() => Number(route.params.id))
const followed = ref(false)
const followLoading = ref(false)

async function loadFollowStatus() {
  try {
    await ensureToken()
    const { data } = await api.followStatus(playerId.value)
    followed.value = !!(data.data && data.data.following)
  } catch (e) { /* 未登录/无权限时静默 */ }
}
async function toggleFollow() {
  if (followLoading.value) return
  followLoading.value = true
  try {
    if (followed.value) {
      await api.unfollow(playerId.value)
      followed.value = false
    } else {
      await api.follow(playerId.value)
      followed.value = true
    }
  } catch (e) { /* 忽略 */ }
  finally { followLoading.value = false }
}

const photoUrl = (f) => PHOTO + f
const fmtMoney = (v) => (v == null ? '—' : '£' + Number(v).toLocaleString('en-US'))

/** 生涯大事记：中文模式优先用机翻中文，英文模式用官方原文 */
const hlDesc = (h) => (locale.value === 'zh' ? (h.descriptionCn || h.description || '') : (h.description || ''))

// 类型配色：三大赛金色、排名赛蓝、邀请赛青、其他灰
const TYPE_COLOR = {
  三大赛: '#d4af37',
  排名赛: '#4f9dea',
  邀请赛: '#2fa4a4',
  小型排名赛: '#7f8fa6',
  联赛: '#9b6bd6',
}
function typeStyle(t) {
  const c = TYPE_COLOR[t] || '#7f8fa6'
  return { color: c, borderColor: c }
}

// 生涯夺冠记录，按年份正序，并标注「第 N 冠」
const titles = computed(() =>
  career.value
    .filter((c) => c.description === '冠军')
    .sort((a, b) => (a.year || 0) - (b.year || 0))
    .map((c, i) => ({ ...c, no: i + 1 })))

const titleCount = computed(() => titles.value.length)
const firstYear = computed(() => titles.value[0]?.year || '')
const lastYear = computed(() => titles.value[titles.value.length - 1]?.year || '')

const types = computed(() => {
  const m = new Map()
  for (const c of titles.value) m.set(c.type, (m.get(c.type) || 0) + 1)
  return [...m.entries()].sort((a, b) => b[1] - a[1]).map((e) => e[0])
})
function countOf(t) {
  return titles.value.filter((c) => c.type === t).length
}

// 展示时最新在前
const shownTitles = computed(() => {
  const base = filter.value === 'all'
    ? titles.value
    : titles.value.filter((c) => c.type === filter.value)
  return [...base].reverse()
})

const titleYearOption = computed(() => {
  if (!titles.value.length) return null
  const byYear = new Map()
  for (const c of titles.value) {
    if (!c.year) continue
    byYear.set(c.year, (byYear.get(c.year) || 0) + 1)
  }
  const years = [...byYear.keys()].sort((a, b) => a - b)
  return {
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis' },
    grid: { left: 46, right: 20, top: 24, bottom: 46 },
    xAxis: {
      type: 'category', data: years,
      axisLabel: { color: '#5a6874', rotate: 45, fontSize: 10 },
    },
    yAxis: {
      type: 'value', name: t('player.titles'), minInterval: 1,
      nameTextStyle: { color: '#5a6874' },
      axisLabel: { color: '#5a6874' },
      splitLine: { lineStyle: { color: '#e2e8e4' } },
    },
    series: [{
      type: 'bar', barMaxWidth: 16, data: years.map((y) => byYear.get(y)),
      itemStyle: { color: '#d4af37', borderRadius: [4, 4, 0, 0] },
    }],
  }
})

const rankOption = computed(() => {
  const ranks = detail.value?.rankingRecords || []
  if (!ranks.length) return null
  return {
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis' },
    grid: { left: 46, right: 20, top: 24, bottom: 46 },
    xAxis: {
      type: 'category', data: ranks.map(r => r.season),
      axisLabel: { color: '#5a6874', rotate: 45, fontSize: 10 },
    },
    yAxis: {
      type: 'value', inverse: true, name: t('rankings.col.rank'),
      nameTextStyle: { color: '#5a6874' },
      axisLabel: { color: '#5a6874' },
      splitLine: { lineStyle: { color: '#e2e8e4' } },
    },
    series: [{
      type: 'line', smooth: true, data: ranks.map(r => r.rankPos),
      itemStyle: { color: '#d4af37' }, symbolSize: 6,
    }],
  }
})

function fmt(v) {
  return (v || 0).toLocaleString('en-US')
}

// 生涯简介：由结构化数据综合生成（多源：WST 字段 + CueTracker 统计 + 本站对阵库），随语言切换
const bioText = computed(() => {
  const p = player.value
  const nm = dn(p.nameEn)
  const nat = dNat(p.nationality)
  const tp = p.turnedPro
  const tt = p.totalTitles ?? titleCount.value
  const rt = p.rankingTitles ?? 0
  const tc = p.tripleCrownTitles ?? 0
  const cb = p.centuryBreaks ?? 0
  const w1 = worldNo1.value.length
  const wl = careerRecord.value
  if (locale.value === 'zh') {
    let s = `${nm}是${nat}职业斯诺克球员`
    if (tp) s += `，于 ${tp} 年转为职业球员`
    s += '。'
    const parts = []
    if (tt) parts.push(`职业生涯共夺得 ${tt} 个冠军`)
    if (rt) parts.push(`其中排名赛 ${rt} 个`)
    if (tc) parts.push(`三大赛 ${tc} 个`)
    if (parts.length) s += parts.join('、') + '；'
    if (cb) s += `累计打出 ${cb} 杆破百；`
    if (w1) s += `曾 ${w1} 个赛季位列世界第一；`
    if (wl && (wl.win || wl.loss)) s += `正式比赛生涯战绩 ${wl.win} 胜 ${wl.loss} 负；`
    return s.replace(/；$/, '。')
  }
  let s = `${nm} is a ${nat} professional snooker player`
  if (tp) s += ` who turned professional in ${tp}`
  s += '.'
  const parts = []
  if (tt) parts.push(`won ${tt} titles`)
  if (rt) parts.push(`${rt} ranking events`)
  if (tc) parts.push(`${tc} Triple Crown titles`)
  if (parts.length) s += ' He has ' + parts.join(', ') + '.'
  if (cb) s += ` He has compiled ${cb} competitive century breaks.`
  if (w1) s += ` He was world number one across ${w1} seasons.`
  if (wl && (wl.win || wl.loss)) s += ` His career record stands at ${wl.win} wins and ${wl.loss} losses.`
  return s
})

const hasCareerStats = computed(() =>
  worldNo1.value.length > 0 || !!rank.value ||
  careerRecord.value.win > 0 || careerRecord.value.loss > 0 || !!player.value.turnedPro)

/** 是否有单杆统计数据（任一字段 > 0 即显示） */
const hasBreakStats = computed(() => {
  const p = player.value
  return (p.career50Plus || 0) > 0 || (p.careerHighBreak || 0) > 0 ||
         (p.career147 || 0) > 0 || (p.seasonCenturies || 0) > 0
})

onMounted(async () => {
  try {
    const { data: r } = await api.playerDetail(route.params.id)
    detail.value = r.data
    player.value = r.data.player
    career.value = r.data.careerEvents || []
    worldNo1.value = r.data.worldNo1Seasons || []
    highlights.value = r.data.careerHighlights || []
    rank.value = r.data.currentRank || null
    careerRecord.value = r.data.careerRecord || { win: 0, loss: 0, total: 0 }
    loadFollowStatus()
  } catch (e) {}
})
</script>

<style scoped>
.hero { display: flex; gap: 20px; align-items: center; }
.hero-ava {
  width: 108px; height: 108px; border-radius: 16px; object-fit: cover;
  background: var(--panel-2); flex: 0 0 108px; border: 2px solid var(--gold);
}
.hero-ph {
  display: flex; align-items: center; justify-content: center;
  font-size: 40px; font-weight: 700; color: var(--muted);
}
.nick { color: var(--gold); font-size: 14px; font-weight: 600; }
.follow-btn.following { border-color: var(--teal); color: var(--teal); }
.follow-btn:disabled { opacity: .55; cursor: default; }
.rank-badge {
  background: var(--wst); color: #fff; border-radius: 40px;
  padding: 7px 16px; font-weight: 700; font-size: 14px;
}
.bio { white-space: pre-line; line-height: 1.85; margin: 0; }
.quote {
  margin: 14px 0 0; padding: 10px 16px; border-left: 3px solid var(--gold);
  background: var(--panel-2); border-radius: 0 8px 8px 0; font-style: italic;
}

/* 生涯数据综合面板 */
.stat-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(130px, 1fr)); gap: 12px; }
.stat-grid .kv {
  background: var(--panel-2); border: 1px solid var(--border); border-radius: 12px;
  padding: 14px 12px; text-align: center;
}
.stat-grid .stat { font-size: 26px; font-weight: 800; color: var(--gold); line-height: 1.1; }
.stat-grid .stat .dash { color: var(--muted); margin: 0 4px; font-weight: 600; }
.stat-grid .stat-label { margin-top: 6px; font-size: 12px; color: var(--muted); }
.src-note { font-size: 12px; margin-top: 12px; }

/* 生涯大事记时间轴 */
.timeline { position: relative; }
.tl-item { display: flex; gap: 14px; align-items: stretch; }
.tl-year {
  flex: 0 0 62px; text-align: right; font-weight: 700; color: var(--gold);
  font-size: 14px; padding-top: 3px;
}
.tl-line { flex: 0 0 18px; position: relative; display: flex; justify-content: center; }
.tl-line::before {
  content: ''; position: absolute; top: 0; bottom: 0; width: 2px;
  background: var(--border);
}
.tl-item:first-child .tl-line::before { top: 10px; }
.tl-item:last-child .tl-line::before { bottom: calc(100% - 10px); }
.tl-dot {
  width: 10px; height: 10px; border-radius: 50%; background: var(--wst);
  border: 2px solid var(--gold); margin-top: 5px; z-index: 1;
}
.tl-desc {
  flex: 1; padding: 0 0 18px 0; line-height: 1.7; font-size: 14px;
}
</style>
