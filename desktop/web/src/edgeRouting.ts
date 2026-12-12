import {type FlowInputPort} from './model'

interface Point { x: number; y: number }
interface Bounds { left: number; right: number; top: number; bottom: number }
export interface NodeBounds extends Bounds { id: string }
export interface EdgeRouteInput {
  id: string
  sourceId: string
  targetId: string
  source: Point
  target: Point
  targetSide: FlowInputPort
  label?: string
}
export interface EdgeRoute {
  source: Point
  target: Point
  path: string
  label?: Point
  selectedLabel: Point
}

interface Track { horizontal: boolean; fixed: number; low: number; high: number }
interface RouteGeometry { points: Point[]; tracks: Track[]; radius: number }
interface SearchArea { lanes?: Map<number, NodeBounds[]>[]; nodes: NodeBounds[]; padding: number; endpointLength: number }
type SegmentCheck = (a: Point, b: Point) => boolean

const distance = (a: Point, b: Point) => Math.abs(a.x - b.x) + Math.abs(a.y - b.y)
const directions = [[-1,0], [1,0], [0,-1], [0,1]] as const
export const edgeEndpointLength = 18
const compactEndpointLength = 8
const preferredNodeClearance = 14
const minimumNodeClearance = 5
const trackSpacing = 18
const narrowTrackSpacing = 8
const targetMergeLength = 24
const labelClearance = 3
const portSegmentClearance = 1

function trackBetween(a: Point, b: Point): Track {
  const horizontal = a.y === b.y
  const from = horizontal ? a.x : a.y
  const to = horizontal ? b.x : b.y
  return {horizontal, fixed: horizontal ? a.y : a.x, low: Math.min(from, to), high: Math.max(from, to)}
}

function segmentClear(a: Point, b: Point, boxes: NodeBounds[], endpoint?: string, destination?: string) {
  if (a.y === b.y) {
    return !boxes.some(box => box.id !== endpoint && box.id !== destination && a.y > box.top && a.y < box.bottom &&
      Math.max(a.x, b.x) > box.left && Math.min(a.x, b.x) < box.right)
  }
  return !boxes.some(box => box.id !== endpoint && box.id !== destination && a.x > box.left && a.x < box.right &&
    Math.max(a.y, b.y) > box.top && Math.min(a.y, b.y) < box.bottom)
}

// 正交网格中同一水平线或垂直线反复访问同一组障碍物。缓存仅在本次路由有效。
function laneClear(area: SearchArea, a: Point, b: Point) {
  if (!area.nodes.length) return true
  const lanes = area.lanes ??= [new Map(), new Map()]
  const horizontal = a.y === b.y
  const cache = lanes[horizontal ? 0 : 1]
  const at = horizontal ? a.y : a.x
  let candidates = cache.get(at)
  if (!candidates) {
    candidates = horizontal ? area.nodes.filter(box => at > box.top && at < box.bottom)
      : area.nodes.filter(box => at > box.left && at < box.right)
    cache.set(at, candidates)
  }
  return segmentClear(a, b, candidates)
}

function separated(a: Point, b: Point, tracks: readonly Track[], spacing: number) {
  if (!tracks.length) return true
  const candidate = trackBetween(a, b)
  return !tracks.some(track => track.horizontal === candidate.horizontal &&
    Math.abs(track.fixed - candidate.fixed) < spacing - 0.001 &&
    Math.min(track.high, candidate.high) > Math.max(track.low, candidate.low))
}

function routeLanes(start: Point, end: Point, boxes: NodeBounds[], tracks: readonly Track[], spacing: number) {
  const xs = new Set([start.x, end.x])
  const ys = new Set([start.y, end.y])
  for (const box of boxes) {
    xs.add(box.left).add(box.right)
    ys.add(box.top).add(box.bottom)
  }
  for (const {horizontal, fixed, low, high} of tracks) {
    const parallel = horizontal ? ys : xs
    const crossing = horizontal ? xs : ys
    parallel.add(fixed - spacing).add(fixed + spacing)
    crossing.add(low).add(high)
  }
  return {xs, ys}
}

