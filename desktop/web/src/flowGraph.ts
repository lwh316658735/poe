import portDefinitions from '../../workflow-ports.json'
import {affixCountEnabled, affixCountIssue} from './affixCount'
import {isEdgeDelay} from './flowDelay'
import {nodeSummary} from './flowNodeSummary'
import {defaultTextMatchCount, defaultUseItemIntervalMs, flowInputPort, maxTextMatchCount, maxUseItemIntervalMs, rarityNames, str, typeNames,
  type FlowEdge, type FlowGraph, type FlowInputPort, type FlowNode, type Step, type Task} from './model'

const definitions: Record<string, {required: string[]; optional?: string[]; affix_count?: string[]; removed?: string}> = portDefinitions
const affixCountPorts = portDefinitions.item_detection.affix_count
export const maxCycleLimit = 2147483647

const portNames: Record<string, string> = {
  next: '下一步', body: '进入循环', exit: '循环结束', skip: '跳过分支', found: '找到物品',
  hit: '命中', miss: '未命中', match: '匹配', corrupted: '已腐化', unidentified: '未鉴定', ...rarityNames,
  affix_match: '词缀数量命中', affix_miss: '词缀数量未命中', affix_skip: '跳过词缀检查',
}

const defaults: Record<string, Step['params']> = {
  mouse_move: {type: 'coordinate', x: 0, y: 0}, click: {click_type: '左键点击'},
  use_item: {item_name: '', interval_ms: defaultUseItemIntervalMs, continuous_use_enabled: false},
  place_item: {hold_shift: false},
  keyboard: {key: 'a', action: 'press'}, loop_start: {loop_count: 1, interval: 0},
  item_detection: {rarity_check_enabled: false, unidentified_check_enabled: false, corruption_check_enabled: false,
    affix_count_check_enabled: false, clear_clipboard_before_copy: false},
  text_detection: {match_text: '', min_matches: defaultTextMatchCount},
  reforge_item: {include_affixes: {and_affixes: [], or_affixes: [], or_min_count: 1}, exclude_affixes: [],
    clear_clipboard_before_copy: true},
  move_to_inventory_start: {condition_enabled: true, comparison: '=', round: 1},
  move_inventory_cells: {dx_cells: 0, dy_cells: 1},
}

export const removedNodeLabel = (type: string) => definitions[type]?.removed
export const isFixedNode = (type: string) => type === 'start'
export const canAddNode = (type: string) => !isFixedNode(type) && !['delay', 'continue', 'item_detection_branch_start'].includes(type) &&
  Object.hasOwn(definitions, type) && !removedNodeLabel(type)
export const isTerminal = (type: string) => type === 'end' || type === 'stop'
export const outputPorts = (type: string) => {
  const definition = definitions[type]
  return definition ? [...definition.required, ...(definition.optional ?? []), ...(definition.affix_count ?? [])] : []
}

type ConnectedPorts = Pick<ReadonlySet<string>, 'has'>

export function portLabel(node: FlowNode | undefined, port: string) {
  if (port === 'next' && node?.step.type === 'move_to_inventory_start' && node.step.params.condition_enabled !== false) return '忽略命中'
  return portNames[port]
}

function dormantPort(node: FlowNode, port: string) {
  const {type, params} = node.step
  if (type !== 'item_detection') return false
  if (port === 'corrupted') return params.corruption_check_enabled !== true
  if (port === 'unidentified') return params.unidentified_check_enabled !== true
  const count = affixCountEnabled(params)
  if (port === 'found') return count || params.rarity_check_enabled === true
  if (Object.hasOwn(rarityNames, port)) return count || params.rarity_check_enabled !== true
  return affixCountPorts.includes(port) && !count
}

function executionPortActive(node: FlowNode, port: string) {
  if (node.step.type !== 'item_detection' || port === 'miss') return true
  return node.step.enabled !== false && node.step.params.legacy_empty !== true && !dormantPort(node, port)
}

export function hiddenRarityPort(node: FlowNode, port: string) {
  return Object.hasOwn(rarityNames, port) && dormantPort(node, port)
}

