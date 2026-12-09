export type CoordinateItem = {name: string; x: number; y: number}
export type CoordinateGroup = {item: CoordinateItem; children: CoordinateItem[]}

export function coordinateParentName(name: string) {
  const suffix = /-\d+$/.exec(name)
  return suffix ? name.slice(0, suffix.index) : undefined
}

export function groupCoordinateItems(entries: Record<string, unknown>): CoordinateGroup[] {
  const items = Object.entries(entries).flatMap(([name, position]) => {
    if (!Array.isArray(position)) return []
    const [x, y] = position as [number, number]
    return [{name, x, y}]
  })
  const groups = new Map<string, CoordinateGroup>(items.map(item => [item.name, {item, children: []}]))
  for (const item of items) {
    const parent = coordinateParentName(item.name)
    if (parent === undefined || coordinateParentName(parent) !== undefined) continue
    const group = groups.get(parent)
    if (!group) continue
    group.children.push(item)
    groups.delete(item.name)
  }
  for (const {children} of groups.values()) {
    children.sort((left, right) => left.name.localeCompare(right.name, 'zh-CN', {numeric:true}))
  }
  return [...groups.values()]
}
