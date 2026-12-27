<template>
  <div>
    <h2>{{ t('nav.news') }}</h2>
    <p class="muted" style="margin:-6px 0 16px">
      {{ t('news.source') }} · {{ t('news.count', { n: news.length }) }}
      <span v-if="latest"> · {{ t('news.latest') }}{{ latest }}</span>
    </p>

    <div class="card" style="margin-bottom:16px">
      <div class="row wrap" style="align-items:center; gap:10px">
        <input class="input" v-model="kw" :placeholder="t('news.search')" style="max-width:260px" />
        <select class="input" v-model="cat" style="max-width:180px">
          <option value="">{{ t('news.allCat') }}</option>
          <option v-for="c in cats" :key="c" :value="c">{{ c }}</option>
        </select>
        <span style="flex:1"></span>
        <span class="muted" style="font-size:12px" v-if="crawlState.last_news">
          {{ t('news.lastUpdate') }}{{ crawlState.last_news }}
        </span>
        <button class="btn-ghost" @click="load">{{ t('common.refresh') }}</button>
        <button class="btn-primary" :disabled="crawlState.running" @click="refreshNews">
          <span v-if="crawlState.running" class="spin">↻</span>
          <span v-else>⟳</span>
          {{ crawlState.running ? t('news.crawling') : t('news.fetch') }}
        </button>
      </div>
      <p v-if="crawlMsg" class="muted" style="margin:8px 0 0; font-size:12px">{{ crawlMsg }}</p>
    </div>

    <div v-if="loading" class="muted" style="padding:20px">{{ t('common.loading') }}</div>
    <div v-else-if="!filtered.length" class="card muted">{{ t('news.noMatch') }}</div>

    <div v-else class="news-grid">
      <article v-for="n in filtered" :key="n.newsId" class="card news-card">
        <a v-if="n.imageUrl" :href="n.url" target="_blank" rel="noopener" class="news-img">
          <img :src="n.imageUrl" :alt="n.title" loading="lazy" />
        </a>
        <div class="news-body">
          <div class="row" style="align-items:center; gap:8px; margin-bottom:6px">
            <span v-if="n.tags" class="tag">{{ n.tags }}</span>
            <span class="muted" style="font-size:12px">{{ fmtDate(n.publishTime) }}</span>
          </div>
          <h3 class="news-title">
            <a :href="n.url" target="_blank" rel="noopener">{{ displayTitle(n) }}</a>
          </h3>
          <div v-if="showEnTitle(n)" class="news-title-en muted">{{ n.title }}</div>
          <p class="muted news-summary">{{ displaySummary(n) }}</p>
          <div class="row" style="align-items:center; gap:10px">
            <a :href="n.url" target="_blank" rel="noopener" class="muted">{{ t('news.readMore') }}</a>
            <span class="muted" style="font-size:12px">{{ n.source || 'WST' }}</span>
          </div>
        </div>
      </article>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { api, crawl } from '../api'
import { t, locale } from '../utils/i18n'

const news = ref([])
const kw = ref('')
const cat = ref('')
const loading = ref(true)

// 后端更新服务状态
const crawlState = ref({ running: false, last_news: null, message: '' })
const crawlMsg = ref('')

const cats = computed(() =>
  [...new Set(news.value.map(n => n.tags).filter(Boolean))].sort())

// 中文模式优先显示中文标题，英文模式显示原文
function displayTitle(n) {
  if (locale.value === 'zh' && n.titleCn) return n.titleCn
  return n.title
}
function showEnTitle(n) {
  return locale.value === 'zh' && !!n.titleCn && n.titleCn !== n.title
}
function displaySummary(n) {
  if (locale.value === 'zh' && n.summaryCn) return n.summaryCn
  return n.summary || (n.content || '').slice(0, 140)
}

const filtered = computed(() => {
  const k = kw.value.trim().toLowerCase()
  return news.value.filter(n => {
    if (cat.value && n.tags !== cat.value) return false
    if (!k) return true
    return (n.title || '').toLowerCase().includes(k)
      || (n.titleCn || '').toLowerCase().includes(k)
      || (n.summary || '').toLowerCase().includes(k)
      || (n.content || '').toLowerCase().includes(k)
  })
})

const latest = computed(() => {
  const tms = news.value.map(n => n.publishTime).filter(Boolean).sort().pop()
  return tms ? String(tms).slice(0, 10) : ''
})

function fmtDate(s) {
  if (!s) return ''
  return String(s).slice(0, 16).replace('T', ' ')
}

async function load() {
  loading.value = true
  try {
    const { data: r } = await api.listNews(200)
    news.value = r.data || []
  } catch (e) {
    news.value = []
  } finally {
    loading.value = false
  }
}

async function fetchCrawlStatus() {
  try {
    const r = await crawl.status()
    crawlState.value = {
      running: !!r.running,
      last_news: r.last_news || null,
      message: r.message || '',
    }
  } catch (e) { /* 更新服务未启动时忽略 */ }
}

async function refreshNews() {
  if (crawlState.value.running) return
  crawlMsg.value = t('news.notified')
  try {
    await crawl.news()
  } catch (e) {
    crawlMsg.value = t('news.noService')
    return
  }
  let waited = 0
  while (waited < 180) {
    await new Promise((res) => setTimeout(res, 2000))
    waited += 2
    try {
      const r = await crawl.status()
      crawlState.value = { running: !!r.running, last_news: r.last_news || null, message: r.message || '' }
      crawlMsg.value = r.running ? t('news.crawlingStatus') : (r.error ? t('news.crawlErr') + r.error : t('news.doneRefresh'))
      if (!r.running) break
    } catch (e) { break }
  }
  await load()
  await fetchCrawlStatus()
}

onMounted(() => { load(); fetchCrawlStatus() })
</script>

<style scoped>
.news-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 14px;
}
.news-card { padding: 0; overflow: hidden; display: flex; flex-direction: column; }
.news-img { display: block; height: 170px; overflow: hidden; background: #0f1a22; }
.news-img img { width: 100%; height: 170px; object-fit: cover; display: block; }
.news-body { padding: 12px 14px 14px; display: flex; flex-direction: column; gap: 6px; flex: 1; }
.news-title { margin: 0; font-size: 15px; line-height: 1.45; }
.news-title a { color: var(--text, #e6edf3); text-decoration: none; }
.news-title a:hover { color: #d4af37; }
.news-title-en { font-size: 12px; line-height: 1.4; margin-top: 3px; opacity: .75; }
.news-summary {
  margin: 0; font-size: 13px; line-height: 1.6; flex: 1;
  display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical;
  overflow: hidden;
}
.btn-primary {
  border: 1px solid var(--gold, #c8a951);
  background: var(--wst, #103b28);
  color: var(--gold, #c8a951);
  padding: 7px 14px; border-radius: 8px; cursor: pointer;
  font-size: 13px; font-weight: 600;
}
.btn-primary:hover:not(:disabled) { background: #0c2e20; }
.btn-primary:disabled { opacity: .6; cursor: default; }
.spin { display: inline-block; animation: spin 1s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