export function visibleOutputPorts(node: FlowNode, connected: ConnectedPorts) {
  const ports = outputPorts(node.step.type)
  if (node.step.type === 'item_detection') {
    return ports.filter(port => !hiddenRarityPort(node, port) &&
      (!dormantPort(node, port) || connected.has(port) || (port === 'found' && !affixCountEnabled(node.step.params))))
  }
  if (node.step.type !== 'move_to_inventory_start' || node.step.params.condition_enabled !== false) return ports
  return ports.filter(port => port === 'next' || connected.has(port))
}

export function portLocked(node: FlowNode, port: string, connected: ConnectedPorts) {
  if (node.step.type === 'item_detection') return dormantPort(node, port)
  if (node.step.type !== 'move_to_inventory_start') return false
  if (port === 'next') return connected.has('hit') || connected.has('miss')
  return node.step.params.condition_enabled === false || connected.has('next')
}

export const edgeKey = ({from, port}: FlowEdge) => JSON.stringify([from, port])
function nodeName(node: FlowNode) {
  const {type, description} = node.step
  return typeNames[type] || removedNodeLabel(type) || description || type
}

export function flowNodeLabels(nodes: readonly FlowNode[], task: Pick<Task, 'loop_count' | 'start_position'>,
  subtasks: readonly Task[]): ReadonlyMap<string, string> {
  const loopNumbers = new Map<string, number>()
  nodes.forEach(({id, step}, index) => { if (step.type === 'loop_start') loopNumbers.set(id, index + 1) })
  const taskNames = new Map(subtasks.map(({id, name}) => [id, name]))
  const context = {task, loopNumbers, taskNames}
  return new Map(nodes.map(node => {
    const name = nodeName(node)
    const summary = nodeSummary(node.step, context)
    return [node.id, summary ? `${name} · ${summary}` : name]
  }))
}

export function makeNode(type: string, x: number, y: number): FlowNode {
  return {id: crypto.randomUUID(), x, y,
    step: {type, enabled: true, params: structuredClone(defaults[type] ?? {}), description: typeNames[type]}}
}

export function emptyGraph(): FlowGraph {
  const start = makeNode('start', 40, 40)
  const end = makeNode('end', 300, 40)
  return {version: 2, nodes: [start, end], edges: [{from: start.id, port: 'next', to: end.id}]}
}

export function ensureEndNode(graph: FlowGraph): FlowGraph {
  if (graph.nodes.some(node => node.step.type === 'end')) return graph
  const right = graph.nodes.reduce((position, node) => Math.max(position, node.x + 260), 300)
  const y = graph.nodes.find(node => node.step.type === 'start')?.y ?? 40
  return {...graph, nodes:[...graph.nodes, makeNode('end', right, y)]}
}

export function setDestination(edges: FlowEdge[], from: string, port: string, to: string,
  {input, replaces}: {input?: FlowInputPort; replaces?: string} = {}): FlowEdge[] {
  const previous = edges.find(edge => edge.from === from && edge.port === port)
  const moved = replaces === undefined ? undefined : edges.find(edge => edgeKey(edge) === replaces)
  const others = edges.filter(edge => edge !== previous && edge !== moved)
  if (!to) return others
  const next = {...(moved ?? previous), from, port, to}
  const targetPort = input ?? flowInputPort(next.target_port)
  if (targetPort === 'left') delete next.target_port
  else next.target_port = targetPort
  return [...others, next]
}

export function deletableNodeIds(nodes: readonly FlowNode[], ids: ReadonlySet<string>): Set<string> {
  const active = new Set(nodes.filter(node => !isFixedNode(node.step.type) && ids.has(node.id)).map(node => node.id))
  const endings = nodes.filter(node => node.step.type === 'end')
  if (endings.length && endings.every(node => active.has(node.id))) active.delete(endings[0].id)
  return active
}

export function removeNodes(graph: FlowGraph, ids: ReadonlySet<string>): FlowGraph {
  const active = deletableNodeIds(graph.nodes, ids)
  if (!active.size) return graph
  return {...graph, nodes: graph.nodes.filter(node => !active.has(node.id)),
    edges: graph.edges.filter(edge => !active.has(edge.from) && !active.has(edge.to))}
}

export type FlowClipboard = Pick<FlowGraph, 'nodes' | 'edges'>

