import {lazy, memo, Suspense, useCallback, useEffect, useMemo, useState, type FormEvent} from 'react'
import {invoke} from './bridge'
import {Check, CoordinateFields, Field, InventoryFields, Modal, NumField} from './forms'
import {allocate, isRunning, num, str, type Document, type Edit, type Fields, type Game, type State, type Task, type Timing} from './model'
import {emptyGraph} from './flowGraph'
import {migrateGraphDelays} from './flowDelay'
import {convertLegacy} from './legacyFlow'
import {editableRow} from './editableRow'
import {coordinateParentName, type CoordinateItem} from './coordinateItems'
import {CoordinateTable} from './coordinateTable'
import {CoordinateCaptureButton} from './coordinateCapture'
import {HotkeySettings} from './hotkeySettings'
import {currentGameResolution, isCoordinateGroup} from './resolution'
import {type ChangeSetting} from './settingsAutosave'
import {type EditorCloseState} from './unsavedChanges'

const TaskEditor = lazy(() => import('./flowTaskEditor').then(module => ({default: module.TaskEditor})))

type Save = (document: Document, value: Edit) => Promise<number>
type Action = (method: string, params?: object) => Promise<unknown>
const taskNames = new Intl.Collator('zh-CN')
const maxPanelTransparency = 80
const maxStartupDelayMs = 2147483647

export function GameStatus({value}: {value: Game}) {
  return <span className="game-status" data-connected={value.available}>
    <span className="dot" aria-hidden="true"/>{value.available ? value.foreground ? 'POE 在前台' : 'POE 已连接' : '等待 POE 窗口'}
    {value.available && <span className="resolution">{value.width} × {value.height}</span>}
  </span>
}

type PendingTask = {version: number; id: string; name: string}

const WorkflowList = memo(function WorkflowList({shown, selectedTask, runtime, version, action, openTask, duplicate, setPendingDelete}: {
  shown: Task[]; selectedTask: string; runtime: State['runtime']; version: number; action: Action;
  openTask: (task: Task) => void; duplicate: (task: Task) => void; setPendingDelete: (task: PendingTask) => void;
}) {
  const pageSize = 100
  const [page, setPage] = useState(0)
  const [showAll, setShowAll] = useState(false)
  const lastPage = Math.max(0, Math.ceil(shown.length / pageSize) - 1)
  const current = Math.min(page, lastPage)
  const visible = useMemo(() => showAll ? shown : shown.slice(current * pageSize, (current + 1) * pageSize),
    [shown, current, showAll])
  useEffect(() => {
    const index = shown.findIndex(task => task.id === selectedTask)
    if (index >= 0) setPage(Math.floor(index / pageSize))
    else setPage(0)
  }, [shown, selectedTask])
  return (
    <div className="sheet scroll">
      {lastPage > 0 && <div className="toolbar" aria-label="任务分页">
        {!showAll && <>
          <button disabled={current === 0} onClick={() => setPage(current - 1)}>上一页</button>
          <span>{current + 1} / {lastPage + 1} 页，共 {shown.length} 个任务</span>
          <button disabled={current === lastPage} onClick={() => setPage(current + 1)}>下一页</button>
        </>}
        <button onClick={() => setShowAll(!showAll)}>{showAll ? '分页显示' : '显示全部'}</button>
      </div>}
      <table><thead><tr><th>任务</th><th>分辨率</th><th>状态</th><th className="table-actions">操作</th></tr></thead>
        <tbody>{visible.map(task => {
          const running = isRunning(runtime, 'reforge', task.id)
          const selected = selectedTask === task.id
          const select = () => void action('task.select', {id:task.id})
          return <tr key={task.id} {...editableRow(selected, select, () => openTask(task))}>
            <td><button type="button" className="name-button" aria-pressed={selected}>{task.name}</button>
              {task.description && <div className="muted">{task.description}</div>}</td>
            <td>{task.resolution || '未指定'}</td><td>{running ? <span className="good">运行中</span> : '待运行'}</td>
            <td><div className="toolbar row-actions">
              {running && <button className="danger" onClick={() => void action('task.stop',{kind:'reforge',id:task.id})}>停止</button>}
              <button className="quiet" disabled={running && Boolean(task.flow_graph)} onClick={() => openTask(task)}>
                {task.flow_graph ? '编辑' : '另存为流程图'}</button>
              {task.flow_graph && <button className="quiet" onClick={() => duplicate(task)}>复制</button>}
              <button className="quiet" onClick={() => void action('task.export', {id:task.id})}>导出</button>
              <button className="quiet danger" disabled={running} onClick={() => setPendingDelete({id:task.id, name:task.name, version})}>删除</button>
            </div></td>
          </tr>
        })}</tbody></table>
    </div>
  )
})

