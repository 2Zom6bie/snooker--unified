<template>
  <div class="mt-node">
    <div class="mt-row">
      <span class="tag">{{ node.round }}</span>
      <span :class="{ win: node.winnerName === node.player1Name }">{{ node.player1Name }}</span>
      <span class="muted"> {{ node.score }} </span>
      <span :class="{ win: node.winnerName === node.player2Name }">{{ node.player2Name }}</span>
      <span class="pill pill-green">胜: {{ node.winnerName }}</span>
      <span class="muted" v-if="node.date">{{ node.date }}</span>
    </div>
    <div v-if="node.children && node.children.length" class="mt-children">
      <MatchTree v-for="c in node.children" :key="c.matchId" :node="c" />
    </div>
  </div>
</template>

<script setup>
import MatchTree from './MatchTree.vue'
defineProps({ node: Object })
</script>

<style scoped>
.mt-node { margin-left: 16px; border-left: 1px solid #2c4253; padding-left: 12px; }
.mt-row { padding: 6px 0; }
.win { color: var(--accent); font-weight: 700; }
</style>
