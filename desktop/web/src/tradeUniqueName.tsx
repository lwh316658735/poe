import {useEffect, useId, useRef, useState, type KeyboardEvent} from 'react'

type UniqueOption = {name: string; label: string}
export type UniqueNames = {baseType: string; options: UniqueOption[]; unavailable: boolean}

function searchableName(value: string) {
  return value.replace(/\s+/g, '').toLowerCase()
}

function matchingNames(names: UniqueNames, value: string) {
  const query = searchableName(value)
  if (!query || query === searchableName(names.baseType)) return names.options
  const prefixes: UniqueOption[] = []
  const partials: UniqueOption[] = []
  for (const option of names.options) {
    const name = searchableName(option.name)
    const label = searchableName(option.label)
    if (name.startsWith(query) || label.startsWith(query)) prefixes.push(option)
    else if (name.includes(query) || label.includes(query)) partials.push(option)
  }
  return [...prefixes, ...partials]
}

export function TradeUniqueName({names, value, disabled, change}: {
  names: UniqueNames; value: string; disabled: boolean; change(value: string): void
}) {
  const id = useId()
  const listId = `${id}-options`
  const list = useRef<HTMLUListElement>(null)
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const matches = matchingNames(names, value)
  const expanded = open && !disabled && matches.length > 0

  useEffect(() => {
    if (expanded && active >= 0) list.current?.children[active]?.scrollIntoView({block: 'nearest'})
  }, [active, expanded])

  function select(option: UniqueOption) {
    change(option.label)
    setOpen(false)
    setActive(-1)
  }

  function navigate(event: KeyboardEvent<HTMLInputElement>) {
    if (event.nativeEvent.isComposing) return
    if (event.key === 'Escape') {
      setOpen(false)
      setActive(-1)
    }
    if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && matches.length) {
      event.preventDefault()
      setOpen(true)
      const direction = event.key === 'ArrowDown' ? 1 : -1
      setActive(current => current < 0 && direction < 0 ? matches.length - 1 :
        (current + direction + matches.length) % matches.length)
    }
    if (event.key === 'Enter' && expanded) {
      const option = matches[active] ?? (matches.length === 1 ? matches[0] : undefined)
      if (!option) return
      event.preventDefault()
      select(option)
    }
  }

  return <div className="trade-unique-name">
    <label htmlFor={id}>传奇名称</label>
    <input id={id} type="text" role="combobox" aria-autocomplete="list" aria-expanded={expanded}
      aria-controls={expanded ? listId : undefined}
      aria-activedescendant={expanded && active >= 0 ? `${listId}-${active}` : undefined}
      autoComplete="off" placeholder={names.baseType} value={value} disabled={disabled}
      onFocus={event => {
        if (value === names.baseType) event.currentTarget.select()
        setOpen(true)
      }}
      onClick={() => setOpen(true)}
      onBlur={() => { setOpen(false); setActive(-1) }}
      onChange={event => {
        change(event.target.value)
        setActive(-1)
        setOpen(true)
      }}
      onKeyDown={navigate}/>
    {names.unavailable && <small className="muted">名称目录暂不可用，可按底材查价。</small>}
    {open && !disabled && !matches.length && !names.unavailable &&
      <small className="muted" role="status">没有匹配的同底材传奇。</small>}
    {expanded && <ul ref={list} id={listId} className="trade-unique-options" role="listbox" aria-label="同底材传奇">
      {matches.map((option, index) => <li key={option.label} id={`${listId}-${index}`}
        role="option" aria-selected={index === active} onMouseDown={event => event.preventDefault()}
        onClick={() => select(option)}>{option.label}</li>)}
    </ul>}
  </div>
}
