import {useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent} from 'react'
import {invoke, subscribe} from './bridge'
import {FlowCanvas} from './flowCanvas'
import {analyzeFlowTopology, emptyGraph, ensureEndNode, flowNodeLabels, maxCycleLimit, setDestination, validateGraph} from './flowGraph'
import {FlowInspector} from './flowInspector'
import {Check, Field, InventoryFields, Modal, NumField} from './forms'
import {str, type FlowGraph, type FlowNode, type Game, type Inventory, type State, type Task} from './model'
import {UnsavedChangesPrompt, type EditorCloseState} from './unsavedChanges'

interface Capture { x: number; y: number; name?: string }
type DrawerPanel = {type: 'task'} | {type: 'node'; nodeId: string}

function BagOptions({task, inventory, change, capture}: {
  task: Task; inventory: Inventory; change: (next: Task) => void; capture: () => void;
}) {
  const [row, col] = task.start_position ?? [0, 0]
  const position = (r: number, c: number) => change({...task, start_position:[r,c]})
  return <details className="condition">
    <summary>背包配置</summary>
    <InventoryFields inventory={inventory} change={value => change({...task, inventory_config:value})}/>
    <button type="button" onClick={capture}>3 秒后采集第一格</button>
    <div className="fields">
      <NumField label="起始行" min={1} max={inventory.height} value={row + 1} change={value => position(value - 1, col)}/>
      <NumField label="起始列" min={1} max={inventory.width} value={col + 1} change={value => position(row, value - 1)}/>
    </div>
    <div className="bag-grid" style={{gridTemplateColumns: `repeat(${Math.min(20, Math.max(1, inventory.width))}, 1fr)`}}>
      {Array.from({length: Math.min(12, Math.max(1, inventory.height))}, (_, r) =>
        Array.from({length: Math.min(20, Math.max(1, inventory.width))}, (_, c) =>
          <button type="button" key={`${r}:${c}`} aria-label={`第 ${r + 1} 行第 ${c + 1} 列`}
            aria-pressed={r === row && c === col} onClick={() => position(r, c)}/>))}
    </div>
  </details>
}

function TaskOptions({task, inventory, game, change, capture, cyclic, limit, setLimit}: {
  task: Task; inventory: Inventory; game: Game; change: (next: Task) => void; capture: () => void;
  cyclic: boolean; limit?: number; setLimit: (value?: number) => void;
}) {
  return <div className="stack">
    <Field label="任务名称"><input value={task.name} required onChange={event => change({...task, name:event.target.value})}/></Field>
    <Field label="描述"><textarea rows={2} value={task.description ?? ''} onChange={event => change({...task, description:event.target.value})}/></Field>
    <div className="fields">
      <NumField label="任务轮次（0 为无限）" min={0} value={task.loop_count} change={value => change({...task, loop_count:value})}/>
      <NumField label="间隔（秒）" min={0} step="0.01" value={task.interval} change={value => change({...task, interval:value})}/>
    </div>
    <p className="muted">每次从「开始」走到「结束本轮」计 1 轮。</p>
    {cyclic && <>
      <Field label="回路次数上限"><input type="number" min="1" max={maxCycleLimit} step="1"
        value={limit ?? ''} onChange={event => setLimit(event.target.value === '' ? undefined : event.target.valueAsNumber)}/></Field>
      <p className="muted">走完一个闭合回路计 1 次，离开回路时清零。</p>
    </>}
    <Field label="任务分辨率"><div className="inline">
      <input placeholder="例如 1920x1080" value={task.resolution ?? ''} onChange={event => change({...task, resolution:event.target.value})}/>
      <button type="button" disabled={!game.available} onClick={() => change({...task, resolution:game.resolution})}>当前</button>
    </div></Field>
    <Check label="作为子任务" checked={Boolean(task.is_subtask)} change={value => change({...task, is_subtask:value})}/>
    <BagOptions task={task} inventory={inventory} change={change} capture={capture}/>
  </div>
}

