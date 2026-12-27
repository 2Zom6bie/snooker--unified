<template>
  <nav class="chart-nav">
    <router-link v-for="c in items" :key="c.to" :to="c.to">{{ c.label }}</router-link>
  </nav>
</template>

<script setup>
// 四种统计图各自独立成页，这里提供页面间快速切换
const items = [
  { to: '/charts/titles', label: '冠军排行榜' },
  { to: '/charts/world-no1', label: '世界第一变迁' },
  { to: '/charts/triple-crown', label: '三大赛冠军分布' },
  { to: '/charts/nationality', label: '球员地域分布' },
  { to: '/charts/prize-trend', label: '奖金趋势' },
]
</script>
