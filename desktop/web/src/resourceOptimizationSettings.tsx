import {useEffect, useRef, useState} from 'react'
import {applyVisual, readOptimizationStatus, restoreOptimization, type OptimizationStatus} from './resourceOptimizationClient'
import {defaultCameraZoom, maximumCameraZoom, minimumCameraZoom, validCameraZoom} from './resourceCameraModel'
import type {ResourceIndexResponse} from './resourceIndexWorker'
import {defaultVisualProfile, visualSwitches, type VisualProfile, type VisualSwitch} from './resourceVisualModel'
import {ColorOptions, EffectsOptions, IconOptions, MinimapOptions} from './resourceVisualOptions'

type Action = 'status' | 'apply' | 'restore'
const environment = ['fog', 'screenspace_fog', 'area', 'effect_spawner', 'post_processing', 'rain_intensity', 'clouds_intensity'] as const
const lighting = ['directional_light', 'player_light', 'environment_mapping', 'global_illumination', 'shadows'] as const
const filters = ['vignette', 'depth_of_field', 'desaturation', 'delirium'] as const

function statusText(status: OptimizationStatus) {
  if (status.state === 'changed') return '游戏资源索引已变化。请用启动器验证或修复游戏文件。原索引备份已保留。'
  if (status.state === 'damaged') return '优化资源包缺失或已变化，可以一键还原原始索引。'
  if (status.state === 'applied') return `已优化 ${status.files.toLocaleString('zh-CN')} 个游戏资源。`
  return '使用原始游戏资源。'
}

export type ProfileControls = {profile: VisualProfile; update: (changes: Partial<VisualProfile>) => void; toggle: (key: VisualSwitch) => void}

function Switches({title, keys, profile, toggle}: {title: string; keys: readonly VisualSwitch[]} & ProfileControls) {
  return <fieldset className="sheet resource-optimization-group">
    <legend>{title}</legend>
    {keys.map(key => <label key={key}><input type="checkbox" checked={profile.enabled.includes(key)}
      onChange={() => toggle(key)}/>{visualSwitches[key]}</label>)}
  </fieldset>
}

export function ResourceOptimizationSettings({indexId, worker, busy, changed}: {
  indexId: string; worker: Worker; busy: (value: boolean) => void; changed: (message?: string) => void
}) {
  const [profile, setProfile] = useState(defaultVisualProfile)
  const [status, setStatus] = useState<OptimizationStatus>()
  const [working, setWorking] = useState('')
  const [supported, setSupported] = useState<boolean>()
  const [zoom, setZoom] = useState(defaultCameraZoom)
  const [error, setError] = useState('')
  const pending = useRef<AbortController>(undefined)
  const tenths = Math.round(Number(zoom) * 10)
  const valid = !profile.camera || validCameraZoom(tenths) && Number(zoom) === tenths / 10

  function run(action: Action) {
    if (pending.current) return
    const controller = new AbortController()
    pending.current = controller
    const {signal} = controller
    const progress = (message: string) => { if (!signal.aborted) setWorking(message) }
    progress({status:'正在读取优化状态…', apply:'正在分析游戏资源…', restore:'正在还原全部优化…'}[action])
    busy(true)
    setError('')
    void perform(action, signal, progress).finally(() => {
      if (pending.current !== controller) return
      controller.abort()
      pending.current = undefined
      setWorking('')
      busy(false)
    })
  }

  async function perform(action: Action, signal: AbortSignal, progress: (message: string) => void) {
    try {
      if (action === 'status') {
        const current = await readOptimizationStatus(indexId, signal)
        if (signal.aborted) return
        setStatus(current)
        setProfile(previous => current.profile ? {...current.profile, iconRows:previous.iconRows}
          : {...defaultVisualProfile(), camera:current.zoom})
        setZoom(current.zoom ? (current.zoom / 10).toFixed(1) : defaultCameraZoom)
        return
      }
      if (action === 'apply') {
        const result = await applyVisual(indexId, signal, {...profile, camera:profile.camera ? tenths : 0}, progress)
        if (!signal.aborted) setStatus(result.status)
        if (!signal.aborted) changed(result.skipped.length ? `当前版本没有匹配的内容，已略过 ${result.skipped.join('、')}。` : undefined)
      } else {
        const restored = await restoreOptimization(indexId, signal)
        if (!signal.aborted) { setStatus(restored); setProfile(defaultVisualProfile()); setZoom(defaultCameraZoom) }
        if (!signal.aborted) changed('已还原全部优化。')
      }
    } catch (value) {
      if (!signal.aborted) setError(value instanceof Error ? value.message : String(value))
    }
  }

  useEffect(() => {
    function receive({data}: MessageEvent<ResourceIndexResponse>) {
      if (data.kind === 'gameEdition') setSupported(data.supportsOptimization)
    }
    worker.addEventListener('message', receive)
    worker.postMessage({kind:'gameEdition'})
    run('status')
    return () => {
      worker.removeEventListener('message', receive)
      pending.current?.abort()
      pending.current = undefined
      busy(false)
    }
  }, [indexId, worker])

  const controls: ProfileControls = {profile, update:changes => setProfile(prev => ({...prev, ...changes})),
    toggle:key => setProfile(prev => ({...prev, enabled:prev.enabled.includes(key)
      ? prev.enabled.filter(value => value !== key) : [...prev.enabled, key]}))}
  return <section className="stack" aria-label="优化设置">
    <div className="sheet stack resource-camera">
      <div className="toolbar">
        <button type="button" className="primary" disabled={supported !== true || !!working || !valid || !status || status.state === 'changed' ||
          (!profile.camera && !profile.enabled.length)} onClick={() => run('apply')}>应用所选优化</button>
        <button type="button" disabled={!!working || (status?.state !== 'applied' && status?.state !== 'damaged')}
          onClick={() => run('restore')}>一键还原</button>
        <button type="button" className="quiet" disabled={!!working} onClick={() => run('status')}>刷新状态</button>
      </div>
      <p className="muted" role="status">{working || (status && statusText(status))}</p>
      <p className="muted">应用或还原前请完全退出游戏和启动器。</p>
      {supported === false && <p className="muted">本版优化适用于《流放之路 1》。</p>}
      {error && <p className="error" role="alert">{error}</p>}
    </div>
    <fieldset disabled={supported !== true || !!working} className="resource-optimization-grid">
      <fieldset className="sheet resource-optimization-group">
        <legend>镜头距离</legend>
        <label><input type="checkbox" checked={!!profile.camera} onChange={() => controls.update({camera:profile.camera ? 0 : 24})}/>设置初始镜头距离</label>
        {profile.camera !== 0 && <label>倍率 <input type="number" value={zoom} min={minimumCameraZoom / 10} max={maximumCameraZoom / 10}
          step={0.1} aria-invalid={!valid} onChange={event => setZoom(event.target.value)}/></label>}
        {!valid && <p className="error">请输入 1.2–10.0，最多一位小数。</p>}
      </fieldset>
      <MinimapOptions {...controls}/>
      <ColorOptions {...controls}/>
      <IconOptions {...controls} worker={worker} indexId={indexId}/>
      <Switches title="怪物显示" keys={['lifeBars','corpses']} {...controls}/>
      <Switches title="关闭天气与环境层" keys={environment} {...controls}/>
      <Switches title="关闭光照与阴影" keys={lighting} {...controls}/>
      <Switches title="关闭全屏滤镜与谵妄特效" keys={filters} {...controls}/>
      <EffectsOptions {...controls}/>
    </fieldset>
  </section>
}
