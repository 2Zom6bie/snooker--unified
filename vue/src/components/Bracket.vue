<template>
  <div>
    <div class="row wrap" style="align-items:center; gap:8px; margin-bottom:10px">
      <span class="muted" style="font-size:12px">
        共 {{ totalMatches }} 场 · 点击球员可高亮其完整晋级路径
      </span>
      <span v-if="focus" style="flex:1"></span>
      <button v-if="focus" class="btn-ghost" @click="focus = null">清除高亮（{{ focusName }}）</button>
    </div>

    <div class="bracket-scroll">
      <div class="bracket">
        <div v-for="r in rounds" :key="r.name" class="round-col">
          <div class="round-head">{{ roundCn(r.name) }}
            <span class="muted">{{ r.matches.length }} 场</span>
          </div>
          <div class="round-matches">
            <div v-for="m in r.matches" :key="m.matchId"
                 class="match" :class="{ dim: focus && !involves(m) }">
              <div class="side" :class="{ win: m.winnerId === m.player1Id, lose: m.winnerId && m.winnerId !== m.player1Id }">
                <router-link v-if="m.player1Id" :to="`/players/${m.player1Id}`"
                             @click.stop="pick(m.player1Id, m.player1)">
                  {{ cn(m.player1) }}
                </router-link>
                <span v-else class="muted">{{ cn(m.player1) || '—' }}</span>
                <b class="sc">{{ sideScore(m, 1) }}</b>
              </div>
              <div class="side" :class="{ win: m.winnerId === m.player2Id, lose: m.winnerId && m.winnerId !== m.player2Id }">
                <router-link v-if="m.player2Id" :to="`/players/${m.player2Id}`"
                             @click.stop="pick(m.player2Id, m.player2)">
                  {{ cn(m.player2) }}
                </router-link>
                <span v-else class="muted">{{ cn(m.player2) || '—' }}</span>
                <b class="sc">{{ sideScore(m, 2) }}</b>
              </div>
              <div class="mfoot">
                <span v-if="m.bestOf" class="muted">BO{{ m.bestOf }}</span>
                <span v-if="m.date" class="muted">{{ m.date }}</span>
                <button v-if="m.frameScores || m.matchId" class="btn-ghost tiny"
                        @click="toggleFrames(m)">
                  {{ openId === m.matchId ? '收起逐局' : '逐局比分' }}
                </button>
              </div>
              <div v-if="openId === m.matchId" class="frames-box">
                <div v-if="framesLoading" class="muted" style="font-size:11px; padding:4px">加载中…</div>
                <table v-else-if="frameData(m.matchId) && frameData(m.matchId).length" class="frame-table">
                  <thead>
                    <tr>
                      <th class="bk-col">{{ cn(m.player1) }}<br><span class="th-sub">单杆 50+</span></th>
                      <th>得分</th>
                      <th class="fno-col">局</th>
                      <th>得分</th>
                      <th class="bk-col">{{ cn(m.player2) }}<br><span class="th-sub">单杆 50+</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="(f, i) in frameData(m.matchId)" :key="i">
                      <td class="bk-cell"><span v-if="f.p1Breaks" class="bk-chip">{{ f.p1Breaks }}</span><span v-else class="bk-none">—</span></td>
                      <td class="pt-cell" :class="{ win: f.player1Score > f.player2Score }">{{ f.player1Score }}</td>
                      <td class="fno-cell">{{ f.frameNo }}</td>
                      <td class="pt-cell" :class="{ win: f.player2Score > f.player1Score }">{{ f.player2Score }}</td>
                      <td class="bk-cell"><span v-if="f.p2Breaks" class="bk-chip">{{ f.p2Breaks }}</span><span v-else class="bk-none">—</span></td>
                    </tr>
                  </tbody>
                </table>
                <div v-else class="muted" style="font-size:11px; padding:4px">暂无逐局数据</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
    <div v-if="!rounds.length || !totalMatches" class="muted" style="padding:12px">
      该届暂无对阵数据
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { cn } from '../utils/useNameCn'
import { api } from '../api'

const props = defineProps({
  rounds: { type: Array, default: () => [] },
})

const focus = ref(null)
const focusName = ref('')
const openId = ref(null)
const framesLoading = ref(false)
const framesCache = ref({})   // matchId -> 结构化逐局数组

