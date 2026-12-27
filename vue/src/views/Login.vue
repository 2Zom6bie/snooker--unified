<template>
  <div class="card" style="max-width:360px;margin-top:40px">
    <h3>{{ t('login.title') }}</h3>
    <div style="margin-bottom:10px">
      <label class="muted">{{ t('login.user') }}</label>
      <input class="input" v-model="username" :placeholder="'fan'" />
    </div>
    <div style="margin-bottom:10px">
      <label class="muted">{{ t('login.pass') }}</label>
      <input class="input" type="password" v-model="password" @keyup.enter="doLogin" />
    </div>
    <button class="btn" :disabled="loading" @click="doLogin">{{ loading ? t('login.submitting') : t('login.submit') }}</button>
    <div v-if="err" style="margin-top:10px"><span class="pill pill-red">{{ err }}</span></div>
    <p class="muted" style="margin-top:10px">{{ t('login.demo') }}</p>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'
import { t } from '../utils/i18n'
const router = useRouter()
const username = ref('fan')
const password = ref('fan123')
const loading = ref(false)
const err = ref('')

async function doLogin() {
  loading.value = true; err.value = ''
  try {
    const { data: r } = await api.login(username.value, password.value)
    localStorage.setItem('token', r.data.token)
    localStorage.setItem('user', JSON.stringify({ username: r.data.username, role: r.data.role }))
    router.push('/')
  } catch (e) {
    err.value = (e.response && e.response.data && e.response.data.message) || t('login.fail')
  } finally { loading.value = false }
}
</script>
