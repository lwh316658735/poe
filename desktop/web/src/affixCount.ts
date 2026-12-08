import {object, type Fields} from './model'

export const affixCountMetrics = [
  {key:'prefix', label:'前缀数量', shortLabel:'前缀'},
  {key:'suffix', label:'后缀数量', shortLabel:'后缀'},
  {key:'total', label:'总词缀数量', shortLabel:'总数'},
] as const
export const affixCountOperators = ['==', '>=', '<=', '!='] as const
export const maxAffixCount = 2147483647

function validOperator(value: unknown): boolean {
  return affixCountOperators.some(op => op === value)
}

function validCount(value: unknown): value is number {
  return typeof value === 'number' && Number.isInteger(value) && value >= 0 && value <= maxAffixCount
}

export function affixCountEnabled(params: Fields) { return params.affix_count_check_enabled === true }

export function affixCountIssue(params: Fields): string | undefined {
  if (params.affix_count_check_enabled !== undefined && typeof params.affix_count_check_enabled !== 'boolean') {
    return '词缀数量检查开关无效。'
  }
  if (!affixCountEnabled(params)) return
  const mode = params.affix_count_mode
  if (mode !== undefined && mode !== 'all' && mode !== 'any') return '词缀数量的组合方式无效。'

  const conditions = object(params.affix_count_conditions)
  let enabled = false
  for (const {key, label} of affixCountMetrics) {
    if (!Object.hasOwn(conditions, key)) continue
    const rule = object(conditions[key])
    if (typeof rule.enabled !== 'boolean') return `「${label}」条件无效。`
    if (!rule.enabled) continue
    if (!validOperator(rule.op) || !validCount(rule.count)) return `请为「${label}」指定比较符和非负整数。`
    enabled = true
  }
  if (!enabled) return '请至少启用一项词缀数量条件。'
}

export function affixCountSummary(params: Fields): string {
  const conditions = object(params.affix_count_conditions)
  const labels = affixCountMetrics.flatMap(({key, shortLabel}) => {
    const rule = object(conditions[key])
    if (rule.enabled !== true) return []
    return [`${shortLabel} ${validOperator(rule.op) && validCount(rule.count) ? `${rule.op} ${rule.count}` : '待设置'}`]
  })
  if (!labels.length) return '词缀数量待设置'
  const mode = params.affix_count_mode === 'any' ? '任一满足' : '全部满足'
  return `${mode}（${labels.join('，')}）`
}
