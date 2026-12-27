<template>
  <div>
    <h2>{{ t('predict.title') }}</h2>
    <div class="card">
      <div class="grid grid-2">
        <PlayerPicker :label="t('predict.playerA')" v-model="a" />
        <PlayerPicker :label="t('predict.playerB')" v-model="b" />
      </div>
      <div style="margin-top:12px">
        <label class="muted">{{ t('predict.context') }}</label>
        <input class="input" v-model="ctx" :placeholder="t('predict.contextPh')" />
        <span class="muted" style="font-size:12px; margin-left:8px">{{ t('predict.contextHint') }}</span>
      </div>
      <div class="row" style="margin-top:12px; align-items:center; gap:10px">
        <button class="btn" :disabled="loading || !a || !b || same" @click="run">
          {{ loading ? t('predict.predicting') : t('predict.run') }}
        </button>
        <button class="btn-ghost" v-if="a && b && !same" @click="swap">{{ t('predict.swap') }}</button>
        <span v-if="same" class="muted">{{ t('predict.same') }}</span>
      </div>
      <div class="row wrap" style="margin-top:10px; gap:6px; align-items:center">
        <span class="muted" style="font-size:12px">{{ t('predict.quick') }}</span>
        <button v-for="q in QUICK" :key="q.a + q.b" class="btn-ghost"
                @click="loadQuick(q)">{{ q.label }}</button>
      </div>
    </div>

    <div v-if="result" class="grid grid-2" style="margin-top:16px; align-items:start">
      <div class="card">
        <h3>{{ t('predict.winRate') }}</h3>
        <Chart :option="ringOption" :height="260" />
        <div class="row wrap" style="gap:8px; margin-top:10px; align-items:center">
          <span class="pill pill-gold">{{ t('predict.model') }}: {{ result.model }}</span>
          <span v-if="fmt" class="pill pill-teal">{{ fmtTxt }}</span>
        </div>
        <p class="muted" style="font-size:12px; margin-top:8px">{{ t('predict.basisHint') }}</p>
      </div>
      <div class="card">
        <h3>{{ t('predict.verdict') }}</h3>
        <div class="verdict">
          <div class="v-side" :class="{ win: winA >= 50 }">
            <b>{{ nameOf(a) || 'A' }}</b>
            <span class="v-pct" :style="{ color: 'var(--gold)' }">{{ result.win_rate_a }}%</span>
          </div>
          <div class="v-mid">VS</div>
          <div class="v-side" :class="{ win: winB >= 50 }">
            <b>{{ nameOf(b) || 'B' }}</b>
            <span class="v-pct" :style="{ color: 'var(--teal)' }">{{ result.win_rate_b }}%</span>
          </div>
        </div>
        <p class="muted" style="font-size:12px; margin-top:12px">{{ t('predict.verdictHint') }}</p>
        <router-link v-if="a && b" class="muted" style="font-size:13px"
                     :to="`/h2h?a=${a.playerId}&b=${b.playerId}`">{{ t('predict.fullH2H') }}</router-link>
      </div>
    </div>

    <div v-if="result" style="margin-top:16px">
      <PredictExplain :result="result" />
    </div>

    <div v-if="error" class="card" style="margin-top:16px">
      <span class="pill pill-red">{{ error }}</span>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { ai } from '../api'
import Chart from '../components/Chart.vue'
import PlayerPicker from '../components/PlayerPicker.vue'
import PredictExplain from '../components/PredictExplain.vue'
import { t, locale } from '../utils/i18n'

// 快捷对阵：label 用于展示，a/b 是后端检索用的英文名
const QUICK = [
  { label: "奥沙利文 vs 希金斯", a: "Ronnie O'Sullivan", b: 'John Higgins' },
  { label: "奥沙利文 vs 塞尔比", a: "Ronnie O'Sullivan", b: 'Mark Selby' },
  { label: "特鲁姆普 vs 塞尔比", a: 'Judd Trump', b: 'Mark Selby' },
  { label: "赵心童 vs 特鲁姆普", a: 'Zhao Xintong', b: 'Judd Trump' },
]

