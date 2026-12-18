export type Fields = Record<string, unknown>
export type Kind = 'left' | 'right' | 'timing' | 'reforge'
export type Rarity = 'normal' | 'magic' | 'rare' | 'unique'
export type Document = 'coordinates' | 'timing' | 'reforge' | 'inventory'
export interface Job { kind: Kind; id: string; stopping?: boolean }
export interface Runtime { running: Job[] }
export interface OcrReading {
  status: string
  raw?: string
  value: number | null
  maximum: number | null
  percent: number | null
  action: string
  key: string
  cooldownMs: number
  lastSentAt?: number
  score?: number | null
}
export interface OcrState {
  mode: 'idle' | 'calibrating' | 'running' | 'paused'
  startFailed?: boolean
  message: string
  timestamp: number
  expiryMs?: number
  readings: (OcrReading | null)[]
}
export interface Game {
  available: boolean
  foreground: boolean
  width: number
  height: number
  resolution?: string
  mouse_inside?: boolean
  x?: number
  y?: number
}
export interface Step extends Fields {
  type: string
  step?: number
  params: Fields
  enabled?: boolean
  description?: string
}
export interface FlowNode extends Fields {
  id: string
  x: number
  y: number
  step: Step
}
export type FlowInputPort = keyof typeof flowInputLabels
export interface FlowEdge extends Fields { from: string; port: string; to: string; delay_ms?: number; target_port?: FlowInputPort }
export interface FlowGraph extends Fields {
  version: 1 | 2
  nodes: FlowNode[]
  edges: FlowEdge[]
  max_steps?: number
}
export interface Inventory extends Fields {
  width: number
  height: number
  cell_size: number
  first_slot_x: number
  first_slot_y: number
}
export interface Task extends Fields {
  id: string
  name: string
  loop_count: number
  interval: number
  resolution?: string
  description?: string
  is_subtask?: boolean
  execution_steps: Step[]
  flow_graph?: FlowGraph
  inventory_config?: Inventory
  start_position?: [number, number]
}
export interface Timing extends Fields { id: number; key: string; interval: number; active: boolean }
export interface TaskIndex<T> extends Fields { task_counter: number; tasks: Record<string, T> }
export type ConfigName = Document | 'settings'
export type Edit = {version: number} & (
  | {op: 'put'; id: string; value: Task | Timing}
  | {op: 'remove'; id: string}
  | {op: 'put' | 'remove'; id: string; resolution: string; initial?: object; value?: number[]}
  | {op: 'clear'}
  | {op: 'replace'; value: Inventory}
)
export interface State {
  ocr: OcrState
  versions: Record<ConfigName, number>
  shortcutsAvailable: boolean
  settings: Fields
  coordinates: Record<string, Record<string, unknown>>
  timing: TaskIndex<Timing>
  reforge: TaskIndex<Task>
  inventory: Inventory
  runtime: Runtime
  window: Game
  selectedTask: string
}

export const rarityNames: Record<Rarity, string> = {normal: '普通', magic: '魔法', rare: '稀有', unique: '传奇'}
export const flowInputLabels = {left: '左侧', top: '上方', bottom: '下方'}
export function isFlowInputPort(value: unknown): value is FlowInputPort {
  return typeof value === 'string' && Object.hasOwn(flowInputLabels, value)
}
export function flowInputPort(value: unknown): FlowInputPort {
  return isFlowInputPort(value) ? value : 'left'
}
export const itemDetectionCheckLabels = {
  corruption_check_enabled: '检查腐化',
  unidentified_check_enabled: '检查未鉴定',
  rarity_check_enabled: '检查稀有度',
}
export const keyboardActions: Record<string, string> = {press: '完整按键', keydown: '按住', keyup: '松开'}
export const defaultUseItemIntervalMs = 50
export const maxUseItemIntervalMs = 2147483647
export const defaultTextMatchCount = 1
export const maxTextMatchCount = 2147483647
export const typeNames: Record<string, string> = {
  mouse_move: '鼠标移动', use_item: '使用物品', click: '鼠标点击', keyboard: '键盘操作',
  clear_clipboard: '清空剪贴板', place_item: '放置物品', loop_start: '循环', item_detection: '物品检测',
  text_detection: '文本检测', item_detection_branch_start: '稀有度分支', reforge_item: '洗练条件', reference_task: '引用子任务',
  move_to_inventory_start: '移动到起始位置', move_inventory_cells: '移动单元格',
  start: '开始', end: '结束本轮', stop: '停止任务', continue: '继续流程', loop_break: '退出循环', delay: '延迟',
}

export function object(value: unknown): Fields {
  return value && typeof value === 'object' && !Array.isArray(value) ? value as Fields : {}
}
export function str(value: unknown, fallback = '') { return typeof value === 'string' ? value : fallback }
export function num(value: unknown, fallback = 0) {
  const parsed = typeof value === 'number' || typeof value === 'string' && value.trim() ? Number(value) : NaN
  return Number.isFinite(parsed) ? parsed : fallback
}
export function list(value: unknown) { return Array.isArray(value) ? value.map(item => String(item)) : [] }
export function rarities(value: unknown) {
  return list(value).filter((item): item is Rarity => Object.hasOwn(rarityNames, item))
}
export function isRunning(state: Runtime, kind: Kind, id?: string) {
  return state.running.some(job => job.kind === kind && (id === undefined || job.id === id))
}
export function allocate<T>(doc: TaskIndex<T>) {
  let id = Math.max(0, num(doc.task_counter))
  do { id++ } while (Object.hasOwn(doc.tasks, id))
  return id
}
