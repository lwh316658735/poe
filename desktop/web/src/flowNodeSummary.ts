import {affixCountEnabled, affixCountSummary} from './affixCount'
import {defaultTextMatchCount, itemDetectionCheckLabels, keyboardActions, num, object, rarities, rarityNames, str,
  type Fields, type Step, type Task} from './model'

export interface NodeSummaryContext {
  task: Pick<Task, 'loop_count' | 'start_position'>
  loopNumbers: ReadonlyMap<string, number>
  taskNames: ReadonlyMap<string, string>
}

function iterationCount(count: number) {
  return count === 0 ? '无限' : `${count} 次`
}

function reforgeSummary(params: Fields) {
  const include = object(params.include_affixes)
  if (Array.isArray(include.condition_groups)) return `${include.condition_groups.length} 组条件`
  const required = Array.isArray(params.include_affixes) ? params.include_affixes : include.and_affixes
  const total = num(params.total_affix_count)
  const parts: string[] = []
  if (Array.isArray(required) && required.length) parts.push(`必选 ${required.length}`)
  if (Array.isArray(include.or_affixes) && include.or_affixes.length) {
    parts.push(`可选 ${num(include.or_min_count, 1)}/${include.or_affixes.length}`)
  }
  if (Array.isArray(params.exclude_affixes) && params.exclude_affixes.length) parts.push(`排除 ${params.exclude_affixes.length}`)
  if (total > 0) parts.push(`总词缀 ${total}`)
  return parts.join(' / ') || '无词缀限制'
}

function signedOffset(value: number) {
  return value > 0 ? `+${value}` : String(value)
}

export function nodeSummary({type, params}: Step, context: NodeSummaryContext): string {
  switch (type) {
    case 'start': {
      const rounds = num(context.task.loop_count, 1)
      return rounds === 0 ? '无限轮次' : `${rounds} 轮`
    }
    case 'end': return '计 1 轮'
    case 'stop': return '结束整次运行'
    case 'continue': return '沿连线继续'
    case 'delay': return `${num(params.delay_ms)} 毫秒`
    case 'mouse_move': {
      if (params.type !== 'item') return `(${num(params.x)}, ${num(params.y)})`
      const item = str(params.item_name)
      if (!item) return '未选择物品'
      return params.check_quantity === true ? `${item} / 检查堆叠` : item
    }
    case 'use_item': {
      const item = str(params.item_name) || '未选择物品'
      const interval = typeof params.interval_ms === 'number' ? `${params.interval_ms} 毫秒` : '未填写间隔'
      return [item, interval, params.continuous_use_enabled === true ? '连用' : ''].filter(Boolean).join(' / ')
    }
    case 'click': {
      const button = str(params.click_type, '左键点击')
      return button === '左键点击' && params.check_item_picked === true ? '左键 / 检查拾起' : button.replace(/点击$/, '')
    }
    case 'keyboard': {
      const key = str(params.key).toUpperCase()
      const action = str(params.action, 'press')
      const label = Object.hasOwn(keyboardActions, action) ? keyboardActions[action] : '动作未设置'
      return key ? `${label} ${key}` : '未设置按键'
    }
    case 'place_item': return params.hold_shift === true ? 'Ctrl+Shift+左键' : 'Ctrl+左键'
    case 'loop_start': {
      if (params.legacy_empty === true) return '跳过空循环'
      const count = iterationCount(num(params.loop_count, 1))
      const interval = num(params.interval)
      return interval > 0 ? `${count} / 间隔 ${interval} 秒` : count
    }
    case 'loop_break': {
      const number = context.loopNumbers.get(str(params.loop_id))
      return number === undefined ? '未选择循环' : `循环 #${number}`
    }
    case 'item_detection': {
      if (params.legacy_empty === true) return '跳过空检测'
      const count = affixCountEnabled(params)
      const labels = Object.entries(itemDetectionCheckLabels)
        .filter(([key]) => params[key] === true && (!count || key !== 'rarity_check_enabled'))
        .map(([, label]) => label)
      if (count) labels.push(affixCountSummary(params))
      return labels.join(' / ') || '仅检测物品'
    }
    case 'item_detection_branch_start': return rarities(params.rarities).map(rarity => rarityNames[rarity]).join(' / ') || '未指定稀有度'
    case 'text_detection': return `至少命中 ${num(params.min_matches, defaultTextMatchCount)} 条`
    case 'reforge_item': return reforgeSummary(params)
    case 'reference_task': return context.taskNames.get(str(params.task_id)) || str(params.task_name) || str(params.task_id) || '未选择子任务'
    case 'move_to_inventory_start': {
      const [row, column] = context.task.start_position ?? [0, 0]
      const condition = params.condition_enabled === false ? '每次经过' : `轮次 ${str(params.comparison, '=')} ${num(params.round, 1)}`
      return `第 ${row + 1} 行第 ${column + 1} 列 / ${condition}`
    }
    case 'move_inventory_cells': return `横 ${signedOffset(num(params.dx_cells))} / 纵 ${signedOffset(num(params.dy_cells, 1))} 格`
    default: return ''
  }
}
