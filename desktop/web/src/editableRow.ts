import type {MouseEvent} from 'react'

function isRowAction(event: MouseEvent<HTMLElement>) {
  return event.target instanceof Element &&
    event.target.closest('button:not(.name-button), a, input, select, textarea') !== null
}

export function editableRow(selected: boolean, select: () => void, edit: () => void) {
  return {
    className: selected ? 'editable-row selected' : 'editable-row',
    onClick(event: MouseEvent<HTMLElement>) {
      if (event.detail <= 1 && !isRowAction(event)) select()
    },
    onDoubleClick(event: MouseEvent<HTMLElement>) {
      if (!isRowAction(event)) edit()
    },
  }
}
