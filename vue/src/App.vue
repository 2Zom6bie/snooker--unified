<template>
  <div>
    <header class="app-header">
      <h1>{{ t('app.title') }}</h1>
      <nav class="nav">
        <router-link to="/">{{ t('nav.dashboard') }}</router-link>
        <router-link to="/players">{{ t('nav.players') }}</router-link>
        <router-link to="/rankings">{{ t('nav.rankings') }}</router-link>
        <router-link to="/events">{{ t('nav.events') }}</router-link>
        <router-link to="/seasons">{{ t('nav.seasons') }}</router-link>
        <router-link to="/preview">{{ t('nav.preview') }}</router-link>
        <router-link to="/h2h">{{ t('nav.h2h') }}</router-link>
        <router-link to="/news">{{ t('nav.news') }}</router-link>
        <router-link to="/predict">{{ t('nav.predict') }}</router-link>
        <router-link to="/center">{{ t('nav.profile') }}</router-link>
      </nav>
      <div class="row" v-if="user">
        <span class="muted">{{ user.username }}</span>
        <span class="tag">{{ user.role }}</span>
        <a href="#" @click.prevent="logout">{{ t('user.logout') }}</a>
      </div>
      <div v-else><router-link to="/login">{{ t('user.login') }}</router-link></div>
      <button class="lang-btn" @click="toggleLang">{{ locale === 'zh' ? 'EN' : '中文' }}</button>
    </header>
      <div class="layout">
        <main class="content">
          <router-view />
        </main>
      </div>
    <DataUpdater />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { api } from './api'
import { useNameCn } from './utils/useNameCn'
import { t, locale, setLocale } from './utils/i18n'
import DataUpdater from './components/DataUpdater.vue'

const user = ref(null)
const { ensure: ensureNameCn } = useNameCn()

function toggleLang() {
  setLocale(locale.value === 'zh' ? 'en' : 'zh')
}

async function autoLogin() {
  const t = localStorage.getItem('token')
  const u = localStorage.getItem('user')
  if (t && u) { user.value = JSON.parse(u); return }
  // 自动以球迷身份登录，便于演示需鉴权的预测接口
  try {
    const { data } = await api.login('fan', 'fan123')
    localStorage.setItem('token', data.data.token)
    localStorage.setItem('user', JSON.stringify({ username: data.data.username, role: data.data.role }))
    user.value = { username: data.data.username, role: data.data.role }
  } catch (e) { /* 未启动后端时忽略 */ }
}

function logout() {
  localStorage.removeItem('token')
  localStorage.removeItem('user')
  user.value = null
}

onMounted(() => {
  autoLogin()
  // 全局预加载「英文名 -> 中文名」映射，供各页面直接调用 cn()
  ensureNameCn()
})
</script>

<style scoped>
.lang-btn {
  margin-left: 12px;
  padding: 6px 14px;
  border: 1px solid var(--gold);
  background: transparent;
  color: var(--gold);
  border-radius: 20px;
  cursor: pointer;
  font-weight: 600;
  font-size: 13px;
  transition: background .15s, color .15s;
}
.lang-btn:hover { background: var(--gold); color: #1a1f24; }
</style>