export function WorkflowPage({state, save, action, report, reportCloseState, editRequest, onEditHandled}: {
  state: State; save: Save; action: Action; report: (error: unknown) => void;
  reportCloseState: (state: EditorCloseState) => void; editRequest?: string; onEditHandled: () => void;
}) {
  const [draft, setDraft] = useState<{version: number; task: Task; mode: 'create' | 'edit' | 'convert'}>()
  const [pendingDelete, setPendingDelete] = useState<PendingTask>()
  const [subtasks, setSubtasks] = useState(false)
  const tasks = useMemo(() => Object.values(state.reforge.tasks).sort((a, b) => taskNames.compare(a.name, b.name)),
    [state.reforge.tasks])
  const shown = useMemo(() => tasks.filter(task => Boolean(task.is_subtask) === subtasks), [tasks, subtasks])
  function create() {
    const id = String(allocate(state.reforge))
    setDraft({version:state.versions.reforge, mode:'create', task:{id, name:'', description:'', loop_count:1, interval:0, is_subtask:subtasks,
      execution_steps:[], flow_graph:emptyGraph(), inventory_config:{...state.inventory},
      resolution:currentGameResolution(state.window) ?? '', start_position:[0,0]}})
  }
  const duplicate = useCallback((task: Task) => {
    const fromLegacy = !task.flow_graph
    const id = String(allocate(state.reforge))
    const label = fromLegacy ? '流程图' : '副本'
    let name = `${task.name}（${label}）`
    for (let suffix = 2; tasks.some(item => item.name === name); suffix++) name = `${task.name}（${label} ${suffix}）`
    try {
      const flow_graph = migrateGraphDelays(task.flow_graph ?? convertLegacy(task.execution_steps))
      setDraft({version:state.versions.reforge, mode:fromLegacy ? 'convert' : 'create',
        task:{...structuredClone(task), id, name, execution_steps:[], flow_graph, running:false}})
    } catch (error) { report(error) }
  }, [tasks, state.reforge, state.versions.reforge, report])
  const openTask = useCallback((task: Task) => {
    if (!task.flow_graph) { duplicate(task); return }
    if (isRunning(state.runtime, 'reforge', task.id)) { report('请先停止任务，再编辑。'); return }
    try {
      setDraft({version:state.versions.reforge, mode:'edit', task:{...task, flow_graph:migrateGraphDelays(task.flow_graph)}})
    } catch (error) { report(error) }
  }, [duplicate, state.runtime, state.versions.reforge, report])
  useEffect(() => {
    if (!editRequest) return
    onEditHandled()
    if (draft || pendingDelete) { report('请先关闭当前对话框，再编辑其他任务。'); return }
    const task = state.reforge.tasks[editRequest]
    if (!task) { report('任务不存在或已删除。'); return }
    setSubtasks(Boolean(task.is_subtask))
    openTask(task)
  }, [editRequest, onEditHandled, draft, pendingDelete, state.reforge.tasks, openTask, report])
  async function store(task: Task) {
    if (tasks.some(item => item.id !== task.id && item.name === task.name)) throw new Error('已有同名任务。')
    if (!draft) throw new Error('当前任务编辑已关闭。')
    const version = await save('reforge', {version:draft.version, op:'put', id:task.id, value:task})
    setDraft(current => current === draft ? {...current, version} : current)
  }
  async function erase() {
    if (!pendingDelete) return
    try { await save('reforge', {version:pendingDelete.version, op:'remove', id:pendingDelete.id}); setPendingDelete(undefined) }
    catch (error) { report(error) }
  }
  return <div className="stack page-content">
    <section className="section-heading">
      <div><h2>洗练任务</h2><p className="muted">选中任务后使用洗练快捷键启停。可在应用设置中绑定快捷键。</p></div>
      <div className="toolbar">
        <button onClick={() => void action('task.import')}>导入任务</button>
        <button className="primary" onClick={create}>创建任务</button>
      </div>
    </section>
    <div className="segmented" aria-label="任务类型">
      <button aria-pressed={!subtasks} onClick={() => setSubtasks(false)}>普通任务</button>
      <button aria-pressed={subtasks} onClick={() => setSubtasks(true)}>子任务</button>
    </div>
    {shown.length > 0 ? <WorkflowList shown={shown} selectedTask={state.selectedTask} runtime={state.runtime} version={state.versions.reforge}
      action={action} openTask={openTask} duplicate={duplicate} setPendingDelete={setPendingDelete}/>
      : <p className="empty">{subtasks ? '暂无子任务。' : '暂无洗练任务。'}</p>}
    {draft && <Suspense fallback={<p role="status">正在打开任务编辑器…</p>}>
      <TaskEditor key={draft.task.id} initial={draft.task} mode={draft.mode} state={state} save={store}
        close={() => setDraft(undefined)} reportCloseState={reportCloseState}/>
    </Suspense>}
    {pendingDelete && <Modal title="删除任务" close={() => setPendingDelete(undefined)}>
      <p>删除「{pendingDelete.name}」？</p>
      <div className="actions"><button onClick={() => setPendingDelete(undefined)}>取消</button>
        <button className="danger" onClick={() => void erase()}>删除</button></div>
    </Modal>}
  </div>
}

