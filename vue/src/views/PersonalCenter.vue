<template>
  <div>
    <h2>{{ t('center.title') }}</h2>
    <p class="muted" style="margin:-6px 0 18px">{{ t('center.subtitle') }}</p>

    <!-- ============ 钻取：已选球员详情 ============ -->
    <div v-if="selected && selPlayer">
      <button class="back" @click="backToList">← {{ t('center.back') }}</button>

      <!-- 球员头部 -->
      <div class="card hero">
        <div v-if="detail?.player?.photo" class="hero-ava">
          <img :src="photoUrl(detail.player.photo)" :alt="dn(selPlayer.nameEn)" />
        </div>
        <div v-else class="hero-ava hero-ph">{{ (dn(selPlayer.nameEn) || '?').slice(0, 1) }}</div>
        <div style="flex:1; min-width:0">
          <h3 style="margin:0 0 4px">
            {{ dn(selPlayer.nameEn) }}
            <span v-if="locale === 'zh' && selPlayer.nameCn" class="muted" style="font-size:14px; font-weight:400">{{ selPlayer.nameEn }}</span>
          </h3>
          <div class="muted" style="font-size:13px">
            {{ dNat(selPlayer.nationality) }}
            <span v-if="detail?.player?.turnedPro"> · {{ detail.player.turnedPro }} {{ t('player.turnedPro') }}</span>
          </div>
          <div class="row wrap" style="gap:8px; margin-top:10px; align-items:center">
            <span v-if="detail?.currentRank" class="rank-badge">{{ t('center.seasonRank') }} {{ detail.currentRank.position }}</span>
            <a v-if="selPlayer.wstSlug" class="btn-ghost" :href="`https://www.wst.tv/players/${selPlayer.wstSlug}`" target="_blank" rel="noopener">{{ t('center.wst') }} ↗</a>
            <router-link class="btn-ghost" :to="`/players/${selPlayer.playerId}`">{{ t('player.following') }} · {{ t('player.h2h') }}</router-link>
          </div>
        </div>
      </div>

      <!-- Tab 导航 -->
      <div class="tabs">
        <button v-for="tb in tabs" :key="tb.key" class="tab" :class="{ active: tab === tb.key }" @click="tab = tb.key">
          {{ t(tb.label) }}
        </button>
      </div>

      <!-- Tab: 概览与数据 -->
      <div v-if="tab === 'overview'" class="card">
        <div class="grid grid-4">
          <div class="card stat-card"><div class="stat" style="color:#d4af37">{{ detail?.player?.totalTitles || 0 }}</div><div class="stat-label">{{ t('player.titles') }}</div></div>
          <div class="card stat-card"><div class="stat">{{ detail?.player?.rankingTitles || 0 }}</div><div class="stat-label">{{ t('player.rankingTitles') }}</div></div>
          <div class="card stat-card"><div class="stat">{{ detail?.player?.tripleCrownTitles || 0 }}</div><div class="stat-label">{{ t('player.tripleCrown') }}</div></div>
          <div class="card stat-card"><div class="stat">{{ fmt(detail?.player?.centuryBreaks) }}</div><div class="stat-label">{{ t('player.centuryBreaks') }}</div></div>
        </div>
        <div v-if="detail?.careerRecord" class="rec">
          {{ t('center.careerRecord') }}：{{ detail.careerRecord.win }} {{ t('center.win') }} / {{ detail.careerRecord.loss }} {{ t('center.lose') }}
          （{{ t('common.all') }} {{ detail.careerRecord.total }}）
        </div>
        <p v-if="bioText" class="bio">{{ bioText }}</p>
      </div>

      <!-- Tab: 职业生涯 -->
      <div v-else-if="tab === 'career'" class="card">
        <h3>{{ t('player.highlights') }} <span class="muted" style="font-size:13px; font-weight:400">{{ t('common.all') }} {{ (detail?.careerHighlights || []).length }}</span></h3>
        <div v-if="(detail?.careerHighlights || []).length" class="timeline">
          <div v-for="(h, i) in detail.careerHighlights" :key="i" class="tl-item">
            <div class="tl-year">{{ h.year || '—' }}</div>
            <div class="tl-line"><span class="tl-dot"></span></div>
            <div class="tl-desc">{{ locale === 'zh' && h.descriptionCn ? h.descriptionCn : h.description }}</div>
          </div>
        </div>
        <div v-else class="muted">{{ t('center.careerEmpty') }}</div>
      </div>

      <!-- Tab: 当赛季表现 -->
      <div v-else-if="tab === 'season'" class="card">
        <h3>{{ t('center.seasonTitle', { s: season?.season || '—' }) }}</h3>
        <div v-if="season" class="season-wrap">
          <div class="grid grid-4">
            <div class="card stat-card" v-if="season.rank"><div class="stat" style="color:#d4af37">#{{ season.rank.position }}</div><div class="stat-label">{{ t('center.seasonRank') }}</div></div>
            <div class="card stat-card"><div class="stat">{{ season.wins }}</div><div class="stat-label">{{ t('center.win') }}</div></div>
            <div class="card stat-card"><div class="stat">{{ season.losses }}</div><div class="stat-label">{{ t('center.lose') }}</div></div>
            <div class="card stat-card"><div class="stat">{{ season.seasonTitleCount }}</div><div class="stat-label">{{ t('center.seasonTitles') }}</div></div>
          </div>
          <div class="rec">{{ t('center.seasonRecord') }}：{{ season.wins }} {{ t('center.win') }} / {{ season.losses }} {{ t('center.lose') }} （{{ t('common.all') }} {{ season.played }}）</div>

          <h4 style="margin:16px 0 6px">{{ t('center.seasonTitles') }}</h4>
          <div v-if="season.seasonTitles && season.seasonTitles.length" class="scroll-box" style="max-height:200px">
            <div v-for="(c, i) in season.seasonTitles" :key="i" class="row" style="padding:6px 0; border-bottom:1px solid var(--border)">
              <span class="tag">{{ c.year }}</span><b style="flex:1">{{ dEvt(c.title) }}</b><span class="tag">{{ c.type }}</span>
            </div>
          </div>
          <div v-else class="muted">{{ t('center.seasonNoTitle') }}</div>

          <h4 style="margin:16px 0 6px">{{ t('center.seasonRecent') }}</h4>
          <div v-if="season.recent && season.recent.length" class="scroll-box" style="max-height:260px">
            <div v-for="(m, i) in season.recent" :key="i" class="f-row">
              <div class="f-date">{{ m.date }}</div>
              <div class="f-main">
                <div class="f-event muted">{{ dRound(m.round) }}</div>
                <div class="f-teams">
                  <span class="link">{{ dn(selPlayer.nameEn) }}</span>
                  <span class="vs">{{ t('center.vs') }}</span>
                  <router-link class="link" :to="`/players/${m.opponentId}`">{{ dn(m.opponentName) }}</router-link>
                  <span class="score">{{ m.score }}</span>
                  <span class="badge" :class="resClass(m.result)">{{ resText(m.result) }}</span>
                </div>
              </div>
            </div>
          </div>
          <div v-else class="muted">{{ t('center.seasonNoData') }}</div>
        </div>
        <div v-else class="muted">{{ t('common.loading') }}</div>
      </div>

      <!-- Tab: 近期比赛前瞻 -->
      <div v-else-if="tab === 'preview'" class="card">
        <h3>{{ t('center.previewTitle') }}</h3>
        <div v-if="loadingUpcoming" class="muted" style="padding:8px">{{ t('common.loading') }}</div>
        <div v-else-if="!upcoming.length" class="muted" style="padding:8px">{{ t('center.previewEmpty') }}</div>
        <div v-else class="scroll-box" style="max-height:420px">
          <div v-for="(m, i) in upcoming" :key="i" class="f-row">
            <div class="f-date">{{ m.date }}</div>
            <div class="f-main">
              <div class="f-event muted">{{ m.eventName }} · {{ dRound(m.round) }}</div>
              <div class="f-teams">
                <span class="link">{{ dn(selPlayer.nameEn) }}</span>
                <span class="vs">{{ t('center.vs') }}</span>
                <router-link class="link" :to="`/players/${m.opponentId}`">{{ dn(m.opponentName) }}</router-link>
                <span v-if="m.winRateA != null" class="badge ai">{{ t('center.previewWinRate') }} {{ m.winRateA }}%</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Tab: 抖音视频（集锦 / 复盘） -->
      <div v-else-if="tab === 'douyinH' || tab === 'douyinR'" class="card">
        <p class="muted" style="font-size:12px; margin:0 0 10px">{{ t('center.douyinHint') }}</p>
        <a class="btn-ghost douyin-search" :href="douyinSearch(selPlayer.nameEn, tab === 'douyinH' ? 'highlights' : 'review')" target="_blank" rel="noopener">
          {{ t(tab === 'douyinH' ? 'center.douyinSearchH' : 'center.douyinSearchR', { name: dn(selPlayer.nameEn) }) }}
        </a>

        <div v-if="loadingVideos" class="muted" style="padding:8px">{{ t('common.loading') }}</div>
        <div v-else-if="!videosOf(tab === 'douyinH' ? 'highlights' : 'review').length" class="muted" style="padding:8px">{{ t('center.douyinEmpty') }}</div>
        <div v-else class="v-grid">
          <a v-for="v in videosOf(tab === 'douyinH' ? 'highlights' : 'review')" :key="v.id" class="v-card" :href="v.url" target="_blank" rel="noopener">
            <div class="v-thumb">{{ tab === 'douyinH' ? '▶' : '⏯' }}</div>
            <div class="v-title">{{ v.title || v.url }}</div>
            <div class="v-open">{{ t('center.douyinOpen') }}</div>
          </a>
        </div>

        <!-- 添加视频链接 -->
        <div class="add-box">
          <button class="btn-ghost" @click="toggleAdd(tab)">{{ t('center.douyinAdd') }}</button>
          <div v-if="addOpen === tab" class="add-form">
            <input v-model="form.title" :placeholder="t('center.douyinTitle')" />
            <input v-model="form.url" :placeholder="t('center.douyinUrl')" />
            <button class="btn-sm" :disabled="!form.url" @click="submitVideo(tab === 'douyinH' ? 'highlights' : 'review')">{{ t('center.douyinSubmit') }}</button>
            <button class="btn-ghost" @click="addOpen = null">{{ t('center.douyinCancel') }}</button>
          </div>
        </div>
      </div>
    </div>

    <!-- ============ 默认：关注列表 + 近期比赛 ============ -->
    <div v-else>
      <div class="card">
        <h3>{{ t('center.followed') }}
          <span class="muted" style="font-size:13px; font-weight:400" v-if="players.length">· {{ t('center.followedCount', { n: players.length }) }}</span>
        </h3>
        <div v-if="loadingFollows" class="muted" style="padding:10px">{{ t('common.loading') }}</div>
        <div v-else-if="!players.length" class="empty">
          <p>{{ t('center.empty') }}</p>
          <router-link class="btn-ghost" to="/players">{{ t('center.goPlayers') }}</router-link>
        </div>
        <div v-else class="p-grid">
          <div v-for="p in players" :key="p.playerId" class="p-card" @click="selectPlayer(p.playerId)">
            <div class="p-head">
              <span class="p-name">{{ dn(p.nameEn) }}</span>
              <button class="btn-sm danger" :disabled="busyId === p.playerId" @click.stop="unfollow(p.playerId)">{{ t('player.following') }}</button>
            </div>
            <div class="muted" style="font-size:13px">{{ dNat(p.nationality) }}</div>
            <div class="row vlinks">
              <span class="btn-ghost">{{ t('center.video') }} ↗</span>
              <a v-if="p.wstSlug" class="btn-ghost" :href="`https://www.wst.tv/players/${p.wstSlug}`" target="_blank" rel="noopener" @click.stop>{{ t('center.wst') }} ↗</a>
            </div>
            <div class="tap">{{ t('center.tabOverview') }} ›</div>
          </div>
        </div>
      </div>

      <div class="card" style="margin-top:18px">
        <h3>{{ t('center.recent') }}</h3>
        <div v-if="loadingFeed" class="muted" style="padding:10px">{{ t('common.loading') }}</div>
        <div v-else-if="!feed.length" class="muted" style="padding:10px">{{ t('common.noData') }}</div>
        <div v-else class="feed">
          <div v-for="m in feed" :key="m.matchId" class="f-row">
            <div class="f-date">{{ m.date }}</div>
            <div class="f-main">
              <div class="f-event muted">{{ m.eventName }} · {{ dRound(m.round) }}</div>
              <div class="f-teams">
                <router-link class="p link" :to="`/players/${m.focus.playerId}`">{{ dn(m.focus.nameEn) }}</router-link>
                <span class="vs">{{ t('center.vs') }}</span>
                <router-link class="p link" :to="`/players/${m.opponent.playerId}`">{{ dn(m.opponent.nameEn) }}</router-link>
                <span class="score">{{ m.score }}</span>
                <span class="badge" :class="resClass(m.result)">{{ resText(m.result) }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { ensureToken } from '../api/http'
import { t, dn, dNat, dRound, dEvt, locale } from '../utils/i18n'

const players = ref([])
const feed = ref([])
const loadingFollows = ref(true)
const loadingFeed = ref(true)
const busyId = ref(null)

const selected = ref(null)
const selPlayer = ref(null)
const detail = ref(null)
const season = ref(null)
const upcoming = ref([])
const loadingUpcoming = ref(false)
const videos = ref([])
const loadingVideos = ref(false)
const tab = ref('overview')
const addOpen = ref(null)
const form = ref({ title: '', url: '' })

const tabs = [
  { key: 'overview', label: 'center.tabOverview' },
  { key: 'career', label: 'center.tabCareer' },
  { key: 'season', label: 'center.tabSeason' },
  { key: 'preview', label: 'center.tabPreview' },
  { key: 'douyinH', label: 'center.tabDouyinH' },
  { key: 'douyinR', label: 'center.tabDouyinR' },
]

function photoUrl(p) {
  if (!p) return ''
  if (p.startsWith('http')) return p
  return `https://images.gc.wstservices.co.uk/1200x675/${p}`
}
function fmt(v) { return v == null ? '—' : v }
function resClass(r) { return r === 'W' ? 'w' : r === 'L' ? 'l' : 'tbd' }
function resText(r) { return r === 'W' ? t('center.win') : r === 'L' ? t('center.lose') : t('center.noResult') }

/** 球员简介：中文模式用结构化数据生成中文简介，英文模式才显示官方英文原文 */
const bioText = computed(() => {
  const p = detail.value?.player
  if (!p) return ''
  if (locale.value !== 'zh') {
    return p.bio || ''
  }
  const nm = dn(p.nameEn)
  const nat = dNat(p.nationality)
  const tp = p.turnedPro
  const tt = p.totalTitles ?? 0
  const rt = p.rankingTitles ?? 0
  const tc = p.tripleCrownTitles ?? 0
  const cb = p.centuryBreaks ?? 0
  const rec = detail.value?.careerRecord
  let s = `${nm}是${nat}职业斯诺克球员`
  if (tp) s += `，于 ${tp} 年转为职业球员`
  s += '。'
  const parts = []
  if (tt) parts.push(`职业生涯共夺得 ${tt} 个冠军`)
  if (rt) parts.push(`其中排名赛 ${rt} 个`)
  if (tc) parts.push(`三大赛 ${tc} 个`)
  if (parts.length) s += parts.join('、') + '；'
  if (cb) s += `累计打出 ${cb} 杆破百；`
  if (rec && (rec.win || rec.loss)) s += `正式比赛生涯战绩 ${rec.win} 胜 ${rec.loss} 负；`
  return s.replace(/；$/, '。')
})

function videosOf(cat) { return videos.value.filter(v => v.category === cat) }

function yt(name) {
  return `https://www.youtube.com/results?search_query=${encodeURIComponent((name || '') + ' snooker')}`
}
function douyinSearch(name, kind) {
  const q = (name || '') + (kind === 'highlights' ? ' 斯诺克集锦' : ' 比赛复盘')
  return `https://www.douyin.com/search/${encodeURIComponent(q)}`
}

async function loadFollows() {
  loadingFollows.value = true
  try { await ensureToken(); const { data } = await api.follows(); players.value = (data.data) || [] }
  catch (e) { players.value = [] }
  finally { loadingFollows.value = false }
}
async function loadFeed() {
  loadingFeed.value = true
  try { await ensureToken(); const { data } = await api.feed(); feed.value = (data.data) || [] }
  catch (e) { feed.value = [] }
  finally { loadingFeed.value = false }
}
async function unfollow(id) {
  busyId.value = id
  try {
    await api.unfollow(id)
    players.value = players.value.filter(p => p.playerId !== id)
    if (selected.value === id) backToList()
    await loadFeed()
  } catch (e) { /* 忽略 */ }
  finally { busyId.value = null }
}

async function selectPlayer(id) {
  selected.value = id
  selPlayer.value = players.value.find(p => p.playerId === id) || null
  tab.value = 'overview'
  detail.value = null; season.value = null; upcoming.value = []; videos.value = []
  await ensureToken()
  try {
    const [d, s, u, v] = await Promise.allSettled([
      api.playerDetail(id),
      api.playerSeason(id),
      api.upcoming(id),
      api.playerVideos(id),
    ])
    if (d.status === 'fulfilled') detail.value = d.value.data.data || d.value.data
    if (s.status === 'fulfilled') season.value = s.value.data.data || s.value.data
    if (u.status === 'fulfilled') upcoming.value = (u.value.data.data) || (u.value.data) || []
    if (v.status === 'fulfilled') videos.value = (v.value.data.data) || (v.value.data) || []
  } catch (e) { /* 部分失败不影响展示 */ }
}
function backToList() { selected.value = null; selPlayer.value = null; detail.value = null; season.value = null; upcoming.value = []; videos.value = [] }

function toggleAdd(tb) { addOpen.value = addOpen.value === tb ? null : tb; form.value = { title: '', url: '' } }
async function submitVideo(cat) {
  if (!form.value.url || !selected.value) return
  try {
    await api.addPlayerVideo(selected.value, { category: cat, title: form.value.title || cat, url: form.value.url, source: 'manual' })
    const { data } = await api.playerVideos(selected.value)
    videos.value = (data.data) || data || []
    addOpen.value = null; form.value = { title: '', url: '' }
  } catch (e) { /* 忽略 */ }
}

onMounted(() => { loadFollows(); loadFeed() })
</script>

<style scoped>
.back { background: none; border: none; color: var(--teal); cursor: pointer; font-size: 14px; padding: 0 0 12px; font-weight: 600; }
.back:hover { color: var(--gold); }
.hero { display: flex; gap: 16px; align-items: center; }
.hero-ava { width: 64px; height: 64px; border-radius: 12px; overflow: hidden; background: var(--panel-2); display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.hero-ava img { width: 100%; height: 100%; object-fit: cover; }
.hero-ph { font-size: 28px; font-weight: 800; color: var(--gold); }

.tabs { display: flex; gap: 6px; flex-wrap: wrap; margin: 16px 0 14px; border-bottom: 1px solid var(--border); padding-bottom: 8px; }
.tab { background: transparent; border: none; color: var(--muted); cursor: pointer; font-size: 14px; padding: 6px 12px; border-radius: 8px; font-weight: 600; }
.tab:hover { color: var(--gold); }
.tab.active { color: #1a1a1a; background: var(--gold); }

.grid-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.stat-card { text-align: center; padding: 14px 8px; }
.stat { font-size: 26px; font-weight: 800; }
.stat-label { font-size: 12px; color: var(--muted); margin-top: 4px; }
.rec { margin-top: 14px; font-size: 14px; color: var(--muted); }
.bio { margin: 14px 0 0; line-height: 1.6; color: var(--text); }

.timeline { margin-top: 10px; }
.tl-item { display: flex; gap: 12px; align-items: stretch; }
.tl-year { flex: 0 0 56px; text-align: right; font-weight: 700; color: var(--gold); font-size: 14px; padding-top: 2px; }
.tl-line { position: relative; width: 14px; display: flex; justify-content: center; }
.tl-dot { width: 10px; height: 10px; border-radius: 50%; background: var(--teal); margin-top: 5px; }
.tl-line::before { content: ''; position: absolute; top: 0; bottom: 0; width: 2px; background: var(--border); left: 50%; transform: translateX(-50%); }
.tl-item:last-child .tl-line::before { bottom: 50%; }
.tl-desc { flex: 1; padding: 0 0 16px; font-size: 14px; }

.season-wrap { margin-top: 4px; }

.empty { padding: 8px 0 14px; display: flex; flex-direction: column; gap: 12px; align-items: flex-start; }
.p-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 14px; }
.p-card { background: var(--panel-2); border: 1px solid var(--border); border-radius: 12px; padding: 14px; cursor: pointer; transition: border-color .15s, transform .15s; }
.p-card:hover { border-color: var(--gold); transform: translateY(-2px); }
.p-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.p-name { font-weight: 700; font-size: 15px; color: var(--gold); }
.vlinks { gap: 8px; margin-top: 12px; flex-wrap: wrap; }
.tap { margin-top: 10px; font-size: 12px; color: var(--teal); }
.btn-sm { padding: 4px 12px; font-size: 12px; border-radius: 6px; cursor: pointer; font-weight: 600; background: var(--gold); color: #1a1a1a; border: none; }
.btn-sm.danger { background: transparent; color: var(--teal); border: 1px solid var(--teal); }
.btn-sm:disabled { opacity: .5; cursor: default; }

.feed { display: flex; flex-direction: column; gap: 2px; }
.f-row { display: flex; gap: 14px; padding: 10px 4px; border-bottom: 1px solid var(--border); align-items: baseline; }
.f-row:last-child { border-bottom: none; }
.f-date { flex: 0 0 96px; color: var(--muted); font-size: 13px; }
.f-main { flex: 1; min-width: 0; }
.f-event { font-size: 12px; margin-bottom: 3px; }
.f-teams { font-weight: 600; font-size: 14px; display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }
.f-teams .vs { color: var(--muted); font-size: 12px; font-weight: 400; }
.f-teams .link { color: inherit; text-decoration: none; border-bottom: 1px dashed rgba(212,175,55,.5); }
.f-teams .link:hover { color: var(--gold); }
.score { font-variant-numeric: tabular-nums; }
.badge { font-size: 11px; font-weight: 700; padding: 1px 8px; border-radius: 20px; }
.badge.w { background: rgba(212,175,55,.18); color: #d4af37; }
.badge.l { background: rgba(47,164,164,.18); color: #2fa4a4; }
.badge.tbd { background: rgba(138,160,179,.18); color: #8aa0b3; }
.badge.ai { background: rgba(212,175,55,.14); color: var(--gold); }

.douyin-search { display: inline-block; margin-bottom: 14px; }
.v-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 12px; }
.v-card { background: var(--panel-2); border: 1px solid var(--border); border-radius: 12px; padding: 12px; text-decoration: none; color: inherit; display: flex; flex-direction: column; gap: 6px; }
.v-card:hover { border-color: var(--gold); }
.v-thumb { width: 100%; height: 90px; border-radius: 8px; background: linear-gradient(135deg, #2fa4a4, #1a6f6f); display: flex; align-items: center; justify-content: center; font-size: 28px; color: #fff; }
.v-title { font-size: 13px; font-weight: 600; line-height: 1.4; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.v-open { font-size: 12px; color: var(--teal); }
.add-box { margin-top: 16px; }
.add-form { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 10px; align-items: center; }
.add-form input { background: var(--panel-2); border: 1px solid var(--border); color: var(--text); border-radius: 8px; padding: 7px 10px; font-size: 13px; min-width: 200px; }
</style>
