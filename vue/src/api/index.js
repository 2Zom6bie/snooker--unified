import http from './http'
import Stomp from 'stompjs'
import SockJS from 'sockjs-client'

export const api = {
  login: (username, password) => http.post('/auth/login', { username, password }),
  listPlayers: (kw) => http.get('/players', { params: { kw } }),
  nameMap: () => http.get('/players/name-map'),
  playerDetail: (id) => http.get(`/players/${id}`),
  playerSeason: (id) => http.get(`/players/${id}/season`),
  playerVideos: (id, category) => http.get(`/players/${id}/videos`, { params: category ? { category } : {} }),
  addPlayerVideo: (id, body) => http.post(`/players/${id}/videos`, body),
  listEvents: () => http.get('/events'),
  // 世界排名：榜单索引 + 某榜单明细
  rankings: () => http.get('/rankings'),
  rankingDetail: (type, live) => http.get(`/rankings/${type}`, { params: { live } }),
  eventStats: () => http.get('/events/stats'),
  editionsAll: () => http.get('/events/editions'),
  seasonList: () => http.get('/events/seasons'),
  editionsBySeason: (season) => http.get('/events/editions/by-season', { params: { season } }),
  eventEditions: (id) => http.get(`/events/${id}/editions`),
  eventChampions: (id) => http.get(`/events/${id}/champions`),
  edition: (id) => http.get(`/events/edition/${id}`),
  matchTree: (editionId) => http.get('/matches/tree', { params: { editionId } }),
  bracket: (editionId) => http.get('/matches/bracket', { params: { editionId } }),
  matchFrames: (matchId) => http.get(`/matches/${matchId}/frames`),
  headToHead: (a, b) => http.get('/matches/head-to-head', { params: { a, b } }),
  predict: (payload) => http.post('/predictions', payload),
  predictionHistory: () => http.get('/predictions'),
  listNews: () => http.get('/news'),
  addNews: (body) => http.post('/news', body),
  dashboardOverview: () => http.get('/dashboard/overview'),
  // 每种统计图都有独立后端接口（一图一页用）
  worldNo1: () => http.get('/dashboard/world-no1'),
  tripleCrown: () => http.get('/dashboard/triple-crown'),
  heatmap: () => http.get('/dashboard/heatmap'),
  prizeTrend: () => http.get('/dashboard/prize-trend'),

  // 个人中心：关注 / 取消关注 / 关注状态 / 关注列表 / 关注球员近期比赛
  follows: () => http.get('/me/follows'),
  follow: (id) => http.post('/me/follow/' + id),
  unfollow: (id) => http.delete('/me/follow/' + id),
  followStatus: (id) => http.get('/me/follow/status', { params: { playerId: id } }),
  feed: () => http.get('/me/feed'),
  upcoming: (playerId) => http.get('/matches/upcoming', { params: { playerId } }),
}

/**
 * 数据更新服务（/crawl 由 Vite 代理到 5002）。
 * 用于「点击刷新」与展示更新状态：后端会去 WST / CueTracker 抓取最新新闻与比赛。
 */
async function crawlJson(url, opts) {
  const r = await fetch('/crawl' + url, opts || {})
  if (!r.ok) throw new Error('crawl http ' + r.status)
  return r.json()
}

/**
 * Flask AI 中台（/ai 由 Vite 代理到 5000）。
 * 赛事前瞻的「近期赛事」与「大模型胜率预测」走这里，避免被 Spring 15s 超时误杀本地模型。
 */
async function flaskJson(url, opts) {
  const r = await fetch('/ai' + url, opts || {})
  if (!r.ok) throw new Error('ai http ' + r.status)
  return r.json()
}
export const ai = {
  upcomingEvents: () => flaskJson('/upcoming-events'),
  // 某赛事的签表（对阵列表），供「点对阵直接预测」
  eventDraw: (id) => flaskJson('/event-draw?id=' + encodeURIComponent(id)),
  // 直接调 Flask 大模型（Ollama 本地模型或确定性兜底），超时放宽到 90s
  predict: (payload) =>
    flaskJson('/predict', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
}
export const crawl = {
  status: () => crawlJson('/api/crawl/status'),
  log: () => crawlJson('/api/crawl/log'),
  refresh: (refetch = false) =>
    crawlJson('/api/crawl/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refetch: !!refetch }),
    }),
  news: () =>
    crawlJson('/api/crawl/news', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }),
  matches: (refetch = false) =>
    crawlJson('/api/crawl/matches' + (refetch ? '?refetch=1' : ''), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    }),
  // 从 WST 官方 tournaments API 补全赛季赛事（赛季默认取当前，如 2026 表示 2026-27）
  tournaments: (season) =>
    crawlJson('/api/crawl/tournaments' + (season ? `?season=${season}` : ''), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    }),
  // 从 WST 官方 players/rankings API 更新球员资料与排名；full=true 连生平/大事记一起重抓
  players: (full = false) =>
    crawlJson('/api/crawl/players' + (full ? '?full=1' : ''), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    }),
}

/**
 * 静默登录：演示环境用内置观众账号换取 JWT，避免预测等写接口 401。
 * 已存在 token 时直接返回，失败不影响只读页面。
 */
export async function autoLogin() {
  if (localStorage.getItem('token')) return true
  try {
    const { data: r } = await api.login('fan', 'fan123')
    if (r && r.code === 0 && r.data && r.data.token) {
      localStorage.setItem('token', r.data.token)
      return true
    }
  } catch (e) { /* 忽略：后端不可用时页面仍应可读 */ }
  return false
}

/** 连接 Spring Boot WebSocket 动态看板 */
export function connectLive(onMessage) {
  const sock = new SockJS('http://localhost:8080/api/ws')
  const client = Stomp.over(sock)
  client.connect({}, () => {
    client.subscribe('/topic/updates', (msg) => {
      try { onMessage(JSON.parse(msg.body)) } catch (e) { /* ignore */ }
    })
  })
  return client
}