function TimingEditor({task, save, close}: {task: Timing; save: (value: Timing) => Promise<void>; close: () => void}) {
  const [draft, setDraft] = useState(task)
  const [error, setError] = useState('')
  async function submit(event: FormEvent) {
    event.preventDefault()
    try {
      if (!draft.key.trim() || draft.interval < 1) throw new Error('请输入按键和大于零的间隔。')
      await save({...draft,key:draft.key.trim()}); close()
    } catch (failure) { setError(failure instanceof Error ? failure.message : String(failure)) }
  }
  return <Modal title="定时任务" close={close}><form className="stack" onSubmit={submit}>
    <Field label="按键"><input required placeholder="例如 F3" value={draft.key} onChange={event => setDraft({...draft,key:event.target.value})}/></Field>
    <NumField label="间隔（毫秒）" min={1} value={draft.interval} change={interval => setDraft({...draft,interval})}/>
    <Check label="启用" checked={draft.active} change={active => setDraft({...draft,active})}/>
    {error && <p className="error" role="alert">{error}</p>}
    <div className="actions"><button type="button" onClick={close}>取消</button><button className="primary">保存</button></div>
  </form></Modal>
}

export function AutomationPage({state, save, changeSetting, action, report}: {
  state: State; save: Save; changeSetting: ChangeSetting; action: Action; report: (error: unknown) => void;
}) {
  const [timing, setEditor] = useState<{task: Timing; version: number}>()
  function setTiming(task?: Timing) { setEditor(task && {task, version:state.versions.timing}) }
  const [selectedTiming, setSelectedTiming] = useState('')
  const [pendingDelete, setPendingDelete] = useState<{id: number; key: string; version: number}>()
  const [clear, setClear] = useState<number>()
  const entries = Object.entries(state.timing.tasks)
  const timingRunning = isRunning(state.runtime, 'timing')
  async function update(task: Timing) {
    if (timing) await save('timing', {version:timing.version, op:'put', id:String(task.id), value:task})
  }
  async function erase() {
    if (!pendingDelete) return
    try {
      await save('timing',{version:pendingDelete.version, op:'remove', id:String(pendingDelete.id)})
      setSelectedTiming(current => current === String(pendingDelete.id) ? '' : current)
      setPendingDelete(undefined)
    } catch (error) { report(error) }
  }
  return <div className="stack page-content">
    <section className="section-heading"><div><h2>连点控制</h2><p className="muted">在游戏前台使用连点快捷键，切出游戏后自动停止。</p></div></section>
    <div className="control-grid">{(['left','right'] as const).map(kind => {
      const running = isRunning(state.runtime, kind)
      const interval = kind + '_click_interval'
      return <div className="sheet control" key={kind}>
        <div className="section-heading"><h3>{kind === 'left' ? 'Ctrl + 左键' : '右键'}</h3>{running && <span className="good">运行中</span>}</div>
        <div className="inline click-controls"><NumField label="间隔（毫秒）" min={1} value={state.settings[interval] ?? 20}
          change={value => { if (value > 0) changeSetting(interval,value) }}/>
          {running && <button className="danger" onClick={() => void action('task.stop',{kind})}>停止</button>}</div>
      </div>
    })}</div>
    <section className="section-heading">
      <div><h2>定时任务</h2><p className="muted">使用定时快捷键启停所有已启用项。</p></div>
      <div className="toolbar">
        <button disabled={!timingRunning} onClick={() => void action('task.stop',{kind:'timing'})}>停止全部定时</button>
        <button className="danger" disabled={!entries.length || timingRunning} onClick={() => setClear(state.versions.timing)}>清空</button>
        <button className="primary" onClick={() => setTiming({id:allocate(state.timing), key:'', interval:1000, active:true})}>添加定时任务</button>
      </div>
    </section>
    <div className="sheet scroll">
      <table><thead><tr><th>按键</th><th>间隔</th><th>状态</th><th className="table-actions">操作</th></tr></thead><tbody>
      {entries.map(([id, task]) => {
        const running = isRunning(state.runtime,'timing',id)
        const selected = selectedTiming === id
        const edit = () => { if (!running) setTiming(task) }
        return <tr key={id} {...editableRow(selected, () => setSelectedTiming(id), edit)}>
          <td><button type="button" className="name-button" aria-pressed={selected}><kbd>{task.key.toUpperCase()}</kbd></button></td>
          <td>{task.interval} 毫秒</td>
          <td>{running ? '运行中' : task.active ? '待运行' : '已停用'}</td>
          <td><div className="toolbar row-actions">
            {running && <button className="danger" onClick={() => void action('task.stop',{kind:'timing',id})}>停止</button>}
            <button className="quiet" disabled={running} onClick={edit}>编辑</button>
            <button className="quiet danger" disabled={running} onClick={() => setPendingDelete({id:task.id, key:task.key, version:state.versions.timing})}>删除</button>
          </div></td></tr>
      })}</tbody></table>
      {!entries.length && <p className="empty">暂无定时任务。</p>}
    </div>
    {timing && <TimingEditor task={timing.task} save={update} close={() => setTiming(undefined)}/>}
    {pendingDelete && <Modal title="删除定时任务" close={() => setPendingDelete(undefined)}>
      <p>删除按键「{pendingDelete.key}」的定时任务？</p>
      <div className="actions"><button onClick={() => setPendingDelete(undefined)}>取消</button>
        <button className="danger" onClick={() => void erase()}>删除</button></div>
    </Modal>}
    {clear !== undefined && <Modal title="清空定时任务" close={() => setClear(undefined)}>
      <p>删除全部定时任务？</p>
      <div className="actions"><button onClick={() => setClear(undefined)}>取消</button>
        <button className="danger" onClick={() => void save('timing',{version:clear, op:'clear'})
          .then(() => {setSelectedTiming('');setClear(undefined)}).catch(report)}>清空</button></div>
    </Modal>}
  </div>
}

