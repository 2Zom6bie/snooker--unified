import { ref } from 'vue'
import { api } from '../api'

// 全局缓存：英文名 -> 中文名（只需拉取一次球员列表）
const nameMap = ref({})
let loading = null

/** 独立导出的便捷函数：英文名 -> 中文名（映射未加载时回退英文名） */
export function cn(en) {
  return nameMap.value[en] || en
}

export function useNameCn() {
  /**
   * 确保中文名映射已加载；可重复调用，内部只请求一次。
   * @param {Array} [players] 调用方若已持有 /api/players 的结果，可直接传入避免重复请求
   */
  async function ensure(players) {
    if (players && players.length) {
      const m = {}
      for (const p of players) {
        if (p.nameCn) m[p.nameEn] = p.nameCn
      }
      nameMap.value = m
      return
    }
    if (Object.keys(nameMap.value).length) return
    if (!loading) {
      loading = (async () => {
        try {
          // 只拉「有中文名」的球员（约百余人），避免全量 1.4 万条拖慢页面
          const { data: r } = await api.nameMap()
          const m = {}
          for (const p of r.data || []) {
            if (p.nameCn && p.nameEn) m[p.nameEn] = p.nameCn
          }
          nameMap.value = m
        } catch (e) {
          // 映射失败不影响主流程，回退显示英文名
        }
      })()
    }
    return loading
  }

  /** 英文名 -> 中文名（无中文名时回退英文名） */
  function cn(en) {
    return nameMap.value[en] || en
  }

  return { ensure, cn, nameMap }
}
