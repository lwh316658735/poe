import {useEffect, useEffectEvent, useRef, useState} from 'react'
import {invoke, subscribe} from './bridge'

type Point = {x: number; y: number; resolution: string}
export type CaptureRect = Point & {width: number; height: number}
type CaptureResult = {session: string} & (
  | ({status: 'captured'} & (Point | CaptureRect))
  | {status: 'cancelled'}
  | {status: 'error'; error: string}
)

let nextSession = 0

type CaptureProps = {expectedResolution?: string; disabled?: boolean; label?: string} & (
  | {rectangle: true; onCapture: (rect: CaptureRect) => void; itemName?: never}
  | {rectangle?: false; onCapture: (point: Point) => void; itemName?: string}
)

export function CoordinateCaptureButton({onCapture, expectedResolution, itemName, disabled, rectangle, label = '采集坐标'}: CaptureProps) {
  const active = useRef<string>(undefined)
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState<{message: string; error?: boolean}>()

  const finish = useEffectEvent((result: CaptureResult) => {
    if (active.current !== result.session) return
    active.current = undefined
    setBusy(false)
    if (result.status === 'error') setStatus({message: result.error, error: true})
    else if (result.status === 'cancelled') setStatus({message: '已取消采集。'})
    else if (rectangle) {
      if ('width' in result && 'height' in result) onCapture(result)
      else setStatus({message: '未取得完整区域，请重新框选。', error:true})
    } else {
      onCapture(result)
      setStatus({message: '已采集坐标。'})
    }
  })

  useEffect(() => subscribe(event => {
    if (event.event === 'shell.coordinateCapture') finish(event.data as CaptureResult)
  }), [])

  useEffect(() => () => {
    const session = active.current
    active.current = undefined
    if (session) void invoke('shell.coordinateCapture.cancel', {session}).catch(() => undefined)
  }, [])

  async function start() {
    if (active.current) return
    const session = `coordinate-${++nextSession}`
    active.current = session
    setBusy(true)
    setStatus(undefined)
    try { await invoke('shell.coordinateCapture.start', {session, expectedResolution, itemName, rectangle}) }
    catch (error) {
      if (active.current !== session) return
      active.current = undefined
      setBusy(false)
      setStatus({message: error instanceof Error ? error.message : String(error), error: true})
      void invoke('shell.coordinateCapture.cancel', {session}).catch(() => undefined)
    }
  }

  return <div className="stack">
    <button type="button" disabled={disabled || busy} onClick={() => void start()}
      title={rectangle ? '按住左键拖动框选，右键或 Esc 取消' : '左键确认，右键或 Esc 取消'}>{label}</button>
    {status && <span className={status.error ? 'error' : 'muted'} role={status.error ? 'alert' : 'status'}>{status.message}</span>}
  </div>
}
