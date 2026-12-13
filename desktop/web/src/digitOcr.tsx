import {useEffect, useState} from 'react'
import {invoke, subscribe} from './bridge'
import {CoordinateCaptureButton, type CaptureRect} from './coordinateCapture'
import {Field, Modal} from './forms'
import {FlaskFields, SamplingInterval, type FlaskFieldsProps} from './flaskFields'
import {str, type Game, type OcrReading, type OcrState} from './model'
import './digitOcr.css'

type Region = Omit<CaptureRect, 'resolution'> & {calibrated: boolean}
type Profile = {regions: (Region | null)[]; missing: string}
type Command = (method: string, params?: object) => Promise<void>
type PageProps = Omit<FlaskFieldsProps, 'disabled'> & {
  game: Game; initial: OcrState; settingsVersion: number; shortcutsAvailable: boolean; report: (error: unknown) => void
}

const symbols = '0123456789，'
const regions = [{kind:'life', name:'生命'}, {kind:'mana', name:'魔力'}] as const
const warningMs = 5000
const grouped = new Intl.NumberFormat('en-US')
const clock = new Intl.DateTimeFormat('zh-CN', {hour12:false, timeStyle:'medium'})

function readingText(reading?: OcrReading | null) {
  if (reading?.value == null) return '—'
  if (reading.maximum == null) return String(reading.value)
  return grouped.format(reading.value) + '/' + grouped.format(reading.maximum)
}

function percentText(reading?: OcrReading | null) {
  return reading?.percent == null ? '—' : Number(reading.percent.toFixed(1)) + '%'
}

function actionText(reading: OcrReading) {
  if (reading.value == null) return reading.status
  const triggered = reading.action === '已发送' || reading.action === '冷却中'
  if (reading.cooldownMs && (triggered || reading.action === '正常')) {
    return reading.key + ' 键冷却 ' + (Math.ceil(reading.cooldownMs / 100) / 10).toFixed(1) + ' 秒'
  }
  return triggered ? '等待采样' : reading.action
}

function useFreshReadings(state: OcrState): OcrState {
  const [, tick] = useState(0)
  const elapsed = Math.max(0, Date.now() - state.timestamp)
  const remaining = (state.expiryMs ?? 500) - elapsed
  const cooling = state.readings.some(reading => reading && reading.cooldownMs > elapsed)
  useEffect(() => {
    if (!state.readings.length || remaining <= 0) return
    const timer = window.setTimeout(() => tick(value => value + 1), cooling ? Math.min(100, remaining) : remaining)
    return () => window.clearTimeout(timer)
  }, [state, remaining, cooling])
  if (!state.readings.length) return state
  if (remaining <= 0) {
    return {...state, readings: [], message: '读数已过期，等待更新'}
  }
  return {...state, readings: state.readings.map(reading => reading &&
    {...reading, cooldownMs: Math.max(0, reading.cooldownMs - elapsed)})}
}

export function OcrPanel({state}: {state: OcrState}) {
  const current = useFreshReadings(state)
  const [dismissed, setDismissed] = useState(0)
  useEffect(() => {
    if (!state.startFailed) return
    const timer = window.setTimeout(() => setDismissed(state.timestamp), warningMs)
    return () => window.clearTimeout(timer)
  }, [state])
  if (current.mode === 'idle' && (!current.startFailed || dismissed === current.timestamp ||
    Date.now() - current.timestamp >= warningMs)) return null
  return <div className="ocr-panel">
    {current.readings.length ? current.readings.map((reading, i) => reading &&
      <div className={regions[i].kind} key={i}>
        <strong>{regions[i].name} {readingText(reading)}</strong>
        <div className="muted">{reading.percent != null && percentText(reading) + ' · '}{actionText(reading)}</div>
      </div>
    ) : <span className="muted">{current.message}</span>}
  </div>
}

function Reading({reading, region, name}: {reading?: OcrReading | null; region?: Region | null; name: string}) {
  const status = reading?.status ?? (region?.calibrated ? '已校准' : '自动识别')
  return <div className="ocr-reading">
    <div className="section-heading">
      <span className="muted">{region ? status : '尚未框选'}</span>
      {reading?.value != null && <span>{actionText(reading)}</span>}
    </div>
    <div className="section-heading">
      <output>{readingText(reading)}</output>
      <strong>{percentText(reading)}</strong>
    </div>
    <progress aria-label={name + '比例'} aria-valuetext={percentText(reading)} value={reading?.percent ?? 0} max={100}/>
    <div className="section-heading muted">
      <span>原文　{reading?.raw || '—'}</span>
      <span>匹配　{reading?.score == null ? '—' : (reading.score * 100).toFixed(1) + '%'}</span>
    </div>
    {reading?.lastSentAt != null && reading.action !== '仅监测' &&
      <p className="muted">上次发送　键 {reading.key} · {clock.format(reading.lastSentAt)}</p>}
  </div>
}

