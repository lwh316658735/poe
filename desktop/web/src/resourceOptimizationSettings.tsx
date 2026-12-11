import {useEffect, useRef, useState} from 'react'
import {applyVisual, readOptimizationStatus, restoreOptimization, type OptimizationStatus} from './resourceOptimizationClient'
import {cameraZoomDraft} from './resourceCameraModel'
import type {ResourceIndexResponse} from './resourceIndexWorker'
import {defaultVisualOptions, type VisualOptions, type VisualSwitch} from './resourceVisualModel'
import {OptimizationPanels, type OptimizationPanel} from './resourceOptimizationPanels'

type Action = 'status' | 'apply' | 'restore'

function statusText(status: OptimizationStatus) {
  if (status.state === 'changed') return '游戏资源索引已变化。请用启动器验证或修复游戏文件。原索引备份已保留。'
  if (status.state === 'damaged') return '优化资源包缺失或已变化，可以一键还原原始索引。'
  if (status.state === 'applied') return `已优化 ${status.files.toLocaleString('zh-CN')} 个游戏资源。`
  return '使用原始游戏资源。'
}

export type ProfileControls = {profile: VisualOptions; update: (changes: Partial<VisualOptions>) => void; toggle: (key: VisualSwitch) => void}
type OptimizationSettingsProps = {
  indexId: string; worker: Worker; busy: (value: boolean) => void; changed: (message?: string) => void
}

function useOptimizationDraft({indexId, worker, busy, changed}: OptimizationSettingsProps) {
  const [profile, setProfile] = useState(defaultVisualOptions)
  const [status, setStatus] = useState<OptimizationStatus>()
  const [working, setWorking] = useState('')
  const [supported, setSupported] = useState<boolean>()
  const [camera, setCamera] = useState(cameraZoomDraft)
  const [error, setError] = useState('')
  const pending = useRef<AbortController>(undefined)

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
        const {camera: _camera, ...options} = current.profile ?? {...defaultVisualOptions(), camera:0}
        setProfile(previous => ({...options, iconRows:previous.iconRows}))
        setCamera(cameraZoomDraft(current.zoom))
        return
      }
      if (action === 'apply') {
        const result = await applyVisual(indexId, signal, {...profile, camera:camera.enabled ? camera.tenths : 0}, progress)
        if (!signal.aborted) setStatus(result.status)
        if (!signal.aborted) changed(result.skipped.length ? `当前版本没有匹配的内容，已略过 ${result.skipped.join('、')}。` : undefined)
      } else {
        const restored = await restoreOptimization(indexId, signal)
        if (signal.aborted) return
        setStatus(restored)
        setProfile(defaultVisualOptions())
        setCamera(cameraZoomDraft())
        changed('已还原全部优化。')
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
  return {camera, setCamera, status, working, supported, error, controls, run}
}

export function ResourceOptimizationSettings(props: OptimizationSettingsProps & {
  panel: OptimizationPanel; selectPanel: (panel: OptimizationPanel) => void
}) {
  const {camera, setCamera, status, working, supported, error, controls, run} = useOptimizationDraft(props)
  return <section className="stack resource-optimization" aria-label="优化设置">
    <div className="resource-optimization-actions">
      <div className="resource-optimization-status">
        <p role="status">{working || (status && statusText(status))}</p>
        <p className="muted">应用或还原前请完全退出游戏和启动器。</p>
        {supported === false && <p className="muted">本版优化适用于《流放之路 1》。</p>}
      </div>
      <div className="toolbar resource-optimization-buttons">
        <button type="button" className="primary" disabled={supported !== true || !!working || !status || status.state === 'changed' ||
          (!camera.enabled && !controls.profile.enabled.length)} onClick={() => run('apply')}>应用所选优化</button>
        <button type="button" disabled={!!working || (status?.state !== 'applied' && status?.state !== 'damaged')}
          onClick={() => run('restore')}>一键还原</button>
        <button type="button" className="quiet" disabled={!!working} onClick={() => run('status')}>刷新状态</button>
      </div>
    </div>
    {error && <p className="error" role="alert">{error}</p>}
    <OptimizationPanels {...controls} camera={camera} updateCamera={setCamera} worker={props.worker} indexId={props.indexId}
      panel={props.panel} selectPanel={props.selectPanel} disabled={supported !== true || !!working}/>
  </section>
}
