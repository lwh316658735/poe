import {useCallback, useEffect, useRef, useState} from 'react'
import {createRoot} from 'react-dom/client'
import {invoke, subscribe} from './bridge'
import {editableRow} from './editableRow'
import {Check, Modal} from './forms'
import {GameResourcesPage} from './gameResourcesPage'
import {isRunning, type Document, type Fields, type Game, type Runtime, type State} from './model'
import {AutomationPage, CoordinatesPage, GameStatus, SettingsPage, WorkflowPage} from './pages'
import {useSettingsAutosave} from './settingsAutosave'
import {TradeAuthPage, type TradeAuthState} from './tradeAuthPage'
import {TradePricePopup} from './tradePrices'
import {TradeItemPreviewPage} from './tradeItemPreview'
import {UnsavedChangesPrompt, type EditorCloseState} from './unsavedChanges'
import gameIcon from '../../../game.ico'
import './styles.css'

const pages = [
  ['workflow','洗练任务'],
  ['automation','连点与定时'],
  ['coordinates','物品与背包'],
  ['trade','查价器'],
  ['resources','游戏优化'],
  ['logs','执行日志'],
  ['settings','应用设置'],
] as const
type Page = typeof pages[number][0]
type Log = {time: string; message: string}
type AppClosePrompt = {kind: 'close'} | {kind: 'unsaved'; remember: boolean}
const panel = location.hash === '#panel'

function Panel({state, run}: {state: State; run: (method: string, params?: object) => Promise<unknown>}) {
  const tasks = Object.values(state.reforge.tasks).filter(task => !task.is_subtask)
  return <div className="task-panel">
    <div className="section-heading task-panel-header"><GameStatus value={state.window}/>
      <button className="danger quiet" onClick={() => void run('task.stopAll')}>停止</button></div>
    <ul>{tasks.map(task => {
      const active = isRunning(state.runtime, 'reforge', task.id)
      const selected = state.selectedTask === task.id
      const select = () => void run('task.select',{id:task.id})
      const edit = () => void run('shell.editTask',{id:task.id})
      return <li key={task.id} {...editableRow(selected, select, edit)}>
        <button type="button" className="name-button" aria-pressed={selected}>{task.name}</button>
        <button className={active ? 'danger quiet' : 'quiet'} onClick={() => {
          select()
          void run(active ? 'task.stop' : 'task.start',{kind:'reforge',id:task.id,delayed:true})
        }}>{active ? '停止' : '运行'}</button></li>
    })}</ul>
    {!tasks.length && <p className="muted">暂无可运行任务。</p>}
  </div>
}

function LogPage({logs, clear, run}: {logs: Log[]; clear: () => void; run: (method: string, params?: object) => Promise<unknown>}) {
  const [confirm, setConfirm] = useState(false)
  return <div className="stack page-content">
    <div className="section-heading"><div><h2>执行日志</h2><p className="muted">查看任务状态、检测结果与错误。</p></div>
      <div className="toolbar"><button disabled={!logs.length} onClick={() => void run('log.export',{
        text:logs.map(log => '['+log.time+'] '+log.message).join('\n')})}>导出</button>
        <button disabled={!logs.length} onClick={() => setConfirm(true)}>清空</button></div></div>
    <ol className="sheet log-list" aria-label="执行日志">{logs.map((log,index) => <li key={index}>
      <time>{log.time}</time><span>{log.message}</span></li>)}</ol>
    {!logs.length && <p className="muted">暂无日志。</p>}
    {confirm && <Modal title="清空日志" close={() => setConfirm(false)}><p>清空当前日志？</p>
      <div className="actions"><button onClick={() => setConfirm(false)}>取消</button>
        <button className="danger" onClick={() => {clear();setConfirm(false)}}>清空</button></div></Modal>}
  </div>
}