function CoordinateEditor({entry, names, expectedResolution, submit, close}: {
  entry: CoordinateItem; names: string[]; expectedResolution?: string;
  submit: (value: CoordinateItem) => Promise<void>; close: () => void;
}) {
  const [draft, setDraft] = useState(entry)
  const [parent, setParent] = useState('')
  const [error, setError] = useState('')
  return <Modal title={entry.name ? '编辑坐标' : '添加物品位置'} close={close}>
    <form className="stack" onSubmit={event => {
      event.preventDefault()
      const normalized = draft.name.trim()
      if (!normalized) { setError('请输入物品名称。'); return }
      void submit({...draft,name:normalized}).then(close).catch(failure => setError(failure.message))
    }}>
      {!entry.name && names.length > 0 && <Field label="主物品（添加子项时选择）">
        <select value={parent} onChange={event => {
          const name = event.target.value
          setParent(name)
          if (!name) {setDraft({...draft,name:''}); return}
          let suffix = 1
          while (names.includes(name + '-' + suffix)) suffix++
          setDraft({...draft, name:name + '-' + suffix})
        }}><option value="">独立位置</option>{names.filter(name => coordinateParentName(name) === undefined).map(name => <option key={name}>{name}</option>)}</select>
      </Field>}
      <Field label="物品名称"><input required readOnly={Boolean(entry.name)} value={draft.name}
        onChange={event => setDraft({...draft,name:event.target.value})}/></Field>
      <CoordinateFields x={draft.x} y={draft.y} expectedResolution={expectedResolution}
        change={(x, y) => setDraft(current => ({...current, x, y}))}/>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="actions"><button type="button" onClick={close}>取消</button><button className="primary">保存</button></div>
    </form>
  </Modal>
}