function simpleRoute(start: Point, end: Point, xs: ReadonlySet<number>, ys: ReadonlySet<number>, clear: SegmentCheck): Point[] | undefined {
  const middle = (start.x + end.x) / 2
  let best: Point[] | undefined
  let bestLength = Infinity
  function consider(path: Point[]) {
    const length = distance(path[0], path[1]) + distance(path[1], path[2]) + distance(path[2], path[3])
    if (length >= bestLength || !path.slice(1).every((point, index) => clear(path[index], point))) return
    best = path
    bestLength = length
  }
  consider([start, {x:middle, y:start.y}, {x:middle, y:end.y}, end])
  if (best && bestLength === distance(start, end)) return best

  for (const x of xs) consider([start, {x, y:start.y}, {x, y:end.y}, end])
  for (const y of ys) consider([start, {x:start.x, y}, {x:end.x, y}, end])
  return best
}

function gridRoute(start: Point, end: Point, xLanes: ReadonlySet<number>, yLanes: ReadonlySet<number>, clear: SegmentCheck): Point[] | undefined {
  const xs = [...xLanes].sort((a,b) => a - b)
  const ys = [...yLanes].sort((a,b) => a - b)
  const pointAt = (id: number) => ({x:xs[id % xs.length], y:ys[Math.floor(id / xs.length)]})
  const first = ys.indexOf(start.y) * xs.length + xs.indexOf(start.x)
  const last = ys.indexOf(end.y) * xs.length + xs.indexOf(end.x)
  const previous = new Map<number, number>([[first, first]])
  const pending = [first]
  for (let i = 0; i < pending.length && !previous.has(last); i++) {
    const from = pending[i]
    const point = pointAt(from)
    for (const [dx, dy] of directions) {
      const x = from % xs.length + dx
      const y = Math.floor(from / xs.length) + dy
      if (x < 0 || y < 0 || x >= xs.length || y >= ys.length) continue
      const to = y * xs.length + x
      if (previous.has(to) || !clear(point, {x:xs[x], y:ys[y]})) continue
      previous.set(to, from)
      pending.push(to)
    }
  }
  if (!previous.has(last)) return undefined
  const route = [end]
  for (let id = last; id !== first;) {
    id = previous.get(id)!
    route.push(pointAt(id))
  }
  return route.reverse()
}

function targetApproach(target: Point, side: FlowInputPort, box: NodeBounds | undefined, length: number): Point {
  if (side === 'top') return {x:target.x, y:Math.min(target.y - length, box?.top ?? target.y)}
  if (side === 'bottom') return {x:target.x, y:Math.max(target.y + length, box?.bottom ?? target.y)}
  return {x:Math.min(target.x - length, box?.left ?? target.x), y:target.y}
}

function findRoute({source, target, sourceId, targetId, targetSide}: Omit<EdgeRouteInput, 'id' | 'label'>, area: SearchArea,
  tracks: readonly Track[], spacing: number): RouteGeometry | undefined {
  const {nodes, padding, endpointLength} = area
  if (targetSide === 'left' && source.y === target.y && source.x < target.x &&
    segmentClear(source, target, nodes, sourceId, targetId) && separated(source, target, tracks, spacing)) {
    return {points:[source, target], tracks:[trackBetween(source, target)], radius:0}
  }
  const sourceBox = nodes.find(box => box.id === sourceId)
  const targetBox = nodes.find(box => box.id === targetId)
  const endOfLead = {x:Math.max(source.x + endpointLength, sourceBox?.right ?? source.x), y:source.y}
  const startOfTail = targetApproach(target, targetSide, targetBox, endpointLength)
  if (!segmentClear(source, endOfLead, nodes, sourceId) || !segmentClear(startOfTail, target, nodes, targetId)) {
    return undefined
  }
  // Keep the middle of the route from turning around and retracing either port segment.
  const portSegments = [trackBetween(source, endOfLead), trackBetween(startOfTail, target)]
  const clear: SegmentCheck = (a, b) => laneClear(area, a, b) &&
    separated(a, b, portSegments, portSegmentClearance) && separated(a, b, tracks, spacing)
  const {xs, ys} = routeLanes(endOfLead, startOfTail, nodes, tracks, spacing)
  if (!nodes.length) {
    // Leave room for a detour around the port segments in the obstacle-free fallback.
    xs.add(Math.min(endOfLead.x, startOfTail.x) - endpointLength).add(Math.max(endOfLead.x, startOfTail.x) + endpointLength)
    ys.add(Math.min(endOfLead.y, startOfTail.y) - endpointLength).add(Math.max(endOfLead.y, startOfTail.y) + endpointLength)
  }
  const middle = simpleRoute(endOfLead, startOfTail, xs, ys, clear) ?? gridRoute(endOfLead, startOfTail, xs, ys, clear)
  if (!middle) return undefined
  const points = collapse([source, ...middle, target])
  if (points.length < 2) return undefined
  return {points, tracks: points.slice(1).map((point, index) => trackBetween(points[index], point)), radius: padding / 2}
}

