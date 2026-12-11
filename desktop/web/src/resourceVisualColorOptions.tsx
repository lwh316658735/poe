import {useState} from 'react'
import type {ProfileControls} from './resourceOptimizationSettings'
import {modGroups, type ModGroup} from './resourceVisualModel'
import {searchResourceMods, type ResourceMod} from './resourceVisualModCatalog'
import {OptimizationGroup} from './resourceVisualOptions'

const pageLength = 20
const groups = Object.entries(modGroups) as [ModGroup, string][]

function ModChoice({mod, group, change}: {mod: ResourceMod; group?: ModGroup; change: (group: ModGroup | '') => void}) {
  return <label className="resource-mod-choice">
    <span className="resource-mod-description" title={`${mod.english}\n${mod.id}`}>
      <span>{mod.label}</span>
      <span className="subtle">{mod.category}</span>
    </span>
    <select value={group ?? ''} onChange={event => change(event.target.value as ModGroup | '')}>
      <option value="">不着色</option>
      {groups.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
    </select>
  </label>
}

export function ColorOptions({profile, update, toggle}: ProfileControls) {
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)
  const result = searchResourceMods(search)
  const pageCount = Math.ceil(result.length / pageLength)
  function setGroup(id: string, group: ModGroup | '') {
    const mods = {...profile.mods}
    if (group) mods[id] = group
    else delete mods[id]
    update({mods})
  }
  return <OptimizationGroup title="地图词缀着色">
    <label><input type="checkbox" checked={profile.enabled.includes('colorMods')} onChange={() => toggle('colorMods')}/>按词缀分组着色</label>
    {profile.enabled.includes('colorMods') && <div className="resource-optimization-options">
      <div className="toolbar resource-mod-colors">{groups.map(([id, label]) => <label key={id}>
        {label} <input type="color" value={profile.colors[id]}
          onChange={event => update({colors:{...profile.colors, [id]:event.target.value}})}/>
      </label>)}</div>
      <div className="resource-mod-search">
        <input type="search" value={search} placeholder="搜索词缀文本、分类或 ID" aria-label="搜索词缀"
          onChange={event => { setSearch(event.target.value); setPage(0) }}/>
        <span className="muted">已选 {Object.keys(profile.mods).length} 条</span>
      </div>
      {!result.length && <p className="muted" role="status">没有匹配的词缀。</p>}
      {result.length > 0 && <div className="resource-mod-results">
        {result.slice(page * pageLength, (page + 1) * pageLength).map(mod => <ModChoice key={mod.id} mod={mod}
          group={profile.mods[mod.id]} change={group => setGroup(mod.id, group)}/>)}
      </div>}
      {pageCount > 1 && <div className="toolbar" aria-label="词缀分页">
        <button type="button" disabled={!page} onClick={() => setPage(page - 1)}>上一页</button>
        <span className="muted">第 {page + 1} / {pageCount} 页</span>
        <button type="button" disabled={page + 1 >= pageCount} onClick={() => setPage(page + 1)}>下一页</button>
      </div>}
    </div>}
  </OptimizationGroup>
}
