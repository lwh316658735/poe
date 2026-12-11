import snapshot from './resourceDatSchemaSnapshot.json'

export type DatColumnKind = 'text' | 'int' | 'uint' | 'float' | 'boolean' | 'foreign'
export type DatColumn = {
  name?: string
  label: string
  offset: number
  kind: DatColumnKind
  bytes?: number
  array?: boolean
  reference?: 'itemClasses'
}

export type DatSchema = {rowWidth: number; columns: DatColumn[]}
type SnapshotColumn = [name: string, offset: number, kind: DatColumnKind, bytes: number, array: boolean]
type SnapshotTable = [rowWidth: number, columns: SnapshotColumn[]]

const tables = snapshot.tables as unknown as Record<string, SnapshotTable>

const commonLabels: Record<string, string> = {
  Id:'ID', Name:'名称', Description:'说明', DisplayedName:'显示名称', Title:'标题', Text:'文本',
  DisplayString:'显示文本', Level:'等级', Type:'类型', Icon_DDSFile:'图标路径',
}

// These labels and their order apply to the most frequently opened tables.
const preferredLabels: Record<string, Record<string, string>> = {
  baseitemtypes: {
    Name:'物品名称', ItemClassesKey:'物品类别', DropLevel:'掉落等级', Width:'格宽',
    Height:'格高', Id:'底材标识', InheritsFrom:'继承类型',
  },
  mods: {
    Name:'词缀名称', Id:'ID', Level:'所需等级', Domain:'适用域编号', GenerationType:'生成类型编号',
    StatsKey1:'属性 1 行', Stat1Min:'属性 1 最小值', Stat1Max:'属性 1 最大值',
    StatsKey2:'属性 2 行', Stat2Min:'属性 2 最小值', Stat2Max:'属性 2 最大值',
    StatsKey3:'属性 3 行', Stat3Min:'属性 3 最小值', Stat3Max:'属性 3 最大值',
    StatsKey4:'属性 4 行', Stat4Min:'属性 4 最小值', Stat4Max:'属性 4 最大值',
    StatsKey5:'属性 5 行', Stat5Min:'属性 5 最小值', Stat5Max:'属性 5 最大值',
    StatsKey6:'属性 6 行', Stat6Min:'属性 6 最小值', Stat6Max:'属性 6 最大值',
  },
  stats: {Id:'属性 ID', IsPublic:'公开', IsLocal:'局部属性', IsWeaponLocal:'武器局部属性'},
  activeskills: {DisplayedName:'技能名称', Description:'技能说明', Id:'ID', Icon_DDSFile:'图标路径', IsGem:'宝石技能'},
  skillgems: {
    BaseItemTypesKey:'基础物品行', IsSupport:'辅助宝石', IsVaalVariant:'瓦尔版本',
    StrengthRequirementPercent:'力量需求比例', DexterityRequirementPercent:'敏捷需求比例',
    IntelligenceRequirementPercent:'智慧需求比例', GemColour:'颜色编号',
  },
  itemclasses: {Name:'类别名称', Id:'ID', ItemClassCategory:'分类行', CanBeCorrupted:'可腐化'},
  currencyitems: {
    Description:'说明', Directions:'使用说明', BaseItemTypesKey:'基础物品行', StackSize:'堆叠上限',
    CurrencyTab_StackSize:'通货页堆叠上限', IsGold:'金币',
  },
  characters: {
    Name:'角色名称', BaseMaxLife:'基础生命', BaseMaxMana:'基础魔力', BaseStrength:'基础力量',
    BaseDexterity:'基础敏捷', BaseIntelligence:'基础智慧', Description:'角色介绍',
  },
  worldareas: {
    Name:'区域名称', Act:'章节', AreaLevel:'区域等级', IsTown:'城镇', HasWaypoint:'有传送点',
    IsMapArea:'异界地图', IsHideout:'藏身处', Id:'ID',
  },
  tags: {Id:'标签 ID', DisplayString:'显示文本', Name:'名称'},
  passiveskills: {Name:'天赋名称', Id:'ID', Icon_DDSFile:'图标路径', IsKeystone:'核心天赋', IsNotable:'显著天赋'},
  gemtags: {Id:'标签 ID', Tag:'标签名称'},
  grantedeffects: {Id:'技能效果 ID', IsSupport:'辅助效果', SupportName:'辅助名称', SupportDescription:'辅助说明'},
}

export function findDatSchema(table: string): DatSchema | undefined {
  if (!Object.hasOwn(tables, table)) return undefined
  const [rowWidth, fields] = tables[table]
  const labels = Object.hasOwn(preferredLabels, table) ? preferredLabels[table] : {}
  const priority = new Map(Object.keys(labels).map((name, index) => [name, index]))
  const columns = fields.map<DatColumn>(([name, offset, kind, bytes, array]) => {
    const label = Object.hasOwn(labels, name) ? labels[name] :
      Object.hasOwn(commonLabels, name) ? commonLabels[name] : name
    const reference = table === 'baseitemtypes' && name === 'ItemClassesKey' ? 'itemClasses' : undefined
    return {name, label, offset, kind, bytes, array, reference}
  })
  const order = (column: DatColumn) => priority.get(column.name ?? '') ?? priority.size
  columns.sort((left, right) => order(left) - order(right))
  return {rowWidth, columns}
}
