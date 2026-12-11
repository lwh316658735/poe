import patchData from './poeReduxPatchData.json' with {type:'json'}
import chineseLabels from './resourceVisualModLabels.zh-CN.json' with {type:'json'}

const labels: Readonly<Record<string, string>> = chineseLabels
const categories: Readonly<Record<string, string>> = {
  Monsters:'怪物', Players:'玩家', Area:'区域', Rewards:'奖励', Strongbox:'保险箱', Expedition:'探险', Altar:'祭坛',
}

const entries = patchData.mods.poe1.map(([id, english, categoryId]) => ({
  id, english, categoryId, label:labels[id] ?? english, category:categories[categoryId] ?? categoryId,
}))

export type ResourceMod = typeof entries[number]

export function searchResourceMods(search: string) {
  const query = search.trim().toLowerCase()
  if (!query) return entries
  return entries.filter(({id, english, categoryId, label, category}) =>
    [id, english, categoryId, label, category].some(value => value.toLowerCase().includes(query)))
}