function RegionCard({index, region, reading, resolution, disabled, command, fields}: {
  index: number; region?: Region | null; reading?: OcrReading | null; resolution?: string; disabled: boolean
  command: Command; fields: FlaskFieldsProps
}) {
  const [label, setLabel] = useState('')
  const {kind, name} = regions[index]
  function saveRect({x, y, width, height, resolution}: CaptureRect) {
    setLabel('')
    void command('ocr.region', {index, x, y, width, height, resolution})
  }
  return <section className={'sheet control stack ocr-region ' + kind}>
    <div className="section-heading">
      <div><h3>{name}识别区域</h3>{region &&
        <p className="muted subtle">X {region.x} · Y {region.y} · {region.width} × {region.height}</p>}</div>
      <CoordinateCaptureButton rectangle expectedResolution={resolution} onCapture={saveRect}
        disabled={disabled} label={region ? '重新框选' : '框选区域'}/>
    </div>
    <Reading reading={reading} region={region} name={name}/>
    <FlaskFields kind={kind} {...fields}/>
    {region && <details className="ocr-options">
      <summary>识别不准时手动校准（可选）</summary>
      <p className="muted">填写框内的完整原文，点击校准后在 20 秒内切回游戏，保持数字不变。</p>
      <form className="ocr-calibrate" onSubmit={event => {
        event.preventDefault()
        if (label.trim() && !disabled) void command('ocr.calibrate', {index, label:label.trim()})
      }}>
        <Field label="游戏中的数字（支持半角和全角逗号）">
          <input value={label} onChange={event => setLabel(event.target.value)} disabled={disabled}
            maxLength={27} autoComplete="off" spellCheck={false} placeholder="例如 746/2,407 或 746"/>
        </Field>
        <button type="submit" disabled={disabled || !label.trim()}>校准{name}</button>
      </form>
    </details>}
  </section>
}

function Templates({profile, disabled, command}: {profile: Profile; disabled: boolean; command: Command}) {
  const [reset, setReset] = useState(false)
  const learned = [...symbols].filter(symbol => !profile.missing.includes(symbol))
  if (!learned.length) return null
  return <section className="sheet control stack">
    <div className="section-heading">
      <p className="muted">手动校准过 {learned.map(symbol => symbol === '，' ? '逗号' : symbol).join('、')}。其余字符自动识别。</p>
      <button className="quiet danger" disabled={disabled}
        onClick={() => setReset(true)}>重置校准</button>
    </div>
    {reset && <Modal title="重置当前分辨率的校准" close={() => setReset(false)}>
      <p>将清除两个区域的文字颜色和共享字形，保留框选位置。其他分辨率不受影响。</p>
      <div className="actions"><button onClick={() => setReset(false)}>取消</button>
        <button className="danger" onClick={() => {setReset(false); void command('ocr.reset')}}>重置校准</button></div>
    </Modal>}
  </section>
}

function useOcrState(initial: OcrState, report: PageProps['report']) {
  const [state, setState] = useState(initial)
  useEffect(() => {
    let waiting = true
    const unsubscribe = subscribe(event => {
      if (event.event !== 'ocr.state') return
      waiting = false
      setState(event.data as OcrState)
    })
    void invoke<OcrState>('ocr.state').then(value => {if (waiting) setState(value)}).catch(report)
    return () => { waiting = false; unsubscribe() }
  }, [report])
  return useFreshReadings(state)
}

function useProfile(resolution: string | undefined, settingsVersion: number) {
  const [loaded, setLoaded] = useState<Profile & {resolution: string}>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    let valid = true
    setError('')
    if (resolution) void invoke<Profile>('ocr.profile', {resolution}).then(value => {
      if (valid) setLoaded({...value, resolution})
    }).catch(error => { if (valid) setError(error instanceof Error ? error.message : String(error)) })
    return () => { valid = false }
  }, [resolution, settingsVersion])
  async function command(method: string, params: object = {}) {
    setBusy(true)
    setError('')
    try { await invoke(method, {resolution, ...params}) }
    catch (error) { setError(error instanceof Error ? error.message : String(error)) }
    finally { setBusy(false) }
  }
  return {profile: loaded?.resolution === resolution ? loaded : undefined, busy, error, setError, command}
}

export function DigitOcrPage({game, initial, settingsVersion, settings, change, shortcutsAvailable, report}: PageProps) {
  const resolution = game.available ? game.resolution : undefined
  const state = useOcrState(initial, report)
  const {profile, busy, error, setError, command} = useProfile(resolution, settingsVersion)
  const active = state.mode !== 'idle'
  const fields = {settings, change, disabled: busy || active}
  const disabled = fields.disabled || !shortcutsAvailable || !profile
  const shortcut = str(settings.ocr_hotkey).toUpperCase()
  return <div className="stack page-content">
    <div className="section-heading">
      <div><h2>自动药剂</h2><p className="muted">{resolution ?? '未检测到游戏'} · {active ? '停止后可修改设置' : '设置自动保存'}</p></div>
      <div className="toolbar">
        {!shortcutsAvailable ? <span>快捷键监听不可用</span> : shortcut
          ? <span>游戏内启停　<kbd>{shortcut}</kbd></span>
          : <span>请在「应用设置 → 全局快捷键」绑定自动药剂启停键</span>}
        {active && <button className="danger" disabled={busy} onClick={() => void command('ocr.stop')}>
          {state.mode === 'calibrating' ? '取消校准' : '停止自动药剂'}</button>}
      </div>
    </div>
    {error && <div className="section-heading error" role="alert">{error}
      <button className="quiet" onClick={() => setError('')}>关闭</button></div>}
    <div className="section-heading ocr-status">
      <div>
        <strong role="status">{state.message}</strong>
        {state.readings.length > 0 && <time className="muted"> · 更新于 {clock.format(state.timestamp)}</time>}
        <p className="muted">{resolution
          ? '框选完整一行（如 746/2,407），给位数变化留出空间。只框当前值时仅按固定值触发。'
          : '请打开 POE 并保持窗口可见，再框选生命或魔力。'}</p>
        <p className="muted">连续两次满足任一条件就按键，持续偏低时按冷却时间重复。两项留空只监测。</p>
      </div>
      <SamplingInterval {...fields}/>
    </div>
    <div className="control-grid">
      {regions.map(({kind}, index) =>
        <RegionCard key={kind + resolution} index={index} region={profile?.regions[index]} reading={state.readings[index]}
          resolution={resolution} fields={fields} disabled={disabled} command={command}/>)}
    </div>
    {profile && <Templates key={resolution} profile={profile} disabled={disabled} command={command}/>}
  </div>
}