function editSnapshot(task: Task, graph: FlowGraph) {
  const edges = [...graph.edges].sort((a, b) => a.from.localeCompare(b.from) || a.port.localeCompare(b.port))
  return JSON.stringify({...task, flow_graph:{...graph, edges}}, (_key, value: unknown) => {
    if (!value || typeof value !== 'object' || Array.isArray(value)) return value
    return Object.fromEntries(Object.entries(value).sort(([a], [b]) => a.localeCompare(b)))
  })
}

export function TaskEditor({initial, mode, state, close, save, reportCloseState}: {
  initial: Task; mode: 'create' | 'edit' | 'convert'; state: State; close: () => void; save: (task: Task) => Promise<void>;
  reportCloseState: (state: EditorCloseState) => void;
}) {
  const [task, setTask] = useState(initial)
  const [graph, setGraph] = useState(() => ensureEndNode(initial.flow_graph ?? emptyGraph()))
  const snapshot = useMemo(() => editSnapshot(task, graph), [task, graph])
  const [initialSnapshot] = useState(snapshot)
  const topology = useMemo(() => analyzeFlowTopology(graph.nodes, graph.edges), [graph.nodes, graph.edges])
  const [selected, select] = useState(new Set<string>())
  const [drawer, setDrawer] = useState<DrawerPanel>()
  const [reveal, setReveal] = useState<{id: string}>()
  const [error, setError] = useState('')
  const [status, setStatus] = useState('')
  const [saved, setSaved] = useState<string>()
  const [saving, setSaving] = useState<'keep' | 'close'>()
  const [confirmClose, setConfirmClose] = useState(false)
  const dirty = snapshot !== (saved ?? initialSnapshot)
  const saveInFlight = useRef(false)
  const [fullViewport, setFullViewport] = useState(false)
  const drawerId = useId()
  const taskFormId = useId()
  const taskForm = useRef<HTMLFormElement>(null)
  const nodeForm = useRef<HTMLFormElement>(null)
  const drawerClose = useRef<HTMLButtonElement>(null)
  const taskButton = useRef<HTMLButtonElement>(null)
  const nodeButton = useRef<HTMLButtonElement>(null)
  const captureTimer = useRef<number>(0)
  const selectedNodeId = selected.size === 1 ? selected.values().next().value : undefined
  const node = drawer?.type === 'node' ? graph.nodes.find(entry => entry.id === drawer.nodeId) : undefined
  const activeDrawer = drawer?.type === 'node' && !node ? undefined : drawer?.type
  const gameResolution = state.window.available ? state.window.resolution : undefined
  const itemResolution = task.resolution === '未知' ? gameResolution : task.resolution || gameResolution
  const items = useMemo(() => {
    const names = itemResolution ? Object.keys(state.coordinates[itemResolution] ?? {})
      : [...new Set(Object.values(state.coordinates).flatMap(entries => Object.keys(entries)))]
    return names.sort((left, right) => left.localeCompare(right, 'zh-CN', {numeric:true}))
  }, [itemResolution, state.coordinates])
  const childTasks = useMemo(() => Object.values(state.reforge.tasks).filter(item => item.id !== task.id && item.is_subtask),
    [state.reforge.tasks, task.id])
  const {loop_count, start_position} = task
  const labels = useMemo(() => flowNodeLabels(graph.nodes, {loop_count, start_position}, childTasks),
    [graph.nodes, loop_count, start_position, childTasks])
  const inventory = task.inventory_config ? {...state.inventory, ...task.inventory_config} : state.inventory

  useLayoutEffect(() => {
    reportCloseState(saving ? 'saving' : dirty ? 'dirty' : 'clean')
    return () => reportCloseState('clean')
  }, [dirty, saving, reportCloseState])

  useEffect(() => {
    void invoke('coordinate.target', {name:'背包第一格', draft:true}).catch(() => undefined)
    const unsubscribe = subscribe(event => {
      const value = event.data as Capture
      if (event.event === 'coordinate.captured' && value.name === '背包第一格') {
        setTask(previous => ({...previous, inventory_config:{...state.inventory, ...previous.inventory_config,
          first_slot_x:value.x, first_slot_y:value.y}}))
        setStatus('已采集背包第一格。')
      }
    })
    return () => {
      unsubscribe()
      clearTimeout(captureTimer.current)
      void invoke('coordinate.target', {}).catch(() => undefined)
    }
  }, [state.inventory])

  function report(message: string, nodeId?: string) {
    setError(message)
    setDrawer(nodeId ? {type:'node', nodeId} : {type:'task'})
    if (nodeId) {
      select(new Set([nodeId]))
      setReveal({id:nodeId})
    }
  }

  function closeDrawer() {
    setDrawer(undefined)
    const button = activeDrawer === 'node' && !nodeButton.current?.disabled ? nodeButton : taskButton
    button.current?.focus({preventScroll:true})
  }

  function toggleDrawer(panel: DrawerPanel) {
    const samePanel = activeDrawer === panel.type && (panel.type === 'task' || node?.id === panel.nodeId)
    if (samePanel) { closeDrawer(); return }
    setDrawer(panel)
    requestAnimationFrame(() => drawerClose.current?.focus({preventScroll:true}))
  }

  function revealInvalidSetting(event: FormEvent<HTMLFormElement>) {
    const control = event.target
    if (!(control instanceof HTMLInputElement)) return
    const scrollArea = event.currentTarget
    event.preventDefault()
    const field = control.labels?.[0]
    const label = field?.querySelector('span')?.textContent
    report(control.validity.valueMissing ? '请输入任务名称。' : `请检查「${label ?? '任务设置'}」的输入。`)
    const section = control.closest('details')
    if (section) section.open = true
    requestAnimationFrame(() => {
      control.focus({preventScroll:true})
      const bounds = (field ?? control).getBoundingClientRect()
      const visible = scrollArea.getBoundingClientRect()
      if (bounds.top < visible.top) scrollArea.scrollTop += bounds.top - visible.top
      else if (bounds.bottom > visible.bottom) scrollArea.scrollTop += bounds.bottom - visible.bottom
    })
  }

  function closeEditor() {
    if (saveInFlight.current) return
    if (dirty) setConfirmClose(true)
    else close()
  }

  function escapeEditor() {
    if (fullViewport) setFullViewport(false)
    else if (activeDrawer) closeDrawer()
    else closeEditor()
  }

  function saveShortcut(event: KeyboardEvent<HTMLDialogElement>) {
    if (!event.ctrlKey || event.altKey || event.shiftKey || event.metaKey || event.key.toLowerCase() !== 's') return
    if (!(event.target instanceof Element) || event.target.closest('dialog') !== event.currentTarget) return
    event.preventDefault()
    if (!event.repeat && !event.nativeEvent.isComposing && !saveInFlight.current) taskForm.current?.requestSubmit()
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (saveInFlight.current) return
    if (!task.name.trim()) { report('请输入任务名称。'); return }
    const {reachable} = topology
    const issue = validateGraph(graph, topology)
    if (issue) { report(issue.message, issue.nodeId); return }
    if (node && reachable.has(node.id) && nodeForm.current && !nodeForm.current.reportValidity()) return
    const missing = graph.nodes.find(entry => reachable.has(entry.id) && entry.step.type === 'reference_task' && entry.step.enabled !== false &&
      !childTasks.some(child => child.id === str(entry.step.params.task_id)))
    if (missing) { report('请选择一个可用的子任务。', missing.id); return }
    const submitter = (event.nativeEvent as SubmitEvent).submitter
    const closeAfterSave = submitter instanceof HTMLButtonElement && submitter.value === 'close'
    saveInFlight.current = true
    setSaving(closeAfterSave ? 'close' : 'keep')
    setError('')
    setStatus('')
    try {
      await save({...task, name:task.name.trim(), inventory_config:inventory, execution_steps:[], flow_graph:graph})
      if (closeAfterSave) close()
      else setSaved(snapshot)
    } catch (value) {
      const message = value instanceof Error ? value.message : String(value)
      report(message, graph.nodes.find(entry => message.includes(`（${entry.id}）`))?.id)
    } finally {
      saveInFlight.current = false
      setSaving(undefined)
    }
  }

  function capture() {
    setError('')
    setStatus('请切换到 POE，3 秒后采集背包第一格。')
    clearTimeout(captureTimer.current)
    captureTimer.current = window.setTimeout(() => {
      void invoke('coordinate.capture', {name:'背包第一格', draft:true})
        .catch(value => { setStatus(''); report(value instanceof Error ? value.message : String(value)) })
    }, 3000)
  }

  function update(next: FlowNode) {
    setGraph(previous => ({...previous, nodes:previous.nodes.map(entry => entry.id === next.id ? {...entry, step:next.step} : entry)}))
  }

  const settingsActions = <>
    <button ref={taskButton} type="button" className="drawer-trigger" aria-controls={drawerId}
      aria-expanded={activeDrawer === 'task'} onClick={() => toggleDrawer({type:'task'})}>任务设置</button>
    <button ref={nodeButton} type="button" className="drawer-trigger" aria-controls={drawerId} disabled={!selectedNodeId}
      aria-expanded={activeDrawer === 'node'} onClick={() => {
        if (selectedNodeId) toggleDrawer({type:'node', nodeId:selectedNodeId})
      }}>节点属性</button>
  </>

  const feedback = status || (saved === snapshot ? '已保存。' : '')
  return <><Modal title={{create:'创建流程图任务', edit:'编辑任务流程', convert:'另存为流程图'}[saved ? 'edit' : mode]}
    close={closeEditor} actions={settingsActions} onEscape={escapeEditor} onKeyDown={saveShortcut} fullViewport={fullViewport} large movable>
    <div className="task-edit">
      <div className="flow-editor-body" inert={saving === 'close'}>
        <aside id={drawerId} className="flow-drawer" data-open={Boolean(activeDrawer)} inert={!activeDrawer}
          aria-labelledby={`${drawerId}-title`}>
          <header className="flow-drawer-header">
            <h3 id={`${drawerId}-title`}>{activeDrawer === 'node' ? '节点属性' : '任务设置'}</h3>
            <button ref={drawerClose} type="button" className="quiet" onClick={closeDrawer}>收起</button>
          </header>
          <form id={taskFormId} ref={taskForm} className="flow-drawer-scroll" hidden={activeDrawer !== 'task'}
            onInvalid={revealInvalidSetting} onSubmit={submit}>
            <TaskOptions task={task} inventory={inventory} game={state.window} change={setTask} capture={capture}
              cyclic={topology.cyclic} limit={graph.max_steps}
              setLimit={max_steps => setGraph(previous => ({...previous, max_steps}))}/>
          </form>
          {activeDrawer === 'node' && node && <form ref={nodeForm} className="flow-drawer-scroll" key={node.id} noValidate
            onSubmit={event => {event.preventDefault(); taskForm.current?.requestSubmit()}}>
            <FlowInspector node={node} graph={graph} labels={labels} items={items} tasks={childTasks}
              update={update} connect={(port, to, input) => setGraph(previous => ({...previous,
                edges:setDestination(previous.edges, node.id, port, to, {input})}))}/>
          </form>}
        </aside>
        <FlowCanvas graph={graph} labels={labels} setGraph={setGraph} selected={selected} select={select} reveal={reveal}
          fullViewport={fullViewport} toggleFullViewport={() => setFullViewport(value => !value)}
          onNodeClick={nodeId => {
            if (activeDrawer === 'node' && node?.id !== nodeId) setDrawer({type:'node', nodeId})
          }}
          onPaneClick={() => setDrawer(current => current?.type === 'node' ? undefined : current)}
          inspect={nodeId => setDrawer({type:'node', nodeId})}/>
      </div>
      <footer className="actions">
        {error ? <p className="error flow-feedback" role="alert">{error}</p> : feedback && <p className="notice flow-feedback" role="status">{feedback}</p>}
        <button type="button" onClick={closeEditor} disabled={Boolean(saving)}>取消</button>
        <button type="submit" form={taskFormId} aria-keyshortcuts="Control+s" title="Ctrl+S" disabled={Boolean(saving)}>
          {saving === 'keep' ? '正在保存…' : '只保存'}
        </button>
        <button type="submit" form={taskFormId} value="close" className="primary" disabled={Boolean(saving)}>
          {saving === 'close' ? '正在保存…' : '保存并关闭'}
        </button>
      </footer>
    </div>
  </Modal>
    {confirmClose && <UnsavedChangesPrompt close={() => setConfirmClose(false)} discard={close}/>}
  </>
}