function collapse(path: Point[]): Point[] {
  const result: Point[] = []
  for (const point of path) {
    const last = result.at(-1)
    if (last && distance(last, point) === 0) continue
    const prior = result.at(-2)
    if (prior && last &&
      ((prior.x === last.x && last.x === point.x) || (prior.y === last.y && last.y === point.y))) {
      result.pop()
      if (distance(prior, point) === 0) continue
    }
    result.push(point)
  }
  return result
}

function towards(point: Point, next: Point, amount: number) {
  const ratio = amount / distance(point, next)
  return `${point.x + (next.x - point.x) * ratio} ${point.y + (next.y - point.y) * ratio}`
}

function edgePath({points, radius}: RouteGeometry) {
  const first = points[0]
  let path = `M ${first.x} ${first.y}`
  for (let index = 1; index < points.length; index++) {
    const previous = points[index - 1], current = points[index], next = points[index + 1]
    const length = distance(previous, current)
    if (!next || !radius) path += ` L ${current.x} ${current.y}`
    else {
      const turn = Math.min(radius, length / 2, distance(current, next) / 2)
      path += ` L ${towards(current, previous, turn)} Q ${current.x} ${current.y} ${towards(current, next, turn)}`
    }
  }
  return path
}

export function fallbackEdgePath(source: Point, target: Point, targetSide: FlowInputPort) {
  const geometry = findRoute({sourceId:'', targetId:'', source, target, targetSide},
    {nodes:[], padding:preferredNodeClearance, endpointLength:edgeEndpointLength}, [], 0)
  if (!geometry) return undefined
  const longest = geometry.tracks.reduce((best, track) => track.high - track.low > best.high - best.low ? track : best)
  const label = pointOn(longest, (longest.low + longest.high) / 2)
  return {path:edgePath(geometry), label}
}

function routeAroundNodes(edge: EdgeRouteInput, areas: SearchArea[], tracks: Track[]) {
  for (const spacing of tracks.length ? [trackSpacing, narrowTrackSpacing, 0] : [0]) {
    const reserved = spacing ? tracks : []
    for (const area of areas) {
      const route = findRoute(edge, area, reserved, spacing)
      if (route) return route
    }
  }
}

interface Reservation { targetId: string; targetSide: FlowInputPort; tracks: Track[] }

function relatedTracks(previous: Set<Reservation>, {targetId, targetSide, target}: EdgeRouteInput) {
  return [...previous].flatMap(reservation => reservation.tracks.flatMap((track, index, tracks) => {
    if (reservation.targetId !== targetId || reservation.targetSide !== targetSide || index !== tracks.length - 1) return [track]
    if (targetSide === 'bottom') {
      const low = target.y + targetMergeLength
      return low < track.high ? [{...track, low}] : []
    }
    const high = (targetSide === 'left' ? target.x : target.y) - targetMergeLength
    return track.low < high ? [{...track, high}] : []
  }))
}

