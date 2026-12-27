<template>
  <div ref="el" :style="{ width: '100%', height: height + 'px' }"></div>
</template>

<script setup>
import { ref, onMounted, watch, onBeforeUnmount } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  option: Object,
  height: { type: Number, default: 320 },
  // 点击图元回调（用于「点名字/点柱子跳转详情页」）
  onClick: { type: Function, default: null },
})
const el = ref(null)
let chart = null

function resize() { chart && chart.resize() }

onMounted(() => {
  chart = echarts.init(el.value)
  chart.setOption(props.option || {})
  if (props.onClick) {
    chart.on('click', (params) => props.onClick(params))
    chart.getZr().on('click', () => {})  // 保证空白处也能正常交互
  }
  window.addEventListener('resize', resize)
})

watch(() => props.option, (o) => { if (chart && o) chart.setOption(o, true) }, { deep: true })

onBeforeUnmount(() => {
  window.removeEventListener('resize', resize)
  chart && chart.dispose()
})
</script>