const totalMatches = computed(() =>
  props.rounds.reduce((s, r) => s + r.matches.length, 0))

const ROUND_CN = {
  Final: '决赛', SF: '半决赛', QF: '四分之一决赛',
  R16: '16强', R32: '32强', R64: '64强', R128: '128强',
  R96: '96强', R112: '112强', R144: '144强', R80: '80强',
  R48: '48强', R24: '24强', R160: '160强',
  Qualifying: '资格赛', Group: '小组赛', Unknown: '其他',
}

function roundCn(n) {
  return ROUND_CN[n] || n || '—'
}

function involves(m) {
  return m.player1Id === focus.value || m.player2Id === focus.value
}

function pick(id, name) {
  focus.value = focus.value === id ? null : id
  focusName.value = name || ''
}

/** 从 "10-6" 里取出某一方的局分 */
function sideScore(m, side) {
  if (!m.score) return ''
  const p = String(m.score).split('-')
  return side === 1 ? (p[0] ?? '') : (p[1] ?? '')
}

function frameData(matchId) {
  return framesCache.value[matchId] || null
}

async function toggleFrames(m) {
  const id = m.matchId
  if (openId.value === id) { openId.value = null; return }
  openId.value = id
  if (framesCache.value[id]) return
  if (!id) return
  try {
    framesLoading.value = true
    const resp = await api.matchFrames(id)
    // resp 是 axios response；resp.data 是后端体 {code, message, data:[...]}
    const rows = (resp && resp.data && resp.data.data) || []
    if (Array.isArray(rows) && rows.length) framesCache.value[id] = rows
  } catch (e) {
    // 接口失败则回退到 frameScores 字符串展示
  } finally {
    framesLoading.value = false
  }
}
</script>

<style scoped>
.bracket-scroll { overflow-x: auto; padding-bottom: 6px; }
.bracket { display: flex; gap: 12px; align-items: stretch; min-width: min-content; }
.round-col { min-width: 190px; display: flex; flex-direction: column; }
.round-head {
  font-size: 13px; font-weight: 700; padding: 6px 8px; margin-bottom: 8px;
  border-bottom: 2px solid var(--gold); display: flex; justify-content: space-between; gap: 6px;
  color: var(--wst);
}
.round-matches { display: flex; flex-direction: column; gap: 8px; }
.match {
  border: 1px solid var(--border); border-radius: 8px; padding: 7px 9px;
  background: #fff; font-size: 13px; box-shadow: 0 1px 3px rgba(0,0,0,.04);
}
.match.dim { opacity: 0.32; }
.side { display: flex; justify-content: space-between; gap: 8px; padding: 2px 0; }
.side a { text-decoration: none; color: inherit; }
.side a:hover { color: var(--gold); }
.side.win { font-weight: 700; color: var(--wst); }
.side.lose { opacity: 0.6; }
.sc { font-variant-numeric: tabular-nums; }
.mfoot {
  display: flex; gap: 8px; align-items: center; margin-top: 4px;
  font-size: 11px; border-top: 1px dashed var(--border); padding-top: 4px; color: var(--muted);
}
.tiny { padding: 1px 6px; font-size: 11px; }
.frames-box { margin-top: 6px; }
.frame-table {
  width: 100%; border-collapse: collapse; font-size: 11px;
  font-variant-numeric: tabular-nums; color: var(--text);
}
.frame-table th {
  font-weight: 600; font-size: 10px; color: var(--muted);
  border-bottom: 1px solid var(--border); padding: 3px 4px; text-align: center; line-height: 1.25;
}
.frame-table th.th-sub { display: block; font-weight: 400; font-size: 9px; opacity: .7; }
.frame-table td {
  padding: 2px 4px; text-align: center; border-bottom: 1px solid var(--border);
}
.frame-table td.pt-cell { font-weight: 700; color: var(--wst); }
.frame-table td.pt-cell.win { color: var(--gold); }
.frame-table td.fno-cell { color: var(--muted); }
.bk-col { min-width: 42px; }
.bk-cell { min-width: 42px; }
.bk-chip {
  display: inline-block; font-style: normal; font-size: 10px; font-weight: 700;
  color: #d4af37; background: rgba(212,175,55,.14); border-radius: 3px; padding: 1px 5px;
}
.bk-none { color: var(--muted); opacity: .5; }
</style>
