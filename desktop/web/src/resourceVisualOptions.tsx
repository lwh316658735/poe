import {useEffect, useMemo, useState} from 'react'
import type {ProfileControls} from './resourceOptimizationSettings'
import {datIdRows} from './resourceDatTable'
import {useResourceFile} from './useResourceFile'
import {iconObjects, modCatalog, modGroups, rarityIcons, visualKeep, visualSwitches, type ModGroup} from './resourceVisualModel'

export function MinimapOptions({profile, update, toggle}: ProfileControls) {
  const on = profile.enabled.includes('minimap')
  const set = (values: Partial<typeof profile.minimap>) => update({minimap:{...profile.minimap, ...values}})
  return <fieldset className="sheet resource-optimization-group">
    <legend>小地图</legend>
    <label><input type="checkbox" checked={on} onChange={() => toggle('minimap')}/>{visualSwitches.minimap}</label>
    {on && <div className="resource-optimization-options">
      <label>未探索区域可见度 <input type="range" min="0" max="1" step="0.01" value={profile.minimap.reveal}
        onChange={event => set({reveal:Number(event.target.value)})}/> {Math.round(profile.minimap.reveal * 100)}%</label>
      <label>地面颜色 <input type="color" value={profile.minimap.floor} onChange={event => set({floor:event.target.value})}/></label>
      <label>地面不透明度 <input type="range" min="0" max="1" step="0.01" value={profile.minimap.floorOpacity}
        onChange={event => set({floorOpacity:Number(event.target.value)})}/> {Math.round(profile.minimap.floorOpacity * 100)}%</label>
      <label>边缘颜色 <input type="color" value={profile.minimap.edge} onChange={event => set({edge:event.target.value})}/></label>
      <label>边缘不透明度 <input type="range" min="0" max="1" step="0.01" value={profile.minimap.edgeOpacity}
        onChange={event => set({edgeOpacity:Number(event.target.value)})}/> {Math.round(profile.minimap.edgeOpacity * 100)}%</label>
    </div>}
  </fieldset>
}

export function EffectsOptions({profile, update, toggle}: ProfileControls) {
  return <fieldset className="sheet resource-optimization-group">
    <legend>精简特效</legend>
    {(['particles', 'effects', 'mtx'] as const).map(key => <div key={key} className="stack">
      <label><input type="checkbox" checked={profile.enabled.includes(key)} onChange={() => toggle(key)}/>{visualSwitches[key]}</label>
      {profile.enabled.includes(key) && <details>
        <summary>保留资源路径</summary>
        <label>每行一个保留前缀
          <textarea defaultValue={(profile.kept[key] ?? visualKeep[key]).join('\n')} rows={7}
            onChange={event => update({kept:{...profile.kept, [key]:event.target.value.split(/\r?\n/)
              .map(line => line.trim().toLowerCase().replaceAll('\\', '/')).filter(line => line.startsWith('metadata/'))}})}/>
        </label>
      </details>}
    </div>)}
  </fieldset>
}

export function ColorOptions({profile, update, toggle}: ProfileControls) {
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)
  const query = search.toLowerCase().trim()
  const result = modCatalog.filter(row => row.some(value => value.toLowerCase().includes(query)))
  const pageLength = 20
  return <fieldset className="sheet resource-optimization-group">
    <legend>地图词缀着色</legend>
    <label><input type="checkbox" checked={profile.enabled.includes('colorMods')} onChange={() => toggle('colorMods')}/>按词缀分组着色</label>
    {profile.enabled.includes('colorMods') && <div className="resource-optimization-options">
      <div className="toolbar">{Object.entries(profile.colors).map(([id, color]) => <label key={id}>
        {modGroups[id as ModGroup]} <input type="color" value={color} onChange={event => update({colors:{...profile.colors, [id]:event.target.value}})}/>
      </label>)}</div>
      <input type="search" value={search} placeholder="搜索词缀文本、分类或 ID" aria-label="搜索词缀"
        onChange={event => { setSearch(event.target.value); setPage(0) }}/>
      <p className="muted">已选 {Object.keys(profile.mods).length} 条</p>
      {result.slice(page * pageLength, (page + 1) * pageLength).map(([id, name, category]) => <label className="resource-choice" key={id}>
        <span title={`${category} · ${id}`}>{name}</span>
        <select value={profile.mods[id] ?? ''} onChange={event => {
          const mods = {...profile.mods}
          if (event.target.value) mods[id] = event.target.value as ModGroup
          else delete mods[id]
          update({mods})
        }}>
          <option value="">不着色</option>
          {Object.entries(modGroups).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
      </label>)}
      <div className="toolbar">
        <button type="button" disabled={!page} onClick={() => setPage(page - 1)}>上一页</button>
        <span>{page + 1} / {Math.max(1, Math.ceil(result.length / pageLength))}</span>
        <button type="button" disabled={(page + 1) * pageLength >= result.length} onClick={() => setPage(page + 1)}>下一页</button>
      </div>
    </div>}
  </fieldset>
}

type IconProps = ProfileControls & {worker: Worker; indexId: string}

function IconPicker({profile, update, worker, indexId}: IconProps) {
  const state = useResourceFile(worker, indexId, 'data/minimapicons.datc64')
  const [target, setTarget] = useState('rare')
  const catalog = useMemo(() => {
    if (state.kind !== 'ready') return []
    try { return datIdRows(state.file.bytes).flatMap((id, index) => id && /^[A-Za-z0-9_]{1,100}$/.test(id) ? [{id, index}] : []) }
    catch { return [] }
  }, [state])
  useEffect(() => {
    if (catalog.length) update({iconRows:Object.fromEntries(catalog.map(({id,index}) => [id, index + 1]))})
  }, [catalog])
  const objects = Object.entries(iconObjects)
  const selections = [...Object.entries(rarityIcons), ...objects.map(([key, option]) => [key, option.name])]
  if (!catalog.length) return <p className={state.kind === 'loading' ? 'muted' : 'error'}>
    {state.kind === 'loading' ? '正在读取游戏图标目录…' : '当前客户端的图标目录无法读取。'}
  </p>
  return <div className="resource-optimization-options">
    <label>目标 <select value={target} onChange={event => setTarget(event.target.value)}>
      {selections.map(([key, label]) => <option key={key} value={key}>{label}{profile.icons[key] ? ' ✓' : ''}</option>)}
    </select></label>
    <label>图标 <select value={profile.icons[target] ?? ''} onChange={event => {
      const icons = {...profile.icons}
      if (event.target.value) icons[target] = event.target.value
      else delete icons[target]
      update({icons})
    }}>
      <option value="">使用游戏原样</option>
      {catalog.map(({id,index}) => <option key={index} value={id}>{id}</option>)}
    </select></label>
    <p className="muted">已设置 {Object.keys(profile.icons).length} 个目标。</p>
  </div>
}

export function IconOptions(props: IconProps) {
  const on = props.profile.enabled.includes('monsterIcons')
  return <fieldset className="sheet resource-optimization-group">
    <legend>怪物小地图图标</legend>
    <label><input type="checkbox" checked={on} onChange={() => props.toggle('monsterIcons')}/>自定义怪物和目标图标</label>
    {on && <IconPicker {...props}/>}
  </fieldset>
}
