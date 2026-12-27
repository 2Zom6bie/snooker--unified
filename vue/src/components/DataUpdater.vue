<template>
  <div class="du-root">
    <button class="du-fab" :class="{ busy: st.running }" @click="open = !open" title="数据更新">
      <span class="spin" v-if="st.running">↻</span><span v-else>⟳</span>
    </button>

    <div v-if="open" class="du-panel">
      <div class="du-head">
        <strong>数据更新服务</strong>
        <span class="du-dot" :class="{ on: st.running }"></span>
        <button class="du-x" @click="open = false">×</button>
      </div>

      <div class="du-status">
        <div><span class="muted">状态</span> <b>{{ st.running ? '更新中…' : '空闲' }}</b></div>
        <div><span class="muted">新闻最后更新</span> {{ st.last_news || '—' }}</div>
        <div><span class="muted">比赛最后更新</span> {{ st.last_matches || '—' }}</div>
        <div v-if="st.news_count != null"><span class="muted">新闻 / 比赛</span> {{ st.news_count }} / {{ st.match_count }}</div>
      </div>

      <div class="du-msg" v-if="msg">{{ msg }}</div>
      <div class="du-err" v-if="st.error">{{ st.error }}</div>

      <div class="du-actions">
        <button class="btn-g" :disabled="st.running" @click="doRefresh">立即更新（新闻+比赛）</button>
        <button class="btn-y" :disabled="st.running" @click="doMatches">重新抓取比赛数据源</button>
        <button class="btn-y" :disabled="st.running" @click="doNews">仅抓新闻</button>
      </div>
      <p class="du-tip muted">后端每日 {{ hour }}:{{ minute }} 自动更新（需在 WSL 运行 updater 服务）。</p>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, reactive } from 'vue'
import { crawl } from '../api'

const open = ref(false)
const msg = ref('')
const hour = ref(import.meta.env.VITE_CRAWL_HOUR || '6')
const minute = ref(import.meta.env.VITE_CRAWL_MINUTE || '30')

const st = reactive({ running: false, last_news: null, last_matches: null, news_count: null, match_count: null, error: '' })
let timer = null

async function fetchStatus() {
  try {
    const r = await crawl.status()
    st.running = !!r.running
    st.last_news = r.last_news || null
    st.last_matches = r.last_matches || null
    st.news_count = r.news_count
    st.match_count = r.match_count
    st.error = r.error || ''
  } catch (e) { /* 服务未启动 */ }
}

async function pollUntilDone() {
  let waited = 0
  while (waited < 240) {
    await new Promise((res) => setTimeout(res, 2000))
    waited += 2
    await fetchStatus()
    if (!st.running) break
  }
}

async function doRefresh() {
  msg.value = '已触发：抓取最新新闻 + 比赛（增量）…'
  try { await crawl.refresh(false) } catch (e) { msg.value = '更新服务未启动'; return }
  await pollUntilDone(); msg.value = '更新完成'
}
async function doMatches() {
  msg.value = '已触发：重新抓取 CueTracker 赛季数据…'
  try { await crawl.matches(true) } catch (e) { msg.value = '更新服务未启动'; return }
  await pollUntilDone(); msg.value = '比赛数据更新完成'
}
async function doNews() {
  msg.value = '已触发：抓取最新新闻…'
  try { await crawl.news() } catch (e) { msg.value = '更新服务未启动'; return }
  await pollUntilDone(); msg.value = '新闻更新完成'
}

function startPoll() {
  if (timer) return
  // 降频到 20 秒：避免持续高频请求让浏览器任务栏一直显示"有活动/消息"
  timer = setInterval(() => { if (!document.hidden) fetchStatus() }, 20000)
}
function stopPoll() { if (timer) { clearInterval(timer); timer = null } }
function onVisibility() { if (document.hidden) stopPoll(); else { fetchStatus(); startPoll() } }

onMounted(() => {
  fetchStatus()
  startPoll()
  document.addEventListener('visibilitychange', onVisibility)
})
onUnmounted(() => { stopPoll(); document.removeEventListener('visibilitychange', onVisibility) })
</script>

<style scoped>
.du-root { position: fixed; right: 18px; bottom: 18px; z-index: 50; font-size: 13px; }
.du-fab {
  width: 46px; height: 46px; border-radius: 50%;
  border: 1px solid var(--gold, #c8a951); background: var(--wst, #103b28);
  color: var(--gold, #c8a951); font-size: 20px; cursor: pointer;
  box-shadow: 0 4px 14px rgba(0,0,0,.25);
}
.du-fab.busy { animation: pulse 1.4s ease-in-out infinite; }
@keyframes pulse { 0%,100%{ box-shadow:0 0 0 0 rgba(200,169,81,.5);} 50%{ box-shadow:0 0 0 8px rgba(200,169,81,0);} }
.du-panel {
  position: absolute; right: 0; bottom: 56px; width: 300px;
  background: #fff; border: 1px solid #e3e3e3; border-radius: 14px;
  box-shadow: 0 10px 30px rgba(0,0,0,.18); padding: 14px; color: #1c2b22;
}
.du-head { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; }
.du-head strong { color: var(--wst, #103b28); }
.du-dot { width: 9px; height: 9px; border-radius: 50%; background: #bbb; }
.du-dot.on { background: #2fa4a4; animation: pulse 1.4s infinite; }
.du-x { margin-left: auto; border: none; background: none; font-size: 18px; cursor: pointer; color: #888; }
.du-status { display: grid; gap: 4px; margin-bottom: 8px; }
.du-status .muted { display: inline-block; width: 92px; color: #8a8a8a; }
.du-msg { background: #f3f7f4; border-radius: 8px; padding: 6px 8px; margin: 6px 0; color: #2c5; }
.du-err { background: #fdf0f0; border-radius: 8px; padding: 6px 8px; margin: 6px 0; color: #c0392b; }
.du-actions { display: grid; gap: 6px; margin-top: 8px; }
.btn-g, .btn-y {
  border-radius: 8px; padding: 8px; cursor: pointer; font-weight: 600; font-size: 13px;
}
.btn-g { background: var(--wst, #103b28); color: var(--gold, #c8a951); border: 1px solid var(--gold, #c8a951); }
.btn-y { background: #fff; color: var(--wst, #103b28); border: 1px solid var(--wst, #103b28); }
.btn-g:disabled, .btn-y:disabled { opacity: .55; cursor: default; }
.du-tip { margin: 8px 0 0; font-size: 11px; }
.spin { display: inline-block; animation: spin 1s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
