import {useEffect, useRef, useState} from 'react'
import {invoke, subscribe} from './bridge'
import {str, type Fields} from './model'

const bindings = [
  ['left_hotkey', '左键连点'], ['right_hotkey', '右键连点'], ['task_control_hotkey', '全部定时任务'],
  ['reforge_hotkey', '洗练任务启停'], ['collect_hotkey', '坐标采集'],
] as const

type BindingKey = typeof bindings[number][0]
type Capture = {key: BindingKey; session: string; ready: boolean}
type CaptureResult = {session: string; shortcut: string; error: string}

export function HotkeySettings({settings, change, report}: {
  settings: Fields; change: (key: string, value: unknown) => void; report: (error: unknown) => void;
}) {
  const active = useRef<Capture>(undefined)
  const [capture, setCapture] = useState<Capture>()
  const [feedback, setFeedback] = useState('')

  useEffect(() => {
    const unsubscribe = subscribe(event => {
      if (event.event !== 'shell.hotkeyCapture') return
      const result = event.data as CaptureResult
      const request = active.current
      if (!request || result.session !== request.session) return
      if (result.error) {setFeedback(result.error); return}
      if (result.shortcut) change(request.key, result.shortcut)
      active.current = undefined
      setCapture(undefined)
      setFeedback('')
    })
    return () => {
      unsubscribe()
      const session = active.current?.session
      active.current = undefined
      if (session) void invoke('shell.hotkeyCapture.cancel', {session}).catch(() => undefined)
    }
  }, [change])

  async function begin(key: BindingKey) {
    if (active.current) return
    const request = {key, session: crypto.randomUUID(), ready: false}
    active.current = request
    setCapture(request)
    setFeedback('')
    try {
      await invoke('shell.hotkeyCapture.start', {session: request.session})
      if (active.current === request) setCapture({...request, ready:true})
    } catch (error) {
      if (active.current !== request) return
      active.current = undefined
      setCapture(undefined)
      report(error)
    }
  }

  function cancel() {
    const session = active.current?.session
    if (!session) return
    active.current = undefined
    setCapture(undefined)
    setFeedback('')
    void invoke('shell.hotkeyCapture.cancel', {session}).catch(report)
  }

  const capturePrompt = capture?.ready ? '请按下快捷键' : '正在准备采集…'
  return <section className="sheet control stack">
    <h3>全局快捷键</h3>
    <p className="muted">点击「采集」后按下单键或组合键。Esc 停止所有任务并取消采集。</p>
    {bindings.map(([key, label]) => {
      const recording = capture?.key === key
      const shortcut = str(settings[key])
      const id = 'hotkey-' + key
      return <div key={key} className="field">
        <span><label htmlFor={id}>{label}</label></span>
        <div className="hotkey-controls">
          <input id={id} readOnly value={recording ? '' : shortcut.toUpperCase()}
            placeholder={recording ? capturePrompt : '未设置'}/>
          <button type="button" disabled={Boolean(capture) && !recording}
            aria-label={(recording ? '取消采集' : '采集') + label}
            onClick={recording ? cancel : () => void begin(key)}>{recording ? '取消' : '采集'}</button>
          <button type="button" className="quiet" disabled={!shortcut || Boolean(capture)}
            aria-label={'清空' + label + '快捷键'} onClick={() => change(key, '')}>清空</button>
        </div>
        {recording && feedback && <p className="muted" role="status">{feedback}</p>}
      </div>
    })}
  </section>
}