const defaultItems = ['通货框','重铸石','点金石','混沌石','改造石','富豪石','制图钉','蜕变石','剥离石','机会石','崇高石','祝福石','增幅石','神圣石','远古石','瓦尔宝珠','背包第一格']
const defaultCoordinateEntries = Object.fromEntries(defaultItems.map(name => [name,[0,0]]))

type CoordinateEdit = {version: number; kind: 'edit'; resolution: string; entry: CoordinateItem}
type CoordinateRemoval = {version: number; kind: 'remove'; resolution: string; name: string}

function coordinateResolutionLabel(resolution: string) {
  return resolution === 'default' ? '默认坐标' : resolution
}

function CoordinateResolutionSelect({detected, manual, saved, change}: {
  detected: string; manual?: string; saved: string[]; change: (resolution?: string) => void;
}) {
  const resolutions = [...new Set(['default', manual ?? detected, ...saved])]
    .filter(value => isCoordinateGroup(value) && (value !== detected || value === manual))
  return <select aria-label="分辨率" value={manual ?? ''} onChange={event => change(event.target.value || undefined)}>
    <option value="">跟随游戏（{coordinateResolutionLabel(detected)}）</option>
    {resolutions.map(value => <option value={value} key={value}>{coordinateResolutionLabel(value)}</option>)}
  </select>
}

export function CoordinatesPage({state, save, report}: {state: State; save: Save; report: (error: unknown) => void}) {
  const [manualResolution, setManualResolution] = useState<string>()
  const [selected, setSelected] = useState('')
  const [dialog, setDialog] = useState<CoordinateEdit | CoordinateRemoval>()
  const [bag, setBag] = useState(state.inventory)
  const detectedResolution = currentGameResolution(state.window) ?? 'default'
  const resolution = manualResolution ?? detectedResolution
  const entriesFor = (value: string) => state.coordinates[value] ?? defaultCoordinateEntries
  const entries = entriesFor(resolution)
  const hasSelectedItem = selected !== '' && Object.hasOwn(entries, selected)
  useEffect(() => {
    if (selected && !hasSelectedItem) setSelected('')
  }, [selected, hasSelectedItem])
  useEffect(() => {setBag(state.inventory)}, [state.inventory])
  function edit(entry: CoordinateItem) { setDialog({version:state.versions.coordinates, kind:'edit', resolution, entry}) }
  function remove(name: string) { setDialog({version:state.versions.coordinates, kind:'remove', resolution, name}) }
  function closeDialog(target: CoordinateEdit | CoordinateRemoval) {
    setDialog(current => current === target ? undefined : current)
  }
  async function setEntryValue(target: CoordinateEdit, value: CoordinateItem) {
    const entries = entriesFor(target.resolution)
    if (!target.entry.name && Object.hasOwn(entries,value.name)) throw new Error('该物品位置已存在。')
    await save('coordinates',{version:target.version, op:'put', id:value.name, resolution:target.resolution,
      initial:state.coordinates[target.resolution] ? undefined : defaultCoordinateEntries, value:[value.x,value.y]})
  }
  async function erase(target: CoordinateRemoval) {
    try {
      await save('coordinates',{version:target.version, op:'remove', id:target.name, resolution:target.resolution,
        initial:state.coordinates[target.resolution] ? undefined : defaultCoordinateEntries})
      closeDialog(target)
    }
    catch (error) {report(error)}
  }
  return <div className="stack page-content">
    <section className="section-heading"><div><h2>物品坐标</h2><p className="muted">按游戏分辨率保存位置。</p></div>
      <div className="toolbar"><CoordinateResolutionSelect detected={detectedResolution} manual={manualResolution}
        saved={Object.keys(state.coordinates)} change={setManualResolution}/>
        <button onClick={() => edit({name:'',x:0,y:0})}>添加位置</button>
        <CoordinateCaptureButton label="采集所选" disabled={!hasSelectedItem} itemName={selected}
          onCapture={() => setManualResolution(undefined)}/>
      </div></section>
    <CoordinateTable entries={entries} selected={selected} actions={{select:setSelected, edit, remove}}/>
    <section className="sheet control stack"><div className="section-heading"><h3>背包默认配置</h3></div>
      <InventoryFields inventory={bag} change={setBag}/>
      <div className="toolbar">
        <button className="primary" onClick={() => void save('inventory',{op:'replace', version:state.versions.inventory, value:bag}).catch(report)}>保存背包默认值</button></div>
    </section>
    {dialog?.kind === 'edit' && <CoordinateEditor entry={dialog.entry} names={Object.keys(entriesFor(dialog.resolution))}
      expectedResolution={dialog.resolution === 'default' ? undefined : dialog.resolution}
      submit={value => setEntryValue(dialog,value)} close={() => closeDialog(dialog)}/>}
    {dialog?.kind === 'remove' && <Modal title="删除物品坐标" close={() => closeDialog(dialog)}><p>删除「{dialog.name}」的坐标？</p>
      <div className="actions"><button onClick={() => closeDialog(dialog)}>取消</button>
        <button className="danger" onClick={() => void erase(dialog)}>删除</button></div></Modal>}
  </div>
}

