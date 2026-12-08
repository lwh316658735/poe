import {useMemo} from 'react'
import {Position, useInternalNodes, type Edge, type InternalNode} from '@xyflow/react'
import {routeEdges, type EdgeRouteInput, type NodeBounds} from './edgeRouting'
import {flowInputPort, type FlowNode} from './model'

function portPosition(node: InternalNode, id: string | null | undefined, type: 'source' | 'target') {
  const handle = node.internals.handleBounds?.[type]?.find(candidate => candidate.id === id)
  if (!handle) return undefined
  const origin = node.internals.positionAbsolute
  const left = origin.x + handle.x
  const top = origin.y + handle.y
  switch (handle.position) {
    case Position.Top: return {x:left + handle.width / 2, y:top}
    case Position.Bottom: return {x:left + handle.width / 2, y:top + handle.height}
    case Position.Right: return {x:left + handle.width, y:top + handle.height / 2}
    default: return {x:left, y:top + handle.height / 2}
  }
}

export function useFlowRoutes(nodes: readonly FlowNode[], edges: readonly Edge[]) {
  const nodeIds = useMemo(() => nodes.map(node => node.id), [nodes])
  const measured = useInternalNodes(nodeIds)

  return useMemo(() => {
    const order = new Map(nodeIds.map((id, index) => [id, index]))
    const byId = new Map(measured.map(node => [node.id, node]))
    const boxes = measured.flatMap<NodeBounds>(node => {
      const {width, height} = node.measured
      if (!width || !height) return []
      const {x, y} = node.internals.positionAbsolute
      return [{id:node.id, left:x, right:x + width, top:y, bottom:y + height}]
    })
    const endpoints = edges.flatMap<EdgeRouteInput>(edge => {
      const from = byId.get(edge.source)
      const to = byId.get(edge.target)
      if (!from || !to) return []
      const source = portPosition(from, edge.sourceHandle, 'source')
      const target = portPosition(to, edge.targetHandle, 'target')
      if (!source || !target) return []
      return [{id:edge.id, sourceId:edge.source, targetId:edge.target, source, target, targetSide:flowInputPort(edge.targetHandle),
        label:typeof edge.label === 'string' ? edge.label : undefined}]
    })
    endpoints.sort((a, b) => order.get(a.sourceId)! - order.get(b.sourceId)! || a.source.y - b.source.y || a.id.localeCompare(b.id))
    return {routes:routeEdges(endpoints, boxes), boxes}
  }, [nodeIds, measured, edges])
}
