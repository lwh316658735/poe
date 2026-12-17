import {useCallback, useEffect, useRef, useState} from 'react'
import {invoke, subscribe} from './bridge'
import {str, type Fields} from './model'

const taskBindings = [
  ['left_hotkey', '左键连点'], ['right_hotkey', '右键连点'], ['task_control_hotkey', '全部定时任务'],
  ['reforge_hotkey', '洗练任务启停'], ['ocr_hotkey', '自动药剂启停'],
  ['map_analysis_hotkey', '地图词缀分析'],
] as const

type Capture = {key: string; session: string; input: HTMLInputElement}
type CaptureResult = {session: string; shortcut: string; error: string}
type HotkeyProps = {settings: Fields; change: (key: string, value: string) => void; report: (error: unknown) => void; lockedKey?: string}

export function HotkeyHelp({id}: {id: string}) {
  return <p className="muted" id={id}>聚焦输入框后按下单键或组合键。Tab 可切换焦点，Esc 退出录入并停止其他任务，自动药剂保持开启。</p>
}

export function HotkeyFields({settings, change, report, bindings, helpId, lockedKey}: HotkeyProps & {
  bindings: readonly (readonly [string, string])[]; helpId: string;
}) {
  const active = useRef<Capture>(undefined)
  const [recordingKey, setRecordingKey] = useState<string>()
  const [feedback, setFeedback] = useState('')
  const resetCapture = useCallback(() => {
    active.current = undefined
    setRecordingKey(undefined)
    setFeedback('')
  }, [])

  useEffect(() => {
    const unsubscribe = subscribe(event => {
      if (event.event !== 'shell.hotkeyCapture') return
      const result = event.data as CaptureResult
      const request = active.current
      if (!request || result.session !== request.session) return
      if (result.error) {setFeedback(result.error); return}
      if (result.shortcut) {
        setFeedback('')
        change(request.key, result.shortcut)
      } else {
        resetCapture()
        request.input.blur()
      }
    })
    return () => {
      unsubscribe()
      const session = active.current?.session
      active.current = undefined
      if (session) void invoke('shell.hotkeyCapture.cancel', {session}).catch(report)
    }
  }, [change, report, resetCapture])

  async function begin(key: string, input: HTMLInputElement) {
    const request = {key, session: crypto.randomUUID(), input}
    active.current = request
    setRecordingKey(key)
    setFeedback('')
    try {
      await invoke('shell.hotkeyCapture.start', {session: request.session})
    } catch (error) {
      if (active.current !== request) return
      resetCapture()
      input.blur()
      report(error)
    }
  }

  function cancel(input: HTMLInputElement) {
    const request = active.current
    if (request?.input !== input) return
    resetCapture()
    void invoke('shell.hotkeyCapture.cancel', {session: request.session}).catch(report)
  }

  return <>
    {bindings.map(([key, label]) => {
      const recording = recordingKey === key
      const shortcut = str(settings[key])
      const id = 'hotkey-' + key
      return <div key={key} className="field">
        <span><label htmlFor={id}>{label}</label></span>
        <div className="hotkey-controls">
          <input id={id} readOnly disabled={key === lockedKey} value={shortcut.toUpperCase()} aria-describedby={helpId}
            placeholder={recording ? '请按下快捷键' : '未设置'}
            onFocus={event => void begin(key, event.currentTarget)} onBlur={event => cancel(event.currentTarget)}/>
          <button type="button" className="quiet" disabled={!shortcut || key === lockedKey}
            aria-label={'清空' + label + '快捷键'} onClick={() => change(key, '')}>清空</button>
        </div>
        {recording && feedback && <p className="muted" role="status">{feedback}</p>}
      </div>
    })}
  </>
}

export function HotkeySettings(props: HotkeyProps) {
  return <section className="sheet control stack">
    <h3>全局快捷键</h3>
    <p className="muted"><kbd>Home</kbd> 显示或隐藏主窗口</p>
    <HotkeyHelp id="hotkey-help"/>
    <HotkeyFields {...props} bindings={taskBindings} helpId="hotkey-help"/>
  </section>
}