const a = ref(null)
const b = ref(null)
const ctx = ref('')
const loading = ref(false)
const result = ref(null)
const error = ref('')

const same = computed(() =>
  a.value && b.value && a.value.playerId === b.value.playerId)

const winA = computed(() => Number(result.value?.win_rate_a || 0))
const winB = computed(() => Number(result.value?.win_rate_b || 0))

const fmt = computed(() => result.value?.format)
const fmtTxt = computed(() => {
  const f = fmt.value
  if (!f || !f.kind) return ''
  const map = { short: '短局制', mid: '中局制', long: '长局制', unknown: '局制未定' }
  const kind = map[f.kind] || f.kind
  return f.bestOf ? `${kind} · best of ${f.bestOf}` : kind
})

/** 后端按姓名匹配球员，优先传中文名 */
const nameOf = (p) => p ? (locale.value === 'zh' && p.nameCn ? p.nameCn : p.nameEn) : ''

const ringOption = computed(() => ({
  backgroundColor: 'transparent',
  tooltip: { trigger: 'item' },
  legend: { bottom: 0, textStyle: { color: '#8aa0b3' } },
  series: [{
    type: 'pie', radius: ['55%', '75%'], center: ['50%', '45%'],
    label: { color: '#e6edf3', formatter: '{b}\n{d}%' },
    data: [
      { name: nameOf(a.value) || 'A', value: winA.value, itemStyle: { color: '#d4af37' } },
      { name: nameOf(b.value) || 'B', value: winB.value, itemStyle: { color: '#2fa4a4' } },
    ],
  }],
}))

async function run() {
  if (!a.value || !b.value || same.value) return
  loading.value = true; error.value = ''; result.value = null
  try {
    const r = await ai.predict({
      player_a: nameOf(a.value),
      player_b: nameOf(b.value),
      event_context: ctx.value,
      lang: locale.value,
    })
    if (r && r.win_rate_a != null) result.value = r
    else error.value = t('predict.fail')
  } catch (e) {
    error.value = t('predict.connErr')
  } finally { loading.value = false }
}

function swap() {
  const t2 = a.value; a.value = b.value; b.value = t2
  if (result.value) run()
}

async function findByName(name) {
  try {
    const { data: r } = await (await import('../api')).api.listPlayers(name)
    return (r?.data || [])[0] || null
  } catch (e) { return null }
}

async function loadQuick(q) {
  const apiMod = await import('../api')
  const [x, y] = await Promise.all([
    apiMod.api.listPlayers(q.a).then(r => (r.data?.data || [])[0] || null),
    apiMod.api.listPlayers(q.b).then(r => (r.data?.data || [])[0] || null),
  ])
  if (x) a.value = x
  if (y) b.value = y
  if (x && y) run()
}

onMounted(async () => {
  // 默认给一组经典对阵，而不是球员列表的头两个
  await loadQuick(QUICK[0])
})
</script>

<style scoped>
.pill { display: inline-block; padding: 3px 10px; border-radius: 20px; font-size: 12px; }
.pill-gold { background: rgba(212,175,55,.15); color: var(--gold); }
.pill-teal { background: rgba(47,164,164,.15); color: var(--teal); }
.pill-red { background: #fdecea; color: #c0392b; }
.verdict { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 8px; }
.v-side { flex: 1; text-align: center; padding: 14px 8px; border-radius: 12px; border: 1px solid var(--border); background: var(--panel-2); }
.v-side.win { border-color: var(--gold); }
.v-side b { display: block; font-size: 14px; margin-bottom: 6px; }
.v-pct { font-size: 30px; font-weight: 800; }
.v-mid { color: var(--muted); font-size: 12px; font-weight: 700; }
</style>
