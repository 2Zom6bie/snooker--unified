<template>
  <div>
    <h2>{{ t('rankings.title') }}</h2>
    <p class="muted" style="margin:-6px 0 16px">
      {{ t('rankings.subtitle') }}
      <span v-if="snapshotDate"> · {{ t('common.source') }} {{ snapshotDate }}</span>
      <span v-if="meta.recalculateAfter"> · {{ meta.recalculateAfter }}</span>
    </p>

    <div class="card">
      <div class="row wrap" style="gap:8px; align-items:center">
        <button v-for="l in types" :key="l.type" class="btn-ghost"
                :class="{ active: l.type === type }" @click="pick(l)">
          {{ t('rankings.type.' + l.type) || l.name }}
          <span class="muted" style="font-weight:400"> ({{ l.count }})</span>
        </button>
        <span style="flex:1"></span>
        <label v-if="hasLive" class="row" style="gap:6px; align-items:center; cursor:pointer">
          <input type="checkbox" v-model="live" @change="load" />
          <span class="muted" style="font-size:13px">{{ t('rankings.live') }}</span>
        </label>
      </div>
    </div>

    <div class="card">
      <table>
        <thead>
          <tr>
            <th style="width:64px">{{ t('rankings.col.rank') }}</th>
            <th>{{ t('rankings.col.player') }}</th>
            <th style="width:120px">{{ t('rankings.col.country') }}</th>
            <th style="width:180px; text-align:right">{{ metricLabel }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows" :key="r.position">
            <td><b class="pos" :class="{ top: r.position <= 16 }">{{ r.position }}</b></td>
            <td>
              <div class="row" style="gap:10px; align-items:center">
                <img v-if="r.photo" class="ava" :src="photoUrl(r.photo)" :alt="r.playerName" loading="lazy" />
                <span v-else class="ava ava-ph">{{ initial(r) }}</span>
                <span>
                  <router-link v-if="r.playerId" :to="`/players/${r.playerId}`">
                    {{ dn(r.playerName) }}
                  </router-link>
                  <b v-else>{{ dn(r.playerName) }}</b>
                  <span v-if="locale === 'zh' && r.nameCn" class="muted" style="margin-left:6px; font-size:12px">{{ r.playerName }}</span>
                  <span v-if="r.nickname" class="tag" style="margin-left:6px">{{ r.nickname }}</span>
                </span>
              </div>
            </td>
            <td class="muted">{{ dCc(r.country) }}</td>
            <td style="text-align:right" class="num">{{ metricValue(r) }}</td>
          </tr>
        </tbody>
      </table>
      <div v-if="!rows.length" class="muted" style="padding:16px">{{ t('rankings.empty') }}</div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { fmtExact } from '../utils/format'
import { t, dn, dCc, locale } from '../utils/i18n'

const PHOTO = 'https://images.gc.wstservices.co.uk/600x600/'

const lists = ref([])
const snapshotDate = ref('')
const type = ref('world')
const live = ref(true)
const rows = ref([])
const meta = ref({})

const photoUrl = (f) => PHOTO + f
const initial = (r) => (r.nameCn || r.playerName || '?').slice(0, 1)

/** 榜单去重（每个 type 可能同时有 live / 非 live 两版），取条数较多的作为展示 */
const types = computed(() => {
  const m = new Map()
  for (const l of lists.value) {
    const cur = m.get(l.type)
    if (!cur) m.set(l.type, { ...l })
    else cur.count = Math.max(cur.count, l.count)
  }
  const order = ['world', 'one_year', 'betvictor', 'end_of_season', 'centuries', 'ast']
  return [...m.values()].sort((a, b) => {
    const ia = order.indexOf(a.type), ib = order.indexOf(b.type)
    return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib)
  })
})

/** 当前榜单是否有 live 版 */
const hasLive = computed(() => lists.value.some((l) => l.type === type.value && l.live))

const metricLabel = computed(() => {
  const m = meta.value.metric
  if (m === 'centuries') return t('rankings.metric.centuries')
  if (m === 'ast') return t('rankings.metric.ast')
  return t('rankings.metric.money')
})

function metricValue(r) {
  const m = meta.value.metric
  if (m === 'centuries') return r.centuriesCount ?? '—'
  if (m === 'ast') return r.playerAst ?? '—'
  return fmtExact(r.prizeMoney)
}

function pick(l) {
  type.value = l.type
  live.value = lists.value.some((x) => x.type === l.type && x.live)
  load()
}

async function load() {
  try {
    const { data: r } = await api.rankingDetail(type.value, live.value)
    const d = (r && r.code === 0) ? r.data : null
    rows.value = (d && d.rows) || []
    meta.value = d || {}
  } catch (e) {
    rows.value = []
    meta.value = {}
  }
}

onMounted(async () => {
  try {
    const { data: r } = await api.rankings()
    const d = (r && r.code === 0) ? r.data : null
    lists.value = (d && d.lists) || []
    snapshotDate.value = (d && d.snapshotDate) || ''
  } catch (e) { lists.value = [] }
  await load()
})
</script>

<style scoped>
.ava { width: 34px; height: 34px; border-radius: 50%; object-fit: cover; background: var(--panel-2); flex: 0 0 34px; }
.ava-ph {
  display: inline-flex; align-items: center; justify-content: center;
  color: var(--muted); font-size: 14px; font-weight: 600;
}
.pos { font-size: 15px; color: var(--muted); }
.pos.top { color: var(--gold); font-size: 17px; }
.num { font-variant-numeric: tabular-nums; font-weight: 600; }
</style>