function StartupDelayField({value, change}: {value: unknown; change: (value: number) => void}) {
  const [invalidInput, setInvalidInput] = useState<string>()
  return <Field label="洗练任务启动延迟（毫秒）">
    <input type="number" min={0} max={maxStartupDelayMs} step={1} value={invalidInput ?? num(value,500)}
      onBlur={() => setInvalidInput(undefined)} onChange={({currentTarget}) => {
        const delay = currentTarget.valueAsNumber
        if (currentTarget.validity.valid && Number.isInteger(delay)) {
          setInvalidInput(undefined)
          change(delay)
        } else setInvalidInput(currentTarget.value)
      }}/>
  </Field>
}

export function SettingsPage({settings, change, report, ocrActive}: {
  settings: Fields; change: ChangeSetting; report: (error: unknown) => void; ocrActive: boolean;
}) {
  const panelTransparency = Math.min(maxPanelTransparency, Math.max(0, num(settings.task_panel_transparency)))
  const toggles = [
    ['window_topmost','主窗口置顶',false], ['show_task_panel','显示浮动任务面板',true],
    ['prompt_on_close','关闭时询问',true], ['minimize_to_tray_on_close','默认缩小到托盘',false],
    ['timing_task_requires_poe_foreground','定时任务仅在 POE 窗口前台运行',true],
  ] as const
  return <div className="stack page-content">
    <div className="section-heading"><div><h2>应用设置</h2><p className="muted">更改会自动保存。</p></div></div>
    <div className="control-grid">
      <section className="sheet control stack">
        <h3>窗口与任务</h3>{toggles.map(([key,label, fallback]) => <Check key={key} label={label}
          checked={Boolean(settings[key] ?? fallback)} change={value => change(key,value)}/>)}
        <Field label="浮动任务面板透明度">
          <div className="panel-transparency">
            <input type="range" min={0} max={maxPanelTransparency} value={panelTransparency}
              aria-valuetext={panelTransparency + '%'} onChange={event => change('task_panel_transparency', event.target.valueAsNumber)}/>
            <output aria-hidden="true">{panelTransparency}%</output>
          </div>
        </Field>
        <StartupDelayField value={settings.task_startup_delay} change={value => change('task_startup_delay',value)}/>
        <Field label="日志级别"><select value={num(settings.log_level,3)} onChange={event => change('log_level',Number(event.target.value))}>
          {['关闭','错误','警告','信息','详细'].map((key,index) => <option key={key} value={index}>{key}</option>)}
        </select></Field>
      </section>
      <HotkeySettings settings={settings} change={change} report={report} lockedKey={ocrActive ? 'ocr_hotkey' : undefined}/>
    </div>
  </div>
}