export function pasteNodes(graph: FlowGraph, clipboard: FlowClipboard, x: number, y: number): FlowGraph {
  if (!clipboard.nodes.length) return graph
  const ids = new Map(clipboard.nodes.map(node => [node.id, crypto.randomUUID()]))
  const first = clipboard.nodes[0]
  const nodes = clipboard.nodes.map(original => {
    const node = structuredClone(original)
    const params = node.step.params
    const loop = ids.get(str(params.loop_id))
    if (loop) params.loop_id = loop
    return {...node, id: ids.get(node.id)!, x: x + node.x - first.x, y: y + node.y - first.y}
  })
  const edges = clipboard.edges.map(edge => ({...structuredClone(edge), from: ids.get(edge.from)!, to: ids.get(edge.to)!}))
  return {...graph, nodes: [...graph.nodes, ...nodes], edges: [...graph.edges, ...edges]}
}

export interface FlowIssue { message: string; nodeId?: string }

export interface FlowTopology { reachable: ReadonlySet<string>; cyclic: boolean }

export function analyzeFlowTopology(nodes: readonly FlowNode[], edges: readonly FlowEdge[]): FlowTopology {
  const start = nodes.find(node => node.step.type === 'start')?.id
  if (!start) return {reachable: new Set(), cyclic: false}
  const byId = new Map(nodes.map(node => [node.id, node]))
  const exits = new Map<string, string[]>()
  for (const {from, to, port} of edges) {
    const node = byId.get(from)
    if (node && !executionPortActive(node, port)) continue
    const routes = exits.get(from)
    if (routes) routes.push(to)
    else exits.set(from, [to])
  }
  const incoming = new Map([[start, 0]])
  const pending = [start]
  for (let i = 0; i < pending.length; i++) {
    for (const to of exits.get(pending[i]) ?? []) {
      const count = incoming.get(to)
      if (count === undefined) pending.push(to)
      incoming.set(to, (count ?? 0) + 1)
    }
  }
  const ordered = incoming.get(start) === 0 ? [start] : []
  for (let i = 0; i < ordered.length; i++) {
    for (const to of exits.get(ordered[i]) ?? []) {
      const left = incoming.get(to)! - 1
      incoming.set(to, left)
      if (left === 0) ordered.push(to)
    }
  }
  return {reachable: new Set(pending), cyclic: ordered.length !== pending.length}
}

function inventoryStartExitIssue(node: FlowNode, ports?: ConnectedPorts): string | undefined {
  const common = ports?.has('next')
  const hit = ports?.has('hit')
  const miss = ports?.has('miss')
  if (common && (hit || miss)) return '「忽略命中」和「命中／未命中」只能选一种接法。'
  if (common) return
  if (node.step.params.condition_enabled === false) return '关闭轮次判断后请使用「下一步」出口。'
  if (!hit || !miss) return '请连接「命中」和「未命中」出口，或连接共用的「忽略命中」出口。'
}

function useItemIssue(node: FlowNode, byId: ReadonlyMap<string, FlowNode>,
  exits: ReadonlyMap<string, Map<string, string>>): FlowIssue | undefined {
  const {item_name, interval_ms, continuous_use_enabled} = node.step.params
  if (!str(item_name).trim()) return {message: '请选择要使用的物品。', nodeId: node.id}
  if (typeof interval_ms !== 'number' || !Number.isInteger(interval_ms) || interval_ms < 0 || interval_ms > maxUseItemIntervalMs) {
    return {message: '使用物品的步骤间隔必须是有效的非负整数毫秒。', nodeId: node.id}
  }
  if (continuous_use_enabled !== undefined && typeof continuous_use_enabled !== 'boolean') {
    return {message: '使用物品的连用模式开关无效。', nodeId: node.id}
  }
  if (!continuous_use_enabled) return
  const check = byId.get(exits.get(node.id)?.get('next') ?? '')
  if (!check || check.step.type !== 'reforge_item' || check.step.enabled === false) {
    return {message: '连用模式的「下一步」需要连接到已启用的洗练条件。', nodeId: node.id}
  }
  const routes = exits.get(check.id)
  if (routes?.get('miss') !== node.id) {
    return {message: '洗练条件的「未命中」需要连回同一个使用物品节点。', nodeId: check.id}
  }
  const match = routes.get('match')
  if (!match || match === node.id || match === check.id) {
    return {message: '洗练条件的「匹配」需要连到连用回路之外。', nodeId: check.id}
  }
}

