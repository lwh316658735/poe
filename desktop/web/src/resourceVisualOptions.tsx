import {useEffect, useId, useMemo, useState, type ReactNode} from 'react'
import type {ProfileControls} from './resourceOptimizationSettings'
import {datIdRows} from './resourceDatTable'
import {useResourceFile} from './useResourceFile'
import {iconObjects, rarityIcons, visualKeep, visualSwitches} from './resourceVisualModel'

export function OptimizationGroup({title, children}: {title: string; children: ReactNode}) {
  const heading = useId()
  return <section className="resource-optimization-group" aria-labelledby={heading}>
    <h3 id={heading}>{title}</h3>
    {children}
  </section>
}

export function OptimizationRange({label, text, value, min, max, step, disabled, onChange}: {
  label: string; text: string; value: number; min: number; max: number; step: number; disabled?: boolean
  onChange: (value: number) => void
}) {
  return <label className="resource-optimization-range">
    <span className="resource-optimization-range-name">{label}</span>
    <input type="range" min={min} max={max} step={step} value={value} disabled={disabled}
      aria-valuetext={text} onChange={event => onChange(event.target.valueAsNumber)}/>
    <span className="resource-optimization-value" aria-hidden="true">{text}</span>
  </label>
}

export function MinimapOptions({profile, update, toggle}: ProfileControls) {
  const on = profile.enabled.includes('minimap')
  const set = (values: Partial<typeof profile.minimap>) => update({minimap:{...profile.minimap, ...values}})
  const ranges = {reveal:'未探索区域可见度', floorOpacity:'地面不透明度', edgeOpacity:'边缘不透明度'} as const
  const range = (key: keyof typeof ranges) => <OptimizationRange label={ranges[key]}
    text={`${Math.round(profile.minimap[key] * 100)}%`} min={0} max={1} step={0.01}
    value={profile.minimap[key]} onChange={value => set({[key]:value})}/>
  return <OptimizationGroup title="小地图">
    <label><input type="checkbox" checked={on} onChange={() => toggle('minimap')}/>显示未探索区域</label>
    {on && <div className="resource-optimization-options resource-optimization-inset">
      <div className="resource-minimap-reveal">{range('reveal')}</div>
      <div className="resource-optimization-pair">
        <div className="resource-minimap-surface">
          <label>地面颜色 <input type="color" value={profile.minimap.floor} onChange={event => set({floor:event.target.value})}/></label>
          {range('floorOpacity')}
        </div>
        <div className="resource-minimap-surface">
          <label>边缘颜色 <input type="color" value={profile.minimap.edge} onChange={event => set({edge:event.target.value})}/></label>
          {range('edgeOpacity')}
        </div>
      </div>
    </div>}
  </OptimizationGroup>
}

export function EffectsOptions({profile, update, toggle}: ProfileControls) {
  return <OptimizationGroup title="精简特效">
    {(['particles', 'effects', 'mtx'] as const).map(key => <div key={key} className="resource-effect-entry">
      <label><input type="checkbox" checked={profile.enabled.includes(key)} onChange={() => toggle(key)}/>{visualSwitches[key]}</label>
      {profile.enabled.includes(key) && <details className="resource-optimization-inset">
        <summary>保留资源路径</summary>
        <label className="resource-optimization-control">每行一个保留前缀
          <textarea defaultValue={(profile.kept[key] ?? visualKeep[key]).join('\n')} rows={7} spellCheck={false}
            onChange={event => update({kept:{...profile.kept, [key]:event.target.value.split(/\r?\n/)
              .map(line => line.trim().toLowerCase().replaceAll('\\', '/')).filter(line => line.startsWith('metadata/'))}})}/>
        </label>
      </details>}
    </div>)}
  </OptimizationGroup>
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
  return <div className="resource-optimization-options resource-optimization-inset">
    <div className="resource-optimization-pair">
      <label className="resource-optimization-control">目标 <select value={target} onChange={event => setTarget(event.target.value)}>
        {selections.map(([key, label]) => <option key={key} value={key}>{label}{profile.icons[key] ? ' ✓' : ''}</option>)}
      </select></label>
      <label className="resource-optimization-control">图标 <select title={profile.icons[target]} value={profile.icons[target] ?? ''}
        onChange={event => {
          const icons = {...profile.icons}
          if (event.target.value) icons[target] = event.target.value
          else delete icons[target]
          update({icons})
        }}>
        <option value="">使用游戏原样</option>
        {catalog.map(({id,index}) => <option key={index} value={id}>{id}</option>)}
      </select></label>
    </div>
    <p className="muted">已设置 {Object.keys(profile.icons).length} 个目标。</p>
  </div>
}

export function IconOptions(props: IconProps) {
  const on = props.profile.enabled.includes('monsterIcons')
  return <OptimizationGroup title="怪物小地图图标">
    <label><input type="checkbox" checked={on} onChange={() => props.toggle('monsterIcons')}/>自定义怪物和目标图标</label>
    {on && <IconPicker {...props}/>}
  </OptimizationGroup>
}
