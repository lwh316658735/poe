import {createContext, memo, useContext, useEffect, useId, useMemo, useRef, useState, type Dispatch, type DragEvent, type KeyboardEvent, type SetStateAction} from 'react'
import {
  Background, BaseEdge, Controls, Handle, MarkerType, Position, ReactFlow, ReactFlowProvider, SelectionMode, useReactFlow, useUpdateNodeInternals,
  type Connection, type Dimensions, type Edge, type EdgeChangeset, type EdgeProps, type Node, type NodeChangeset, type NodeProps,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import {edgeEndpointLength, fallbackEdgePath, type EdgeRoute, type NodeBounds} from './edgeRouting'
import {FlowDelayDialog} from './flowDelayDialog'
import {canAddNode, deletableNodeIds, edgeKey, hiddenRarityPort, isFixedNode, makeNode, outputPorts, pasteNodes, portLabel,
  portLocked, removedNodeLabel, removeNodes, setDestination, visibleOutputPorts, type FlowClipboard} from './flowGraph'
import {flowInputLabels, flowInputPort, isFlowInputPort, type FlowGraph, type FlowNode, typeNames} from './model'
import {useFlowRoutes} from './useFlowRoutes'

type CanvasNode = Node<FlowNode & {order: number; label: string; connectedPorts: ReadonlySet<string>}, 'step'>
type CanvasEdge = Edge
type Selection = Set<string>
let clipboard: FlowClipboard = {nodes: [], edges: []}
const EdgeRoutes = createContext<{routes: ReadonlyMap<string, EdgeRoute>; fallbackMask?: string}>({routes:new Map()})
const emptyPorts: ReadonlySet<string> = new Set()
const inputPositions = [Position.Left, Position.Top, Position.Bottom] as const

const StepCard = memo(function StepCard({id, data, selected}: NodeProps<CanvasNode>) {
  const {type, enabled} = data.step
  const removed = removedNodeLabel(type)
  const ports = visibleOutputPorts(data, data.connectedPorts)
  const portLayout = ports.join(',')
  const updateNodeInternals = useUpdateNodeInternals()
  const previousPortLayout = useRef(portLayout)
  useEffect(() => {
    if (previousPortLayout.current === portLayout) return
    previousPortLayout.current = portLayout
    updateNodeInternals(id)
  }, [id, portLayout, updateNodeInternals])
  return <div className="flow-node" data-selected={selected} data-type={type} data-disabled={enabled === false} data-removed={Boolean(removed)}>
    {type !== 'start' && inputPositions.map(position => {
      const label = `${flowInputLabels[position]}入口`
      return <Handle key={position} id={position} type="target" position={position} aria-label={label} title={label}/>
    })}
    <div className="flow-node-heading"><span className="flow-node-order">{data.order}</span><strong>{data.label}</strong>
      {removed ? <span className="flow-node-warning">待替换</span> : enabled === false && <span>已停用</span>}</div>
    {ports.map(port => {
      const label = portLabel(data, port)
      const locked = portLocked(data, port, data.connectedPorts)
      return <div key={port} className="flow-port" data-dormant={locked}>
        <span>{label}</span>
        <Handle id={port} type="source" position={Position.Right} aria-label={label} isConnectable={!locked}/>
      </div>
    })}
  </div>
})

const FallbackEdgeMask = memo(function FallbackEdgeMask({id, boxes}: {id: string; boxes: readonly NodeBounds[]}) {
  if (!boxes.length) return null
  const margin = 3 * edgeEndpointLength
  const clearance = 3
  const left = Math.min(...boxes.map(box => box.left)) - margin
  const right = Math.max(...boxes.map(box => box.right)) + margin
  const top = Math.min(...boxes.map(box => box.top)) - margin
  const bottom = Math.max(...boxes.map(box => box.bottom)) + margin
  const width = right - left
  const height = bottom - top
  return <svg width={0} height={0} aria-hidden="true" style={{position:'absolute'}}>
    <defs><mask id={id} maskUnits="userSpaceOnUse" x={left} y={top} width={width} height={height}>
      <rect x={left} y={top} width={width} height={height} fill="white"/>
      {boxes.map(box => <rect key={box.id} x={box.left - clearance} y={box.top - clearance}
        width={box.right - box.left + 2 * clearance} height={box.bottom - box.top + 2 * clearance} fill="black"/>)}
    </mask></defs>
  </svg>
})

function RoutedEdge(props: EdgeProps<CanvasEdge>) {
  const {id, sourceX, sourceY, targetX, targetY, targetPosition, markerEnd, style, selected,
    label, labelStyle, labelBgStyle, labelBgPadding, labelBgBorderRadius, interactionWidth} = props
  const {routes, fallbackMask} = useContext(EdgeRoutes)
  const route = routes.get(id)
  const layout = route?.source.x === sourceX && route.source.y === sourceY &&
    route.target.x === targetX && route.target.y === targetY ? route : undefined
  const fallback = layout ? undefined : fallbackEdgePath({x:sourceX, y:sourceY},
    {x:targetX, y:targetY}, flowInputPort(targetPosition))
  const path = layout?.path ?? fallback?.path
  if (!path) return null
  const location = layout?.label ?? layout?.selectedLabel ?? fallback?.label
  return <BaseEdge id={id} path={path} markerEnd={markerEnd} style={style} interactionWidth={interactionWidth}
    mask={!layout && fallbackMask ? `url(#${fallbackMask})` : undefined}
    label={layout?.label || selected ? label : undefined} labelX={location?.x} labelY={location?.y} labelStyle={labelStyle}
    labelBgStyle={labelBgStyle} labelBgPadding={labelBgPadding} labelBgBorderRadius={labelBgBorderRadius}/>
}

const nodeTypes = {step: StepCard}
const edgeTypes = {routed: RoutedEdge}
const addable = Object.entries(typeNames).filter(([type]) => canAddNode(type))
const nodeDragType = 'application/x-poe-flow-node'
const panButtons = [0, 1]
const boxPanButtons = [1]
const defaultEdgeOptions = {
  markerEnd: {type: MarkerType.ArrowClosed}, reconnectable: true, interactionWidth: 14,
  labelStyle: {fill:'#aff0df', fontSize:12}, labelBgStyle: {fill:'#1b3431'}, labelBgPadding: [4, 3] as [number, number], labelBgBorderRadius:4,
}

function NodePalette({dragging, startDrag, endDrag, add}: {
  dragging?: string; startDrag: (event: DragEvent<HTMLButtonElement>, type: string) => void;
  endDrag: () => void; add: (type: string) => void;
}) {
  return <aside className="flow-palette" aria-label="节点列表">
    <div className="flow-palette-heading"><h3>节点列表</h3><span>拖到画布添加</span></div>
    <ul className="flow-palette-list">
      {addable.map(([type, label]) => <li key={type}>
        <button type="button" draggable className="flow-palette-node" data-dragging={dragging === type}
          aria-label={`添加${label}`} onDragStart={event => startDrag(event, type)} onDragEnd={endDrag}
          onClick={event => { if (event.detail === 0) add(type) }}>
          <span className="flow-grip" aria-hidden="true">⠿</span>{label}
        </button>
      </li>)}
    </ul>
  </aside>
}

interface CanvasProps {
  graph: FlowGraph
  labels: ReadonlyMap<string, string>
  setGraph: Dispatch<SetStateAction<FlowGraph>>
  selected: Selection
  select: Dispatch<SetStateAction<Selection>>
  onNodeClick: (nodeId: string) => void
  onPaneClick: () => void
  inspect: (nodeId: string) => void
  reveal?: {id: string}
  fullViewport: boolean
  toggleFullViewport: () => void
}

function newSelection(previous: Selection, changes: {id: string; selected: boolean}[]): Selection {
  const next = new Set(previous)
  for (const change of changes) {
    if (change.selected) next.add(change.id)
    else next.delete(change.id)
  }
  return next
}

export function FlowCanvas(props: CanvasProps) {
  return <ReactFlowProvider><Canvas {...props}/></ReactFlowProvider>
}

function Canvas({graph, labels, setGraph, selected, select, onNodeClick, onPaneClick, inspect, reveal, fullViewport, toggleFullViewport}: CanvasProps) {
  const surface = useRef<HTMLDivElement>(null)
  const flow = useReactFlow<CanvasNode, CanvasEdge>()
  const [initialViewport] = useState(() => {
    const entry = graph.nodes.find(node => node.step.type === 'start')
    const inset = 32
    return {x: inset - (entry?.x ?? 0), y: inset - (entry?.y ?? 0), zoom: 1}
  })
  const [dragging, setDragging] = useState<string>()
  const [boxSelect, setBoxSelect] = useState(false)
  const boxDrag = useRef(false)
  const [selectedEdges, selectEdges] = useState<Selection>(new Set())
  const [delayEditor, editDelay] = useState<string>()
  const [measurements, measure] = useState(new Map<string, Dimensions>())
  const [hasClipboard, setHasClipboard] = useState(clipboard.nodes.length > 0)
  const byId = useMemo(() => new Map(graph.nodes.map(node => [node.id, node])), [graph.nodes])
  const connectedPorts = useMemo(() => {
    const bySource = new Map<string, Set<string>>()
    for (const edge of graph.edges) {
      const ports = bySource.get(edge.from)
      if (ports) ports.add(edge.port)
      else bySource.set(edge.from, new Set([edge.port]))
    }
    return bySource
  }, [graph.edges])
  const nodes = useMemo<CanvasNode[]>(() => graph.nodes.map((node, index) => {
    const label = labels.get(node.id) ?? node.id
    return {
      id: node.id, type: 'step', data: {...node, order:index + 1, label, connectedPorts:connectedPorts.get(node.id) ?? emptyPorts},
      position: {x: node.x, y: node.y}, measured: measurements.get(node.id),
      selected: selected.has(node.id),
      ariaLabel: `${index + 1}. ${label}${removedNodeLabel(node.step.type) ? '，待替换' : ''}`,
    }
  }), [graph.nodes, labels, connectedPorts, measurements, selected])
  const displayedEdges = useMemo<CanvasEdge[]>(() => graph.edges.flatMap(edge => {
    const source = byId.get(edge.from)
    if (source && hiddenRarityPort(source, edge.port)) return []
    const dormant = source?.step.type === 'item_detection' && portLocked(source, edge.port, connectedPorts.get(edge.from) ?? emptyPorts)
    const label = `${portLabel(source, edge.port)}${dormant ? '（停用）' : ''}`
    return [{
      id: edgeKey(edge), source: edge.from, sourceHandle: edge.port, target: edge.to, targetHandle: flowInputPort(edge.target_port),
      type:'routed',
      className: dormant ? 'flow-edge-dormant' : undefined,
      label: edge.delay_ms === undefined ? undefined : `${edge.delay_ms} ms`,
      ariaLabel: edge.delay_ms === undefined ? label : `${label}，延迟 ${edge.delay_ms} 毫秒`,
    }]
  }), [graph.edges, byId, connectedPorts])
  const {routes, boxes} = useFlowRoutes(graph.nodes, displayedEdges)
  const fallbackMask = useId()
  const routeLayout = useMemo(() => ({routes, fallbackMask:boxes.length ? fallbackMask : undefined}), [routes, boxes, fallbackMask])
  const edges = useMemo(() => displayedEdges.map(edge => ({...edge, selected:selectedEdges.has(edge.id)})), [displayedEdges, selectedEdges])
  const selectedVisibleEdges = edges.filter(edge => edge.selected)
  const canErase = selectedVisibleEdges.length > 0 || deletableNodeIds(graph.nodes, selected).size > 0
  const copyableNodes = graph.nodes.filter(node => selected.has(node.id) && !isFixedNode(node.step.type) && !removedNodeLabel(node.step.type))

  useEffect(() => {
    if (reveal) void flow.fitView({nodes: [reveal], duration: 180, maxZoom: 1.2})
  }, [reveal])

  function center() {
    const bounds = surface.current?.getBoundingClientRect()
    return bounds ? flow.screenToFlowPosition({x: bounds.left + bounds.width / 2 - 90, y: bounds.top + bounds.height / 2 - 30})
      : {x: 40, y: 40}
  }

  function add(type: string, {x, y} = center()) {
    const node = makeNode(type, x, y)
    setGraph(current => ({...current, nodes: [...current.nodes, node]}))
    select(new Set([node.id]))
    selectEdges(new Set())
  }

  function startDrag(event: DragEvent<HTMLButtonElement>, type: string) {
    event.dataTransfer.effectAllowed = 'copy'
    event.dataTransfer.setData(nodeDragType, type)
    setDragging(type)
  }

  function dragOver(event: DragEvent<HTMLDivElement>) {
    if (!dragging || !event.dataTransfer.types.includes(nodeDragType)) return
    event.preventDefault()
    event.dataTransfer.dropEffect = 'copy'
  }

  function drop(event: DragEvent<HTMLDivElement>) {
    if (!dragging || !event.dataTransfer.types.includes(nodeDragType)) return
    event.preventDefault()
    setDragging(undefined)
    const type = event.dataTransfer.getData(nodeDragType)
    if (type !== dragging || !canAddNode(type)) return
    add(type, flow.screenToFlowPosition({x: event.clientX, y: event.clientY}))
  }

  function copy() {
    if (!copyableNodes.length) return
    const ids = new Set(copyableNodes.map(node => node.id))
    clipboard = structuredClone({nodes:copyableNodes, edges:graph.edges.filter(edge => ids.has(edge.from) && ids.has(edge.to))})
    setHasClipboard(true)
  }

  function paste() {
    if (!clipboard.nodes.length) return
    const {x, y} = center()
    const updated = pasteNodes(graph, clipboard, x, y)
    setGraph(updated)
    select(new Set(updated.nodes.slice(graph.nodes.length).map(node => node.id)))
    selectEdges(new Set())
  }

  function erase() {
    if (!canErase) return
    const edgeIds = new Set(selectedVisibleEdges.map(edge => edge.id))
    setGraph(current => {
      const updated = removeNodes(current, selected)
      return {...updated, edges: updated.edges.filter(edge => !edgeIds.has(edgeKey(edge)))}
    })
    select(new Set())
    selectEdges(new Set())
  }

  function shortcuts(event: KeyboardEvent<HTMLDivElement>) {
    if (delayEditor) return
    if (event.target instanceof HTMLElement && event.target.closest('input, textarea, select, [contenteditable]')) return
    const key = event.key.toLowerCase()
    if (key === 'delete') { event.preventDefault(); erase() }
    if (!event.ctrlKey) return
    if (key === 'c') { event.preventDefault(); copy() }
    if (key === 'v') { event.preventDefault(); paste() }
  }

  const pendingPositions = useRef(new Map<string, {x: number; y: number}>())
  const frame = useRef<number | undefined>(undefined)
  useEffect(() => () => { if (frame.current !== undefined) cancelAnimationFrame(frame.current) }, [])
  function flushPositions() {
    if (frame.current !== undefined) cancelAnimationFrame(frame.current)
    frame.current = undefined
    const positions = pendingPositions.current
    if (!positions.size) return
    pendingPositions.current = new Map()
    setGraph(current => ({...current, nodes: current.nodes.map(node => {
      const position = positions.get(node.id)
      if (!position || (position.x === node.x && position.y === node.y)) return node
      return {...node, x:position.x, y:position.y}
    })}))
  }

  function changeNodes(changes: NodeChangeset<CanvasNode>) {
    const moves = changes.getByType('position')
    for (const move of moves) if (move.position) pendingPositions.current.set(move.id, move.position)
    if (moves.some(move => !move.dragging)) flushPositions()
    else if (moves.length && frame.current === undefined) frame.current = requestAnimationFrame(flushPositions)
    const selection = changes.getByType('select')
    if (selection.length) select(previous => newSelection(previous, selection))
    const dimensions = changes.getByType('dimensions')
    if (dimensions.length) measure(previous => {
      const next = new Map(previous)
      for (const {id, dimensions: size} of dimensions) {
        const old = next.get(id)
        if (size && (old?.width !== size.width || old.height !== size.height)) next.set(id, size)
      }
      return next
    })
  }

  function changeEdges(changes: EdgeChangeset<CanvasEdge>) {
    if (boxDrag.current) return
    const selection = changes.getByType('select')
    if (selection.length) selectEdges(previous => newSelection(previous, selection))
  }

  function canConnect(connection: Connection | CanvasEdge) {
    const from = byId.get(connection.source)
    const to = byId.get(connection.target)
    const port = connection.sourceHandle
    if (!from || !to || to.step.type === 'start' || !port || !isFlowInputPort(connection.targetHandle)) return false
    return outputPorts(from.step.type).includes(port) && !portLocked(from, port, connectedPorts.get(from.id) ?? emptyPorts)
  }

  function connect(connection: Connection, previous?: CanvasEdge) {
    if (!canConnect(connection) || !connection.sourceHandle) return
    const {source, target, sourceHandle: port, targetHandle} = connection
    setGraph(current => ({...current, edges:setDestination(current.edges, source, port, target,
      {input:flowInputPort(targetHandle), replaces:previous?.id})}))
    selectEdges(new Set())
  }

  const selectedEdge = selectedVisibleEdges.length === 1 ? selectedVisibleEdges[0] : undefined
  return <section className="flow-workspace" aria-label="流程图编辑器" onKeyDown={shortcuts}
    onPointerCancelCapture={() => {boxDrag.current = false}}>
    <div className="toolbar">
      <button type="button" disabled={!copyableNodes.length} onClick={copy}>复制</button>
      <button type="button" disabled={!hasClipboard} onClick={paste}>粘贴</button>
      <button type="button" className="danger" disabled={!canErase} onClick={erase}>删除</button>
      <button type="button" disabled={!selectedEdge} onClick={() => editDelay(selectedEdge?.id)}>连线延迟</button>
      <button type="button" disabled={!graph.edges.length} onClick={() => editDelay('all')}>批量延迟</button>
      <button type="button" aria-pressed={boxSelect} title="在画布空白处拖出选框，或按住 Shift 拖动"
        onClick={() => setBoxSelect(value => !value)}>框选</button>
      <button type="button" onClick={() => void flow.fitView({duration: 180, maxZoom: 1})}>适应视图</button>
      <button type="button" onClick={toggleFullViewport}>{fullViewport ? '退出全屏' : '画布全屏'}</button>
    </div>
    <div className="flow-surface">
      <NodePalette dragging={dragging} startDrag={startDrag} endDrag={() => setDragging(undefined)} add={add}/>
      <div className="flow-canvas" ref={surface} data-box-select={boxSelect}
        data-receiving={Boolean(dragging)} onDragOver={dragOver} onDrop={drop}>
        <FallbackEdgeMask id={fallbackMask} boxes={boxes}/>
        <EdgeRoutes.Provider value={routeLayout}>
          <ReactFlow<CanvasNode, CanvasEdge> nodes={nodes} edges={edges}
            nodeTypes={nodeTypes} edgeTypes={edgeTypes} defaultEdgeOptions={defaultEdgeOptions}
            onNodesChange={changeNodes} onNodeDragStop={flushPositions} onEdgesChange={changeEdges}
            onNodeClick={(_event, node) => onNodeClick(node.id)} onPaneClick={onPaneClick}
            onNodeDoubleClick={(_event, node) => inspect(node.id)}
            onEdgeDoubleClick={(_event, edge) => editDelay(edge.id)}
            onConnect={connect} onReconnect={(previous, connection) => connect(connection, previous)}
            isValidConnection={canConnect} deleteKeyCode={null} multiSelectionKeyCode={['Control', 'Shift']}
            selectionKeyCode="Shift" selectionOnDrag={boxSelect} selectionMode={SelectionMode.Partial}
            onSelectionStart={() => {boxDrag.current = true; selectEdges(new Set())}}
            onSelectionEnd={() => {boxDrag.current = false}}
            panOnDrag={boxSelect ? boxPanButtons : panButtons} minZoom={0.01} maxZoom={2} defaultViewport={initialViewport}
            aria-label="任务流程画布">
            <Background color="#334554" gap={24} size={1.2}/>
            <Controls showInteractive={false} showFitView={false} aria-label="画布缩放"/>
          </ReactFlow>
        </EdgeRoutes.Provider>
      </div>
    </div>
    {delayEditor && <FlowDelayDialog key={delayEditor} graph={graph} labels={labels} edgeId={delayEditor === 'all' ? undefined : delayEditor}
      update={next => setGraph(current => ({...current, edges:next}))} close={() => editDelay(undefined)}/>}
  </section>
}
