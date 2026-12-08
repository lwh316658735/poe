import {makeNode, outputPorts} from './flowGraph'
import {rarities, type FlowEdge, type FlowGraph, type FlowNode, type Step} from './model'

const branchType = 'item_detection_branch_start'
const detectionType = 'item_detection'
const closing: Record<string, string> = {
  loop_start: 'loop_end', [detectionType]: 'item_detection_end', [branchType]: 'item_detection_branch_end',
}

interface LegacyNode { step: Step; children: LegacyNode[]; end?: Step }
interface LoopExit { loopId: string; next: string }

function readSequence(steps: Step[]): LegacyNode[] {
  let index = 0
  function read(parent?: string, depth = 0): {children: LegacyNode[]; end?: Step} {
    if (depth > 64) throw new Error(`第 ${index} 步的嵌套层级过深。`)
    const children: LegacyNode[] = []
    while (index < steps.length) {
      const step = steps[index++]
      if (!step || !step.params || typeof step.params !== 'object' || Array.isArray(step.params)) {
        throw new Error(`第 ${index} 步的参数格式无效。`)
      }
      if (parent && closing[parent] === step.type) return {children, end: step}
      const flowOnly = ['start', 'continue', 'loop_break', 'rarity_switch'].includes(step.type)
      if (flowOnly || !outputPorts(step.type).length || (step.type === branchType && parent !== detectionType)) {
        throw new Error(`第 ${index} 步无法转换（${step.type}）。`)
      }
      const content = Object.hasOwn(closing, step.type) ? read(step.type, depth + 1) : {children: []}
      children.push({step, ...content})
    }
    if (parent) throw new Error(`第 ${index} 步附近缺少「${closing[parent]}」边界。`)
    return {children}
  }
  return read().children
}

function effective(node: LegacyNode, ignoreDelay: boolean): boolean {
  if (node.step.enabled === false) return false
  const type = node.step.type
  if (type === 'delay') return !ignoreDelay
  return !Object.hasOwn(closing, type) || hasEffectiveChildren(node)
}

function hasEffectiveChildren(node: LegacyNode): boolean {
  const {type, params} = node.step
  return node.children.some(child => {
    if (type === detectionType && child.step.type === branchType && params.rarity_check_enabled !== true) return false
    return effective(child, type === 'loop_start')
  })
}

class Conversion {
  private nodes: FlowNode[] = []
  private edges: FlowEdge[] = []
  private stop?: string

  diagram(steps: LegacyNode[]): FlowGraph {
    const end = this.control('end', 0)
    this.control('start', 0, [{port: 'next', to: this.sequence(steps, end, 0)}])
    const top = this.nodes.at(-1)!.y
    return {version: 1, nodes: this.nodes.reverse().map(node => ({...node, y: node.y - top + 40})), edges: this.edges}
  }

  private place(node: FlowNode, lane: number): string {
    this.nodes.push({...node, x: 40 + lane * 270, y: -this.nodes.length * 210})
    return node.id
  }

  private control(type: string, lane: number, routes: {port: string; to: string}[] = [], params = {}): string {
    const node = makeNode(type, 0, 0)
    node.step.params = params
    for (const {port, to} of routes) this.connect(node.id, port, to)
    return this.place(node, lane)
  }

  private connect(from: string, port: string, to: string) {
    this.edges.push({from, port, to})
  }

  private sequence(steps: LegacyNode[], next: string, lane: number, loop?: LoopExit): string {
    for (let index = steps.length - 1; index >= 0; index--) next = this.step(steps[index], next, lane, loop)
    return next
  }

  private step(legacy: LegacyNode, next: string, lane: number, loop?: LoopExit): string {
    const {step, children, end} = legacy
    const node = makeNode(step.type, 0, 0)
    node.step = structuredClone(step)
    if (end) node.legacy_end = structuredClone(end)
    if (step.type === 'loop_start' || step.type === detectionType) {
      if (!hasEffectiveChildren(legacy)) node.step.params.legacy_empty = true
    }
    switch (step.type) {
      case 'loop_start':
        this.connect(node.id, 'body', this.sequence(children, node.id, lane + 1, {loopId: node.id, next}))
        this.connect(node.id, 'exit', next)
        break
      case detectionType:
        this.detection(node.id, children, next, lane, loop)
        break
      case 'reforge_item':
        this.connect(node.id, 'match', step.params.stop_on_match === false ? next : this.matchExit(lane, loop))
        this.connect(node.id, 'miss', next)
        break
      case branchType:
        this.connect(node.id, 'next', this.sequence(children, next, lane, loop))
        this.connect(node.id, 'skip', next)
        break
      default:
        this.connect(node.id, 'next', next)
    }
    return this.place(node, lane)
  }

  private matchExit(lane: number, loop?: LoopExit): string {
    if (loop) return this.control('loop_break', lane + 1, [{port: 'next', to: loop.next}], {loop_id: loop.loopId})
    this.stop ??= this.control('stop', lane + 1)
    return this.stop
  }

  private detection(id: string, children: LegacyNode[], next: string, lane: number, loop?: LoopExit) {
    const branches = children.filter(child => child.step.type === branchType)
    const shared = children.filter(child => child.step.type !== branchType)
    const assigned = new Set<string>()
    for (const [index, branch] of branches.entries()) {
      const keys = rarities(branch.step.params.rarities)
      if (!keys.length || keys.some(key => assigned.has(key)) || new Set(keys).size !== keys.length) {
        throw new Error(`第 ${branch.step.step ?? '未知'} 步的稀有度分支无效或重复。`)
      }
      const target = this.step({...branch, children:[...shared, ...branch.children]}, next, lane + index + 2, loop)
      for (const key of keys) {
        assigned.add(key)
        this.connect(id, key, target)
      }
    }
    this.connect(id, 'miss', next)
    this.connect(id, 'found', this.sequence(shared, next, lane + 1, loop))
  }
}

export function convertLegacy(steps: Step[]): FlowGraph {
  return new Conversion().diagram(readSequence(steps))
}
