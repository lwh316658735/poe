import {num, type FlowEdge, type FlowGraph, type FlowNode} from './model'

export const maxEdgeDelayMs = 2147483647

export function isEdgeDelay(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value > 0 && value <= maxEdgeDelayMs
}

export function withEdgeDelay(edge: FlowEdge, delay?: number): FlowEdge {
  const next = {...edge}
  if (delay === undefined) delete next.delay_ms
  else next.delay_ms = delay
  return next
}

function addLegacyDelay(edge: FlowEdge, duration: number): FlowEdge {
  if (!duration) return withEdgeDelay(edge)
  if (!isEdgeDelay(duration)) throw new Error('旧延迟超出连线可设置的范围。')
  return withEdgeDelay(edge, duration)
}

function legacyDuration(node: FlowNode): number {
  return node.step.enabled === false ? 0 : Math.max(0, num(node.step.params.delay_ms))
}

function keepDelayPositions(graph: FlowGraph, delays: Map<string, FlowNode>): FlowGraph {
  // Preserve the return targets of older protected cycles when moving their delays to edges.
  const nodes = graph.nodes.map(node => {
    if (!delays.has(node.id)) return node
    const {delay_ms: _duration, ...params} = node.step.params
    return {...node, step:{...node.step, type:'continue', description:'继续流程', params}}
  })
  const edges = graph.edges.map(edge => {
    const source = delays.get(edge.from)
    return source ? addLegacyDelay(edge, legacyDuration(source) + (edge.delay_ms ?? 0)) : edge
  })
  return {...graph, version:2, nodes, edges}
}

export function migrateGraphDelays(graph: FlowGraph): FlowGraph {
  const delays = new Map(graph.nodes.filter(node => node.step.type === 'delay').map(node => [node.id, node]))
  if (!delays.size) return graph.version === 2 ? graph : {...graph, version:2}
  if (graph.max_steps !== undefined) return keepDelayPositions(graph, delays)

  const outgoing = new Map(graph.edges.filter(edge => edge.port === 'next').map(edge => [edge.from, edge]))
  const edges = graph.edges.filter(edge => !delays.has(edge.from)).map(edge => {
    let to = edge.to
    let targetPort = edge.target_port
    let duration = edge.delay_ms ?? 0
    const visited = new Set<string>()
    for (let delay = delays.get(to); delay; delay = delays.get(to)) {
      const following = outgoing.get(to)
      if (!following || visited.has(to)) throw new Error('旧延迟节点的出口无效，无法转换成连线延迟。')
      visited.add(to)
      duration += legacyDuration(delay) + (following.delay_ms ?? 0)
      to = following.to
      targetPort = following.target_port
    }
    return to === edge.to ? edge : addLegacyDelay({...edge, to, target_port:targetPort}, duration)
  })
  return {...graph, version:2, nodes:graph.nodes.filter(node => !delays.has(node.id)), edges}
}
