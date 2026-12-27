<template>
  <div class="picker">
    <label class="muted">{{ label }}</label>
    <div class="sel" v-if="modelValue">
      <div class="row" style="align-items:center; gap:8px">
        <b>{{ cn(modelValue.nameCn || modelValue.nameEn) }}</b>
        <span class="muted" style="font-size:12px"
              v-if="modelValue.nameCn && modelValue.nameEn">{{ modelValue.nameEn }}</span>
        <span style="flex:1"></span>
        <button class="btn-ghost tiny" @click="clear">更换</button>
      </div>
    </div>
    <div v-else>
      <input class="input" v-model="kw" :placeholder="placeholder"
             @input="onInput" @focus="show = true" />
      <div v-if="show && cands.length" class="cands">
        <div v-for="p in cands" :key="p.playerId" class="cand" @click="pick(p)">
          <b>{{ cn(p.nameCn || p.nameEn) }}</b>
          <span class="muted" v-if="p.nameCn && p.nameEn">{{ p.nameEn }}</span>
          <span class="tag" v-if="p.nationality">{{ cnNat(p.nationality) }}</span>
        </div>
      </div>
      <div v-else-if="show && kw && !loading" class="cands muted">无匹配球员</div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { api } from '../api'
import { cn } from '../utils/useNameCn'
import { cnNat } from '../utils/format'

const props = defineProps({
  label: { type: String, default: '球员' },
  modelValue: { type: Object, default: null },
  placeholder: { type: String, default: '输入球员名搜索…' },
})
const emit = defineEmits(['update:modelValue'])

const kw = ref('')
const cands = ref([])
const show = ref(false)
const loading = ref(false)
let timer = null

function onInput() {
  clearTimeout(timer)
  timer = setTimeout(search, 280)
}

async function search() {
  const k = kw.value.trim()
  if (!k) { cands.value = []; return }
  loading.value = true
  try {
    const { data: r } = await api.listPlayers(k)
    cands.value = (r?.data || []).slice(0, 20)
  } catch (e) {
    cands.value = []
  } finally {
    loading.value = false
  }
}

function pick(p) {
  emit('update:modelValue', p)
  show.value = false
  kw.value = ''
}

function clear() {
  emit('update:modelValue', null)
  show.value = true
  kw.value = ''
}

watch(kw, (v) => { if (!v) cands.value = [] })
</script>

<style scoped>
.picker { position: relative; }
.sel {
  border: 1px solid #243845; border-radius: 6px; padding: 7px 10px;
  background: rgba(255, 255, 255, 0.02);
}
.cands {
  position: absolute; z-index: 30; left: 0; right: 0; top: 100%;
  margin-top: 4px; max-height: 260px; overflow-y: auto;
  background: #0f1a22; border: 1px solid #243845; border-radius: 6px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
}
.cand {
  padding: 6px 10px; cursor: pointer; display: flex; gap: 8px;
  align-items: center; font-size: 13px;
}
.cand:hover { background: rgba(212, 175, 55, 0.12); }
.cand .muted { flex: 1; font-size: 12px; }
.tiny { padding: 1px 6px; font-size: 11px; }
</style>
