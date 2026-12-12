import {useEffect, useState, type FormEvent} from 'react'
import {invoke, subscribe} from './bridge'
import {HotkeyFields, HotkeyHelp} from './hotkeySettings'
import type {Fields} from './model'
import type {ChangeSetting} from './settingsAutosave'

export type TradeAuthState = {
  status: 'signedOut' | 'unverified' | 'valid' | 'expired'
  pending: 'idle' | 'signingIn' | 'verifying' | 'restoring' | 'clearing'
  message: string
  canVerify: boolean
  canClear: boolean
  clearResult: {credential:'cleared' | 'failed'; profile:'pending' | 'cleared' | 'skipped' | 'failed'} | null
  startupRecoveryFailed: boolean
}
type TradeAuthAction = 'get' | 'openLogin' | 'submit' | 'verify' | 'clear'
const sessionInputLimit = 256 + 'POESESSID='.length
const tradeBindings = [['trade_hotkey', '全局快捷键']] as const

const statusLabels: Record<TradeAuthState['status'], string> = {
  signedOut: '未登录', unverified: '会话待验证', valid: '已登录', expired: '会话已失效',
}

export function TradeAuthPage({settings, change, report}: {
  settings: Fields; change: ChangeSetting; report: (error: unknown) => void;
}) {
  const [state, setState] = useState<TradeAuthState>()
  const [requesting, setRequesting] = useState(false)
  const [error, setError] = useState('')
  const [shortcutWarning, setShortcutWarning] = useState('')

  async function send(action: TradeAuthAction, params?: {sessionId: string}) {
    setRequesting(true)
    setError('')
    try { setState(await invoke<TradeAuthState>(`trade.auth.${action}`, params)) }
    catch (value) { setError(value instanceof Error ? value.message : '无法更新登录状态。') }
    finally { setRequesting(false) }
  }

  useEffect(() => {
    const dispose = subscribe(event => {
      if (event.event === 'trade.auth.changed') setState(event.data as TradeAuthState)
      else if (event.event === 'trade.shortcut.changed') setShortcutWarning(String(event.data))
    })
    void send('get')
    void invoke<string>('trade.shortcut.get').then(setShortcutWarning).catch(report)
    return dispose
  }, [report])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const sessionId = String(new FormData(form).get('sessionId') ?? '')
    form.reset()
    void send('submit', {sessionId})
  }

  const available = !requesting && state?.pending === 'idle'
  const message = error || state?.message
  return <div className="stack page-content trade-auth-page">
    <h2>查价器</h2>
    <section className="sheet control stack" aria-labelledby="trade-settings-heading">
      <h3 id="trade-settings-heading">查价设置</h3>
      <div className="control-grid">
        <label className="field"><span>区服</span>
          <select value={settings.trade_league === 'season' ? 'season' : 'standard'}
            onChange={event => change('trade_league', event.currentTarget.value)}>
            <option value="standard">永久区</option><option value="season">赛季区</option>
          </select>
        </label>
        <HotkeyFields settings={settings} change={change} report={report} bindings={tradeBindings} helpId="trade-hotkey-help"/>
      </div>
      {shortcutWarning && <p className="error" role="alert">{shortcutWarning}</p>}
      <HotkeyHelp id="trade-hotkey-help"/>
      <p className="muted">在游戏中将鼠标对准物品，按下并松开快捷键。在浮窗确认条件后点击「查价」。</p>
    </section>
    <div className="control-grid">
      <section className="sheet control stack" aria-labelledby="trade-status-heading">
        <h3 id="trade-status-heading">国服交易站登录</h3>
        <div role="status" className={state?.status === 'valid' ? 'good' : undefined}>
        {state?.pending === 'restoring' ? '正在恢复官网登录…'
          : state?.pending === 'clearing' ? '正在清除本地登录…'
          : state ? statusLabels[state.status] : error ? '登录状态获取失败' : '正在读取登录状态…'}
          {state?.pending === 'signingIn' && <p className="muted">请在官网窗口完成 QQ 或微信登录。</p>}
          {state?.pending === 'verifying' && <p className="muted">正在验证会话…</p>}
        </div>
        <p className="muted">各目录共用当前 Windows 用户的查价凭据。清除会影响其他目录后续登录，只清理本目录的官网浏览器档案。其他目录已打开的会话可能继续有效。</p>
        {state?.clearResult && <p role="status">
          共享凭据{state.clearResult.credential === 'cleared' ? '已清除' : '清除失败'}，
          本目录官网登录数据{{pending:'正在清除', cleared:'已清除', skipped:'未清除', failed:'清除失败'}[state.clearResult.profile]}。
        </p>}
        {message && <p className="error" role="alert">{message}</p>}
        <div className="toolbar">
          {!state && error && <button disabled={requesting} onClick={() => void send('get')}>重试</button>}
          <button className="primary" disabled={!available} onClick={() => void send('openLogin')}>
            {state?.status === 'valid' ? '使用官网切换账号' : '打开官网登录'}
          </button>
          <button disabled={!available || !state?.canVerify} onClick={() => void send('verify')}>重新验证</button>
          <button className="danger" disabled={requesting || !state?.canClear} onClick={() => void send('clear')}>清除本地登录</button>
        </div>
      </section>
      <form className="sheet control stack" onSubmit={submit}>
        <h3>手动填写会话</h3>
        <label htmlFor="trade-session">POESESSID</label>
        <div className="inline">
          <input id="trade-session" name="sessionId" type="password" autoComplete="off" spellCheck={false}
            disabled={!available} required maxLength={sessionInputLimit}/>
          <button type="submit" disabled={!available}>验证并保存</button>
        </div>
        <details><summary>如何获取 POESESSID</summary>
          <p className="muted">在浏览器登录国服交易站后打开开发者工具，在「应用」「Cookie」中选择
            poe.game.qq.com，复制 POESESSID 的值并粘贴到这里。</p>
        </details>
      </form>
    </div>
  </div>
}
