import {useEffect, useLayoutEffect, useRef, useState} from 'react'
import {invoke, subscribe} from './bridge'
import {rarityNames, type Rarity} from './model'

type ItemProperty = {name: string; values?: [string, number][]; displayMode?: number}
type ItemSocket = {group: number; sColour: string}
const modifierGroups = [
  ['enchantMods', '附魔'], ['implicitMods', '基底词缀'], ['explicitMods', '词缀'],
  ['fracturedMods', '破碎词缀'], ['craftedMods', '工艺词缀'], ['veiledMods', '隐匿词缀'],
  ['runeMods', '符文词缀'], ['crucibleMods', '熔炉词缀'],
] as const
export type ListingItem = Partial<Record<typeof modifierGroups[number][0], string[]>> & {
  name?: string; typeLine?: string; baseType?: string; rarity?: string; ilvl?: number
  properties?: ItemProperty[]; requirements?: ItemProperty[]; sockets?: ItemSocket[]
  identified?: boolean; corrupted?: boolean; doubleCorrupted?: boolean
  mirrored?: boolean; split?: boolean; fractured?: boolean; synthesised?: boolean
}

function itemText(value?: string) {
  return value?.replace(/<<set:[^>]+>>/g, '').replace(/\[[^|\]\n]+\|([^\]\n]+)\]/g, '$1').trim() ?? ''
}

export function itemTitle(item: ListingItem, fallback: string) {
  const name = itemText(item.name)
  const base = itemText(item.typeLine) || itemText(item.baseType)
  return [name, base !== name ? base : ''].filter(Boolean).join(' ') || fallback
}

function propertyText(property: ItemProperty) {
  const name = itemText(property.name)
  const parts = property.values?.map(([value]) => itemText(value)).filter(Boolean) ?? []
  const value = parts.join(' / ')
  if (property.displayMode === 3) return name.replace(/%(\d+)/g, (placeholder, index) => parts[Number(index)] ?? placeholder)
  if (property.displayMode === 1) return [value, name].filter(Boolean).join(' ')
  return [name, value].filter(Boolean).join('：')
}

function socketText(sockets: ItemSocket[]) {
  const colours: Record<string, string> = {R: '红', G: '绿', B: '蓝', W: '白', A: '深渊'}
  const linked = new Map<number, string[]>()
  for (const socket of sockets) {
    const group = linked.get(socket.group) ?? []
    group.push(colours[socket.sColour] ?? socket.sColour)
    linked.set(socket.group, group)
  }
  return [...linked.values()].map(group => group.join('-')).join(' / ')
}

function itemDetails(item: ListingItem) {
  const properties = (item.properties ?? []).map(propertyText)
  if (item.rarity) {
    const rarity = rarityNames[item.rarity.toLowerCase() as Rarity] ?? itemText(item.rarity)
    properties.unshift(`稀有度：${rarity}`)
  }
  if (item.ilvl) properties.push(`物品等级：${item.ilvl}`)
  if (item.sockets?.length) properties.push(`插槽：${socketText(item.sockets)}`)
  const statuses = [
    item.identified === false && '未鉴定', item.doubleCorrupted ? '二次腐化' : item.corrupted && '已腐化',
    item.mirrored && '已复制', item.split && '分裂', item.fractured && '破碎物品', item.synthesised && '忆境物品',
  ].filter(Boolean).join(' · ')
  const groups: {label: string; lines: string[]; fractured?: boolean}[] = [
    {label: '物品属性', lines: properties},
    {label: '需求', lines: (item.requirements ?? []).map(propertyText)},
    ...modifierGroups.map(([field, label]) => ({label, lines: item[field]?.map(itemText) ?? [], fractured: field === 'fracturedMods'})),
    {label: '物品状态', lines: [statuses]},
  ]
  return groups.map(group => ({...group, lines: group.lines.filter(Boolean)})).filter(group => group.lines.length > 0)
}

type PreviewContent = {revision: string; item: ListingItem; fallback: string}

export function TradeItemPreviewPage() {
  const [content, setContent] = useState<PreviewContent>()
  const item = useRef<HTMLElement>(null)

  useEffect(() => {
    const dispose = subscribe(event => {
      if (event.event === 'trade.preview.changed') setContent(event.data as PreviewContent)
    })
    void invoke('trade.preview.ready').catch(error => console.warn('无法打开挂牌物品详情', error))
    return dispose
  }, [])

  const revision = content?.revision
  useLayoutEffect(() => {
    const element = item.current
    if (!element || !revision) return
    let lastHeight = 0
    const measure = () => {
      const height = element.offsetHeight
      if (height <= 0 || height === lastHeight) return
      lastHeight = height
      void invoke('trade.preview.layout', {revision, height}).catch(error => console.warn('无法同步物品详情尺寸', error))
    }
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    measure()
    return () => observer.disconnect()
  }, [revision])

  if (!content) return null
  const groups = itemDetails(content.item)
  return <main ref={item} className="trade-listing-preview" aria-label="挂牌物品详情">
    <h3>{itemTitle(content.item, content.fallback)}</h3>
    {groups.length === 0 && <p className="muted">暂无物品详情。</p>}
    {groups.map(({label, lines, fractured}) => <section key={label} aria-label={label} data-fractured={fractured}>
      <h4>{label}</h4>
      {lines.map((line, index) => <p key={index}>{line}</p>)}
    </section>)}
  </main>
}