function ClosePrompt({close, finish, defaultToTray}: {
  close: () => void; finish: (toTray: boolean, remember: boolean) => Promise<void>; defaultToTray: boolean;
}) {
  const [remember, setRemember] = useState(false)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  async function choose(toTray: boolean) {
    setPending(true)
    try { await finish(toTray, remember) }
    catch (value) { setError(value instanceof Error ? value.message : String(value)); setPending(false) }
  }
  return <Modal title="关闭程序" close={close}>
    <p>缩小到托盘后，任务和快捷键会继续运行。</p>
    <Check label="记住本次选择" checked={remember} change={setRemember}/>
    {error && <p role="alert" className="error">{error}</p>}
    <div className="actions"><button disabled={pending} onClick={close}>取消</button>
      <button disabled={pending} className={defaultToTray ? 'primary' : ''} onClick={() => void choose(true)}>缩小到托盘</button>
      <button disabled={pending} className={!defaultToTray ? 'primary' : ''} onClick={() => void choose(false)}>退出程序</button></div>
  </Modal>
}

function App() {
  const [state, setState] = useState<State>()
  const [page, setPage] = useState<Page>('workflow')
  const [tradeRecoveryFailed, setTradeRecoveryFailed] = useState(false)
  const [editRequest, setEditRequest] = useState<string>()
  const clearEditRequest = useCallback(() => setEditRequest(undefined), [])
  const [logs, setLogs] = useState<Log[]>([])
  const [error, setError] = useState('')
  const [prompt, setPrompt] = useState<AppClosePrompt>()
  const editorCloseState = useRef<EditorCloseState>('clean')
  const reportCloseState = useCallback((value: EditorCloseState) => {editorCloseState.current = value}, [])
  const report = useCallback((value: unknown) => setError(value instanceof Error ? value.message : String(value)), [])
  const confirmSettings = useCallback((settings: Fields) => setState(current => current && {...current,settings}), [])
  const {pending: pendingSettings, change: changeSetting, wait: waitForSettings} = useSettingsAutosave(confirmSettings, report)
  async function refresh() { setState(await invoke<State>('app.get')) }
  async function save(document: Document, value: object) { await invoke('config.save', {document,value}) }
  async function run(method: string, params: object = {}) {
    setError('')
    try { return await invoke(method,params) }
    catch (value) { report(value); return undefined }
  }
  async function exit(remember: boolean) {
    await waitForSettings()
    await invoke('shell.exit', {remember})
    setPrompt(undefined)
  }
  async function finish(toTray: boolean, remember: boolean, fromTray = false) {
    if (toTray) {
      await invoke('shell.hide', {remember})
      setPrompt(undefined)
      return
    }
    if (fromTray && editorCloseState.current !== 'clean') await invoke('shell.restore')
    if (editorCloseState.current === 'saving') throw new Error('任务正在保存，请在保存完成后再退出。')
    if (editorCloseState.current === 'dirty') setPrompt({kind:'unsaved', remember})
    else await exit(remember)
  }
  const ready = state !== undefined
  useEffect(() => {
    if (ready) void invoke('app.ready').catch(report)
  }, [ready])
  useEffect(() => {
    void refresh().catch(report)
    return subscribe(event => {
      if (event.event === 'app.changed') void refresh().catch(report)
      else if (event.event === 'task.state') setState(current => current && {...current,runtime:event.data as Runtime})
      else if (event.event === 'window.status') setState(current => current && {...current,window:event.data as Game})
      else if (event.event === 'trade.auth.changed') setTradeRecoveryFailed((event.data as TradeAuthState).startupRecoveryFailed)
      else if (event.event === 'task.selection') setState(current => current && {...current,selectedTask:String(event.data)})
      else if (event.event === 'shell.taskEditRequested' && !panel && typeof event.data === 'string') {
        if (document.querySelector('dialog[open]')) { report('请先关闭当前对话框，再编辑其他任务。'); return }
        setPage('workflow')
        setEditRequest(event.data)
      } else if (event.event === 'log.batch') {
        const messages = (event.data as {messages: string[]}).messages
        const time = new Date().toLocaleTimeString('zh-CN',{hour12:false})
        setLogs(current => [...current,...messages.map(message => ({time,message}))].slice(-1000))
      } else if (event.event === 'shell.closeRequested') {
        if ((event.data as {fromTray?: boolean} | undefined)?.fromTray === true) {
          void finish(false, false, true).catch(report)
          return
        }
        void waitForSettings().then(() => invoke<State>('app.get')).then(current => {
          if (current.settings.prompt_on_close === false) return finish(current.settings.minimize_to_tray_on_close === true,false)
          setPrompt(previous => previous ?? {kind:'close'})
        }).catch(report)
      }
    })
  }, [])
  if (!state) return <main className="opening" role="status"><h1>流放之路工具</h1>
    <p>{error || '正在载入应用…'}</p>{error && <button onClick={() => void refresh().catch(report)}>重试</button>}</main>
  if (panel) return <><Panel state={state} run={run}/>{error && <p className="error" role="alert">{error}</p>}</>
  const settings = {...state.settings, ...pendingSettings}
  const runningCount = state.runtime.running.length
  return <div className="app-layout">
    <aside className="sidebar">
      <div className="brand"><img src={gameIcon} alt="" className="brand-icon"/><h1>流放之路工具</h1></div>
      <nav aria-label="主导航">{pages.map(([key,name]) => <button key={key} aria-current={page === key ? 'page' : undefined}
        onClick={() => {setPage(key);setError('')}}>{name}</button>)}</nav>
      <div className="sidebar-footer"><kbd>Esc</kbd><span>停止所有任务</span></div>
    </aside>
    <main className="workspace">
      <header className="workspace-header">
        <div className="workspace-status"><GameStatus value={state.window}/>
          {state.window.available && <span className="window-position">窗口位置 {state.window.x}, {state.window.y}</span>}
          {tradeRecoveryFailed && <button className="danger quiet" type="button" title="打开查价器"
            onClick={() => {setPage('trade');setError('')}}>查价器登录恢复失败</button>}</div>
        <div className="workspace-status"><span className="execution-status" data-running={runningCount > 0}>
          {runningCount ? `${runningCount} 个任务运行中` : '无任务运行'}</span>
          <button className="danger stop-all" disabled={!runningCount} onClick={() => void run('task.stopAll')}>全部停止</button></div>
      </header>
      {error && <div className="error notification" role="alert"><span>{error}</span><button className="quiet" onClick={() => setError('')}>关闭</button></div>}
      <div className="page">
        {page === 'workflow' && <WorkflowPage state={state} save={save} action={run} report={report}
          reportCloseState={reportCloseState} editRequest={editRequest} onEditHandled={clearEditRequest}/>}
        {page === 'automation' && <AutomationPage state={{...state,settings}} save={save} changeSetting={changeSetting}
          action={run} report={report}/>}
        {page === 'coordinates' && <CoordinatesPage state={state} save={save} report={report}/>}
        {page === 'trade' && <TradeAuthPage settings={settings} change={changeSetting} report={report}/>}
        {page === 'resources' && <GameResourcesPage
          savedDirectory={typeof settings.game_resource_directory === 'string' ? settings.game_resource_directory : ''}
          change={changeSetting} report={report}/>}
        {page === 'settings' && <SettingsPage settings={settings} canImportLegacy={state.canImportLegacy}
          change={changeSetting} action={run} report={report}/>}
        {page === 'logs' && <LogPage logs={logs} clear={() => setLogs([])} run={run}/>}
      </div>
    </main>
    {prompt?.kind === 'close' && <ClosePrompt close={() => setPrompt(undefined)} finish={finish}
      defaultToTray={state.settings.minimize_to_tray_on_close === true}/>}
    {prompt?.kind === 'unsaved' && <UnsavedChangesPrompt exit close={() => setPrompt(undefined)} discard={() => exit(prompt.remember)}/>}
  </div>
}

const element = document.getElementById('root')
if (element) {
  const root = createRoot(element)
  if (location.hash === '#trade-prices') root.render(<TradePricePopup/>)
  else if (location.hash === '#trade-preview') root.render(<TradeItemPreviewPage/>)
  else root.render(<App/>)
}
