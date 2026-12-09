import {Fragment, useState} from 'react'
import {groupCoordinateItems, type CoordinateGroup, type CoordinateItem} from './coordinateItems'
import {editableRow} from './editableRow'

type CoordinateActions = {
  select: (name: string) => void
  edit: (item: CoordinateItem) => void
  remove: (name: string) => void
}

function CoordinateRow({item, selected, actions, child, disclosure}: {
  item: CoordinateItem; selected: string; actions: CoordinateActions; child?: boolean;
  disclosure?: {expanded: boolean; toggle: () => void};
}) {
  const {name, x, y} = item
  const active = name === selected
  const edit = () => actions.edit(item)
  const toggleLabel = disclosure && `${disclosure.expanded ? '折叠' : '展开'}「${name}」的子项`
  return <tr {...editableRow(active, () => actions.select(name), edit)}>
    <td><div className="coordinate-name" data-child={child || undefined}>
      {disclosure && <button type="button" className="quiet coordinate-toggle" aria-expanded={disclosure.expanded}
        aria-label={toggleLabel} title={toggleLabel} onClick={disclosure.toggle}>
        <span aria-hidden="true">{disclosure.expanded ? '▾' : '▸'}</span>
      </button>}
      <button type="button" className="name-button" aria-pressed={active}>{name}</button>
    </div></td>
    <td>{x}</td><td>{y}</td><td><div className="toolbar">
      <button type="button" className="quiet" onClick={edit}>编辑</button>
      <button type="button" className="quiet danger" onClick={() => actions.remove(name)}>删除</button>
    </div></td>
  </tr>
}

export function CoordinateTable({entries, selected, actions}: {
  entries: Record<string, unknown>; selected: string; actions: CoordinateActions;
}) {
  const [expandedGroups, setExpandedGroups] = useState(() => new Set<string>())
  function toggle(group: CoordinateGroup, expanded: boolean, hasSelection: boolean) {
    if (expanded && hasSelection) actions.select('')
    setExpandedGroups(current => {
      const next = new Set(current)
      if (expanded) next.delete(group.item.name)
      else next.add(group.item.name)
      return next
    })
  }
  return <div className="sheet coordinate-list" role="region" aria-label="物品坐标列表" tabIndex={0}>
    <table>
      <colgroup><col/><col span={2} className="coordinate-value-column"/><col className="coordinate-actions-column"/></colgroup>
      <thead><tr><th>物品</th><th>X</th><th>Y</th><th>操作</th></tr></thead><tbody>
      {groupCoordinateItems(entries).map(group => {
        const {item, children} = group
        const hasSelection = children.some(child => child.name === selected)
        const expanded = expandedGroups.has(item.name) || hasSelection
        const disclosure = children.length ? {expanded, toggle: () => toggle(group, expanded, hasSelection)} : undefined
        return <Fragment key={item.name}>
          <CoordinateRow item={item} selected={selected} actions={actions} disclosure={disclosure}/>
          {expanded && children.map(child => <CoordinateRow key={child.name} item={child} selected={selected} actions={actions} child/>)}
        </Fragment>
      })}
    </tbody></table>
  </div>
}
