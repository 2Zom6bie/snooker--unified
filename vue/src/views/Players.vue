<template>
  <div>
    <h2>{{ t('players.title') }}</h2>

    <div class="card">
      <div class="row wrap" style="gap:12px; align-items:center">
        <input class="input" v-model="kw" :placeholder="t('players.search')" @input="onSearch" style="max-width:280px" />
        <span class="muted">{{ t('players.count', { n: filtered.length }) }}</span>
        <div class="row" style="margin-left:auto; gap:8px; align-items:center">
          <span class="muted">{{ t('players.sort') }}</span>
          <select class="input" v-model="sortKey" style="max-width:150px">
            <option value="rankingTitles">{{ t('players.sort.ranking') }}</option>
            <option value="tripleCrownTitles">{{ t('players.sort.triple') }}</option>
            <option value="centuryBreaks">{{ t('players.sort.century') }}</option>
            <option value="nameEn">{{ t('players.sort.name') }}</option>
          </select>
        </div>
      </div>
    </div>

    <div class="card">
      <table>
        <thead>
          <tr>
            <th>{{ t('players.col.player') }}</th><th>{{ t('players.col.nat') }}</th><th>{{ t('players.col.born') }}</th>
            <th style="text-align:right">{{ t('players.col.century') }}</th>
            <th style="text-align:right">{{ t('players.col.ranking') }}</th>
            <th style="text-align:right">{{ t('players.col.triple') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="p in pageRows" :key="p.playerId">
            <td><router-link :to="`/players/${p.playerId}`">{{ dn(p.nameEn) }}</router-link></td>
            <td class="muted">{{ dNat(p.nationality) }}</td>
            <td class="muted">{{ p.bornYear || '—' }}</td>
            <td style="text-align:right">{{ p.centuryBreaks }}</td>
            <td style="text-align:right">{{ p.rankingTitles }}</td>
            <td style="text-align:right">
              <span class="pill pill-red" v-if="p.tripleCrownTitles">{{ p.tripleCrownTitles }}</span>
              <span class="muted" v-else>0</span>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="!filtered.length" class="muted" style="padding:16px">{{ t('players.empty') }}</div>

      <div class="row" v-if="filtered.length" style="margin-top:16px; gap:12px; align-items:center; justify-content:center">
        <button class="btn" :disabled="page === 1" @click="page = 1">{{ t('players.first') }}</button>
        <button class="btn" :disabled="page === 1" @click="page--">{{ t('players.prev') }}</button>
        <span class="muted">{{ t('players.page', { p: page, t: totalPages }) }}</span>
        <button class="btn" :disabled="page === totalPages" @click="page++">{{ t('players.next') }}</button>
        <button class="btn" :disabled="page === totalPages" @click="page = totalPages">{{ t('players.last') }}</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { api } from '../api'
import { t, dn, dNat } from '../utils/i18n'

const players = ref([])
const kw = ref('')
const sortKey = ref('rankingTitles')
const page = ref(1)
const pageSize = 50

async function load() {
  try {
    const { data: r } = await api.listPlayers('')
    players.value = r.data || []
  } catch (e) {
    players.value = []
  }
}

const filtered = computed(() => {
  const k = kw.value.trim().toLowerCase()
  let list = players.value
  if (k) {
    list = list.filter(p =>
      (p.nameEn || '').toLowerCase().includes(k) ||
      (p.nameCn || '').toLowerCase().includes(k))
  }
  const s = sortKey.value
  return [...list].sort((a, b) => {
    if (s === 'nameEn') return String(a[s] || '').localeCompare(String(b[s] || ''))
    return (b[s] || 0) - (a[s] || 0)
  })
})

const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize)))
const pageRows = computed(() =>
  filtered.value.slice((page.value - 1) * pageSize, page.value * pageSize))

// 搜索/排序变化时回到第一页（本地过滤，无需重复请求）
function onSearch() { page.value = 1 }
watch(sortKey, () => { page.value = 1 })

onMounted(load)
</script>
