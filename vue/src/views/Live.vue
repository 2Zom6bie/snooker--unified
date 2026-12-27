<template>
  <div>
    <h2>{{ t('live.title') }}</h2>
    <div class="card">
      <div class="row">
        <span :class="connected ? 'pill pill-green' : 'pill pill-red'">{{ connected ? t('live.connected') : t('live.disconnected') }}</span>
        <button class="btn" @click="runDemo">{{ t('live.trigger') }}</button>
      </div>
      <p class="muted">{{ t('live.desc') }}</p>
    </div>
    <div class="grid grid-2">
      <div class="card">
        <h3>{{ t('live.stream') }}</h3>
        <div v-if="!feed.length" class="muted">{{ t('live.waiting') }}</div>
        <div v-for="(m,i) in feed" :key="i" style="margin-bottom:8px;padding:8px;border:1px solid #243845;border-radius:6px">
          <span class="tag">{{ m.type }}</span>
          <span class="muted">{{ m.time }}</span>
          <div v-if="m.type==='prediction'">{{ m.playerA }} vs {{ m.playerB }} → A胜率 {{ m.winRateA }}%</div>
          <div v-else-if="m.type==='news'">{{ m.title }}（{{ m.source }}）</div>
          <div v-else>{{ t('live.heartbeat') }}</div>
        </div>
      </div>
      <div class="card">
        <h3>{{ t('live.news') }}</h3>
        <div v-for="n in news" :key="n.newsId" style="margin-bottom:10px">
          <b>{{ n.title }}</b> <span class="muted">{{ n.source }} · {{ n.publishTime }}</span>
          <p class="muted">{{ n.summary || (n.content || '').slice(0, 60) }}</p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { api, connectLive } from '../api'
import { t } from '../utils/i18n'
const feed = ref([])
const news = ref([])
const connected = ref(false)
let client = null

function runDemo() {
  api.predict({ playerA: 'Ronnie O\'Sullivan', playerB: 'Zhao Xintong', eventContext: 'World Championship Final' })
    .catch(() => {})
}

async function loadNews() {
  try { const { data: r } = await api.listNews(); news.value = r.data || [] } catch (e) {}
}

onMounted(() => {
  try {
    client = connectLive((m) => { feed.value.unshift(m); if (feed.value.length > 30) feed.value.pop() })
    connected.value = true
  } catch (e) { connected.value = false }
  loadNews()
})

onBeforeUnmount(() => { client && client.disconnect && client.disconnect() })
</script>
