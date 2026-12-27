<template>
  <div>
    <h2>{{ t('events.title') }}</h2>

    <div class="card">
      <div class="row wrap" style="gap:12px; align-items:center">
        <input class="input" v-model="kw" :placeholder="t('events.search')" style="max-width:280px" />
        <span class="muted">{{ t('events.count', { n: filtered.length }) }}</span>
        <div class="row" style="margin-left:auto; gap:8px; align-items:center">
          <span class="muted">{{ t('events.type') }}</span>
          <select class="input" v-model="typeFilter" style="max-width:160px">
            <option value="">{{ t('common.all') }}</option>
            <option v-for="t in types" :key="t" :value="t">{{ t }}</option>
          </select>
        </div>
      </div>
    </div>

    <div class="card">
      <table>
        <thead>
          <tr><th>{{ t('events.col.event') }}</th><th>{{ t('events.col.type') }}</th><th>{{ t('events.col.level') }}</th><th style="width:90px">{{ t('events.col.editions') }}</th><th>{{ t('events.col.desc') }}</th></tr>
        </thead>
        <tbody>
          <tr v-for="e in pageRows" :key="e.eventId">
            <td>
              <router-link :to="`/events/${e.eventId}`">{{ dEvt(e.name) }}</router-link>
              <span v-if="dEvt(e.name) !== e.name" class="muted" style="font-size:12px"> {{ e.name }}</span>
            </td>
            <td class="muted">{{ e.type }}</td>
            <td>
              <span class="pill pill-red" v-if="e.level === '三大赛'">{{ e.level }}</span>
              <span v-else>{{ e.level || '—' }}</span>
            </td>
            <td class="muted">
              <span v-if="edCount[e.eventId]">
                {{ edCount[e.eventId].editions }} 届 / {{ edCount[e.eventId].champions }} 冠
              </span>
              <span v-else>—</span>
            </td>
            <td class="muted">{{ e.description || '—' }}</td>
          </tr>
        </tbody>
      </table>
      <div v-if="!filtered.length" class="muted" style="padding:16px">{{ t('events.empty') }}</div>

      <div class="row" v-if="filtered.length" style="margin-top:16px; gap:12px; align-items:center; justify-content:center">
        <button class="btn" :disabled="page === 1" @click="page = 1">首页</button>
        <button class="btn" :disabled="page === 1" @click="page--">上一页</button>
        <span class="muted">第 {{ page }} / {{ totalPages }} 页</span>
        <button class="btn" :disabled="page === totalPages" @click="page++">下一页</button>
        <button class="btn" :disabled="page === totalPages" @click="page = totalPages">末页</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { api } from '../api'
import { t, dEvt } from '../utils/i18n'

const events = ref([])
const kw = ref('')
const typeFilter = ref('')
const page = ref(1)
const pageSize = 50
// eventId -> { editions, champions }（一次性汇总接口）
const edCount = ref({})

const types = computed(() =>
  [...new Set(events.value.map(e => e.type).filter(Boolean))].sort())

// 三大赛 / 排名赛 / 邀请赛等职业赛事排在前面，业余赛事靠后
const LEVEL_ORDER = { 三大赛: 0, 排名赛: 1, 邀请赛: 2, 联赛: 3, 小型排名赛: 4 }

const filtered = computed(() => {
  const k = kw.value.trim().toLowerCase()
  return events.value.filter(e => {
    if (typeFilter.value && e.type !== typeFilter.value) return false
    if (k && !(e.name || '').toLowerCase().includes(k)) return false
    return true
  }).sort((a, b) => {
    const la = LEVEL_ORDER[a.level] ?? 9
    const lb = LEVEL_ORDER[b.level] ?? 9
    if (la !== lb) return la - lb
    return (a.name || '').localeCompare(b.name || '')
  })
})

const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize)))
const pageRows = computed(() =>
  filtered.value.slice((page.value - 1) * pageSize, page.value * pageSize))

watch([kw, typeFilter], () => { page.value = 1 })

onMounted(async () => {
  try {
    const { data: r } = await api.listEvents()
    events.value = r.data || []
  } catch (e) {}
  try {
    const { data: r } = await api.eventStats()
    const m = {}
    for (const s of r.data || []) m[s.eventId] = s
    edCount.value = m
  } catch (e) {}
})
</script>