function checkNodes(nodes: FlowNode[], exits: Map<string, Map<string, string>>, reachable: ReadonlySet<string>): FlowIssue | undefined {
  const byId = new Map(nodes.map(node => [node.id, node]))
  for (const node of nodes) {
    if (!reachable.has(node.id)) continue
    const {type, params, enabled} = node.step
    const name = nodeName(node)
    const definition = definitions[type]
    if (!definition) return {message: `不支持节点「${name}」。`, nodeId: node.id}
    const routes = exits.get(node.id)
    if (type === 'move_to_inventory_start') {
      const message = inventoryStartExitIssue(node, routes)
      if (message) return {message, nodeId: node.id}
    }
    if (type === 'use_item' && enabled !== false) {
      const issue = useItemIssue(node, byId, exits)
      if (issue) return issue
    }
    if (type === 'item_detection' && enabled !== false && params.legacy_empty !== true) {
      const message = affixCountIssue(params)
      if (message) return {message, nodeId: node.id}
    }
    if (type === 'text_detection') {
      if (params.match_text !== undefined && typeof params.match_text !== 'string') {
        return {message: '文本检测的匹配文本格式无效。', nodeId: node.id}
      }
      const count = params.min_matches === undefined ? defaultTextMatchCount : params.min_matches
      if (typeof count !== 'number' || !Number.isInteger(count) || count < 1 || count > maxTextMatchCount) {
        return {message: '文本检测的最少命中条数须为正整数。', nodeId: node.id}
      }
    }
    const required = [...definition.required, ...(definition.affix_count ?? [])]
    const port = required.find(key => executionPortActive(node, key) && !routes?.has(key))
    if (port) return {message: `请连接「${name}」的「${portLabel(node, port)}」出口。`, nodeId: node.id}
    if (type === 'loop_break' && byId.get(str(params.loop_id))?.step.type !== 'loop_start') {
      return {message: '请选择要退出的循环节点。', nodeId: node.id}
    }
  }
}

export function validateGraph(graph: FlowGraph, {reachable, cyclic}: FlowTopology): FlowIssue | undefined {
  const removed = graph.nodes.find(node => reachable.has(node.id) && removedNodeLabel(node.step.type))
  if (removed) return {message: `请先替换旧节点「${nodeName(removed)}」。`, nodeId: removed.id}
  const entries = graph.nodes.filter(node => node.step.type === 'start')
  if (entries.length !== 1) return {message: '流程图需要一个开始节点。'}
  if (!graph.nodes.some(node => node.step.type === 'end')) return {message: '流程图至少需要一个结束本轮节点。'}
  const byId = new Map(graph.nodes.map(node => [node.id, node]))
  const exits = new Map<string, Map<string, string>>()
  for (const edge of graph.edges) {
    const from = byId.get(edge.from)
    if (!from || !byId.has(edge.to) || edge.to === entries[0].id || !outputPorts(from.step.type).includes(edge.port)) {
      return {message: '存在无效连线，请检查连线两端。', nodeId: from?.id}
    }
    if (reachable.has(from.id) && executionPortActive(from, edge.port) && edge.delay_ms !== undefined && !isEdgeDelay(edge.delay_ms)) {
      return {message: '连线延迟需要填写有效的正数毫秒。', nodeId: from.id}
    }
    const ports = exits.get(edge.from) ?? new Map<string, string>()
    if (ports.has(edge.port)) return {message: '同一个出口只能连接一个目标。', nodeId: from.id}
    ports.set(edge.port, edge.to)
    exits.set(edge.from, ports)
  }
  const issue = checkNodes(graph.nodes, exits, reachable)
  if (issue || !cyclic) return issue
  const limit = graph.max_steps
  if (limit === undefined || !Number.isInteger(limit) || limit < 1 || limit > maxCycleLimit) {
    return {message: '该流程含有回路，请填写正整数回路次数上限。'}
  }
}
