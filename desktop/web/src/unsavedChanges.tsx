import {useState} from 'react'
import {Modal} from './forms'

export type EditorCloseState = 'clean' | 'dirty' | 'saving'

export function UnsavedChangesPrompt({close, discard, exit = false}: {
  close: () => void; discard: () => void | Promise<void>; exit?: boolean;
}) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')

  async function confirm() {
    setPending(true)
    setError('')
    try { await discard() }
    catch (value) {
      setError(value instanceof Error ? value.message : String(value))
      setPending(false)
    }
  }

  return <Modal title="未保存的修改" close={() => {if (!pending) close()}}>
    <p>{exit ? '当前任务还有未保存的修改。要放弃修改并退出程序吗？' : '当前任务还有未保存的修改。要放弃修改并关闭编辑器吗？'}</p>
    {error && <p className="error" role="alert">{error}</p>}
    <div className="actions">
      <button type="button" className="primary" autoFocus disabled={pending} onClick={close}>继续编辑</button>
      <button type="button" className="danger" disabled={pending} onClick={() => void confirm()}>
        {exit ? '放弃修改并退出' : '放弃修改'}
      </button>
    </div>
  </Modal>
}