function pointOn(track: Track, coordinate: number): Point {
  return track.horizontal ? {x:coordinate, y:track.fixed} : {x:track.fixed, y:coordinate}
}

function labelCenter(track: Track, width: number, height: number, obstacles: Bounds[]) {
  const middle = (track.low + track.high) / 2
  const inset = Math.min(8, (track.high - track.low) / 4)
  const end = track.high - inset
  const along = (track.horizontal ? width : height) / 2 + labelClearance
  const across = (track.horizontal ? height : width) / 2 + labelClearance
  const blocked = obstacles.flatMap(box => {
    const [near, far] = track.horizontal ? [box.top, box.bottom] : [box.left, box.right]
    if (track.fixed <= near - across || track.fixed >= far + across) return []
    return track.horizontal ? [[box.left - along, box.right + along]] : [[box.top - along, box.bottom + along]]
  }).sort((a, b) => a[0] - b[0])

  let start = track.low + inset
  let best: number | undefined
  function consider(finish: number) {
    if (finish < start) return
    const center = Math.min(finish, Math.max(start, middle))
    if (best === undefined || Math.abs(center - middle) < Math.abs(best - middle)) best = center
  }
  for (const [before, after] of blocked) {
    if (after <= start) continue
    if (before >= end) break
    consider(before)
    start = Math.max(start, after)
    if (start > end) break
  }
  consider(end)
  return best === undefined ? undefined : pointOn(track, best)
}

function placeLabel(text: string, tracks: Track[], obstacles: Bounds[]) {
  const width = text.length * 8 + 8
  const height = 20
  const length = (track: Track) => track.high - track.low
  const fitsHorizontally = (track: Track) => track.horizontal && length(track) >= width
  const ordered = [...tracks].sort((a, b) => Number(fitsHorizontally(b)) - Number(fitsHorizontally(a)) || length(b) - length(a))
  const first = ordered[0]
  const fallback = pointOn(first, (first.low + first.high) / 2)
  for (const track of ordered) {
    const center = labelCenter(track, width, height, obstacles)
    if (!center) continue
    const {x, y} = center
    obstacles.push({left:x - width / 2, right:x + width / 2, top:y - height / 2, bottom:y + height / 2})
    return {center, fallback}
  }
  return {center:undefined, fallback}
}

// Process in source node and port order to keep lane assignments stable across renders.
export function routeEdges(edges: readonly EdgeRouteInput[], boxes: NodeBounds[]): ReadonlyMap<string, EdgeRoute> {
  const areas: SearchArea[] = [
    {padding:preferredNodeClearance, endpointLength:edgeEndpointLength},
    {padding:minimumNodeClearance, endpointLength:edgeEndpointLength},
    {padding:minimumNodeClearance, endpointLength:compactEndpointLength},
  ].map(area => ({...area, nodes: boxes.map(box => ({...box,
    left:box.left - area.padding, right:box.right + area.padding, top:box.top - area.padding, bottom:box.bottom + area.padding}))}))
  const bySource = new Map<string, Reservation[]>()
  const byTarget = new Map<string, Reservation[]>()
  const labelObstacles: Bounds[] = [...boxes]
  const routes = new Map<string, EdgeRoute>()
  for (const edge of edges) {
    const outgoing = bySource.get(edge.sourceId) ?? []
    const incoming = byTarget.get(edge.targetId) ?? []
    const tracks = relatedTracks(new Set([...outgoing, ...incoming]), edge)
    const geometry = routeAroundNodes(edge, areas, tracks)
    if (!geometry) continue
    const reservation = {targetId:edge.targetId, targetSide:edge.targetSide, tracks:geometry.tracks}
    outgoing.push(reservation)
    incoming.push(reservation)
    bySource.set(edge.sourceId, outgoing)
    byTarget.set(edge.targetId, incoming)
    const label = edge.label ? placeLabel(edge.label, geometry.tracks, labelObstacles) : undefined
    routes.set(edge.id, {source:edge.source, target:edge.target, path:edgePath(geometry),
      label:label?.center, selectedLabel:label?.fallback ?? edge.source})
  }
  return routes
}
