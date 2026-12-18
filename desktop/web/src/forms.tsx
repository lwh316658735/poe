import {useEffect, useRef, type KeyboardEventHandler, type PointerEvent, type ReactNode} from 'react'
import {affixCountEnabled, affixCountMetrics, affixCountOperators, maxAffixCount} from './affixCount'
import {CoordinateCaptureButton} from './coordinateCapture'
import {defaultTextMatchCount, itemDetectionCheckLabels, keyboardActions, list, maxTextMatchCount, num, object, str,
  type Fields, type Inventory, type Task} from './model'

function positionModal(dialog: HTMLDialogElement, left: number, top: number) {
  const {width, height} = dialog.getBoundingClientRect()
  const {clientWidth, clientHeight} = document.documentElement
  const fit = (offset: number, available: number) => Math.max(0, Math.min(offset, available))
  dialog.style.margin = '0'
  dialog.style.inset = `${fit(top, clientHeight - height)}px auto auto ${fit(left, clientWidth - width)}px`
}

function keepMovedModalVisible(dialog: HTMLDialogElement | null) {
  if (!dialog?.style.top || dialog.dataset.fullViewport === 'true') return
  const {left, top} = dialog.getBoundingClientRect()
  positionModal(dialog, left, top)
}

interface ModalDrag { pointer: number; offsetX: number; offsetY: number }

export function Modal({title, close, children, actions, onEscape, onKeyDown, large = false, movable = false, fullViewport = false}: {
  title: string; close: () => void; children: ReactNode; actions?: ReactNode; onEscape?: () => void;
  onKeyDown?: KeyboardEventHandler<HTMLDialogElement>; large?: boolean; movable?: boolean; fullViewport?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const drag = useRef<ModalDrag>(undefined)
  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
    const keepVisible = () => keepMovedModalVisible(dialog)
    if (movable) window.addEventListener('resize', keepVisible)
    return () => {
      if (movable) window.removeEventListener('resize', keepVisible)
      if (dialog?.open) dialog.close()
    }
  }, [movable])

  useEffect(() => {
    keepMovedModalVisible(ref.current)
  }, [fullViewport])

  function startDrag(event: PointerEvent<HTMLElement>) {
    if (event.button !== 0 || !event.isPrimary || !ref.current || drag.current) return
    if (event.target instanceof Element && event.target.closest('button')) return
    const {left, top} = ref.current.getBoundingClientRect()
    event.preventDefault()
    event.currentTarget.setPointerCapture(event.pointerId)
    drag.current = {pointer:event.pointerId, offsetX:event.clientX - left, offsetY:event.clientY - top}
  }

  function moveDrag(event: PointerEvent<HTMLElement>) {
    if (!ref.current || drag.current?.pointer !== event.pointerId) return
    positionModal(ref.current, event.clientX - drag.current.offsetX, event.clientY - drag.current.offsetY)
  }

  function endDrag(event: PointerEvent<HTMLElement>) {
    if (drag.current?.pointer === event.pointerId) drag.current = undefined
  }

  const canDrag = movable && !fullViewport
  return <dialog ref={ref} className={`modal${large ? ' wide' : ''}${canDrag ? ' movable' : ''}`} aria-label={title}
    data-full-viewport={fullViewport} onKeyDown={onKeyDown}
    onCancel={event => {event.preventDefault(); (onEscape ?? close)()}}>
    <header className="modal-title" onPointerDown={canDrag ? startDrag : undefined}
      onPointerMove={canDrag ? moveDrag : undefined} onLostPointerCapture={movable ? endDrag : undefined}>
      <h2>{title}</h2>
      <div className="modal-title-actions">{actions}<button type="button" className="quiet" aria-label="关闭" onClick={close}>关闭</button></div>
    </header>
    {children}
  </dialog>
}

export function Field({label, children}: {label: string; children: ReactNode}) {
  return <label className="field"><span>{label}</span>{children}</label>
}

export function NumField({label, value, change, min, max, step}: {
  label: string; value: unknown; change: (value: number) => void; min?: number; max?: number; step?: string;
}) {
  return <Field label={label}><input type="number" value={num(value)} min={min} max={max} step={step ?? 1}
    onChange={event => change(num(event.target.value))}/></Field>
}

export function Check({label, checked, change, disabled}: {
  label: string; checked: boolean; change: (value: boolean) => void; disabled?: boolean;
}) {
  return <label className="check"><input type="checkbox" checked={checked} disabled={disabled}
    onChange={event => change(event.target.checked)}/><span>{label}</span></label>
}

export function CoordinateFields({x, y, change, expectedResolution, labels = ['X', 'Y'], min = 0}: {
  x: unknown; y: unknown; change: (x: number, y: number) => void; expectedResolution?: string;
  labels?: readonly [string, string]; min?: number;
}) {
  return <div className="stack">
    <div className="fields">
      <NumField label={labels[0]} value={x} min={min} change={value => change(value, num(y))}/>
      <NumField label={labels[1]} value={y} min={min} change={value => change(num(x), value)}/>
    </div>
    <CoordinateCaptureButton expectedResolution={expectedResolution} onCapture={point => change(point.x, point.y)}/>
  </div>
}

export function InventoryFields({inventory, change, expectedResolution}: {
  inventory: Inventory; change: (next: Inventory) => void; expectedResolution?: string;
}) {
  const fields = [
    ['width', '列数', 1], ['height', '行数', 1], ['cell_size', '格宽（像素）', 1],
  ] as const
  return <div className="stack">
    <div className="fields">
      {fields.map(([key, name, min]) => <NumField key={key} label={name} value={inventory[key]} min={min}
        change={value => change({...inventory, [key]: value})}/>)}
    </div>
    <CoordinateFields labels={['第一格 X', '第一格 Y']} min={-1} x={inventory.first_slot_x} y={inventory.first_slot_y}
      expectedResolution={expectedResolution} change={(x, y) => change({...inventory, first_slot_x:x, first_slot_y:y})}/>
  </div>
}

function Lines({label, value, change}: {label: string; value: unknown; change: (values: string[]) => void}) {
  return <Field label={label}><textarea key={label} defaultValue={list(value).join('\n')} rows={3}
    placeholder="每行一个条件，例如 更多通货 >= 30"
    onChange={event => change(event.target.value.split('\n').map(line => line.trim()).filter(Boolean))}/></Field>
}

function AffixGroup({value, change}: {value: Fields; change: (value: Fields) => void}) {
  const set = (key: string, next: unknown) => change({...value, [key]: next})
  return <div className="stack">
    <Lines label="必须全部匹配" value={value.and_affixes} change={next => set('and_affixes', next)}/>
    <Lines label="可选词缀" value={value.or_affixes} change={next => set('or_affixes', next)}/>
    <div className="fields">
      <NumField label="可选词缀最少匹配数" min={0} value={value.or_min_count ?? 1} change={next => set('or_min_count', next)}/>
      <NumField label="总词缀数（0 为不限）" min={0} value={value.total_affix_count} change={next => set('total_affix_count', next)}/>
    </div>
    <Lines label="排除词缀" value={value.exclude_affixes} change={next => set('exclude_affixes', next)}/>
    <Field label="排除规则"><select value={str(value.exclude_logic, 'or')} onChange={event => set('exclude_logic', event.target.value)}>
      <option value="or">任意一条匹配就排除</option><option value="and">全部匹配才排除</option>
    </select></Field>
  </div>
}

function AffixFields({params, change}: {params: Fields; change: (value: Fields) => void}) {
  const include = object(params.include_affixes)
  const groups = Array.isArray(include.condition_groups) ? include.condition_groups.map(object) : null
  const set = (key: string, value: unknown) => change({...params, [key]: value})
  const base = {and_affixes: Array.isArray(params.include_affixes) ? params.include_affixes : include.and_affixes,
    or_affixes: include.or_affixes, or_min_count: include.or_min_count ?? 1, exclude_affixes: params.exclude_affixes,
    total_affix_count: params.total_affix_count, exclude_logic: params.exclude_logic}
  const setGroups = (next: Fields[]) => set('include_affixes', {...include, condition_groups: next})
  function setBase(value: Fields) {
    const {and_affixes, or_affixes, or_min_count, ...options} = value
    const {condition_groups: _, ...existing} = include
    change({...params, ...options, include_affixes: {...existing, and_affixes, or_affixes, or_min_count}})
  }
  return <div className="stack">
    <Check label="使用多个条件组（任意一组满足即可）" checked={groups !== null}
      change={value => value ? setGroups([{...base, name: '条件组 1'}]) : setBase(groups?.[0] ?? base)}/>
    {groups ? <>
      {groups.map((group, index) => <details className="condition" key={index} open={index === 0}>
        <summary>{str(group.name) || '条件组 ' + (index + 1)}</summary>
        <Field label="组名称"><input value={str(group.name)} onChange={event => setGroups(groups.map((entry, position) =>
          position === index ? {...entry, name: event.target.value} : entry))}/></Field>
        <AffixGroup value={group} change={next => setGroups(groups.map((entry, position) => position === index ? next : entry))}/>
        <button type="button" className="danger" disabled={groups.length <= 1}
          onClick={() => setGroups(groups.filter((_, position) => position !== index))}>删除此条件组</button>
      </details>)}
      <button type="button" onClick={() => setGroups([...groups, {name: '条件组 ' + (groups.length + 1)}])}>添加条件组</button>
    </> : <AffixGroup value={base} change={setBase}/>}
  </div>
}

function ItemPositionSelect({value, items, change}: {value: string; items: string[]; change: (value: string) => void}) {
  return <Field label="物品名称">
    <select value={value} onChange={event => change(event.target.value)}>
      <option value="">{items.length ? '请选择物品' : '暂无物品，请先添加坐标'}</option>
      {value && !items.includes(value) && <option value={value}>{value}（坐标列表中未找到）</option>}
      {items.map(item => <option key={item} value={item}>{item}</option>)}
    </select>
  </Field>
}

function AffixCountFields({params, change}: {params: Fields; change: (value: Fields) => void}) {
  const conditions = object(params.affix_count_conditions)
  const update = (key: string, patch: Fields) => change({...params,
    affix_count_conditions:{...conditions, [key]:{enabled:false, op:'==', count:0, ...object(conditions[key]), ...patch}}})
  return <div className="stack">
    <Field label="条件组合"><select value={str(params.affix_count_mode, 'all')}
      onChange={event => change({...params, affix_count_mode:event.target.value})}>
      <option value="all">全部满足</option><option value="any">任一满足</option>
    </select></Field>
    {affixCountMetrics.map(({key, label}) => {
      const rule = object(conditions[key])
      return <div className="stack" key={key}>
        <Check label={label} checked={rule.enabled === true} change={enabled => update(key, {enabled})}/>
        {rule.enabled === true && <div className="fields">
          <Field label={`${label}比较符`}><select value={str(rule.op)} onChange={event => update(key, {op:event.target.value})}>
            {affixCountOperators.map(op => <option key={op}>{op}</option>)}
          </select></Field>
          <Field label={`${label}目标值`}><input type="number" min={0} max={maxAffixCount} step={1} required
            value={typeof rule.count === 'number' && Number.isFinite(rule.count) ? rule.count : ''}
            onChange={event => update(key, {count:event.target.value === '' ? undefined : event.target.valueAsNumber})}/></Field>
        </div>}
      </div>
    })}
  </div>
}

export function StepFields({type, params, change, items, tasks, expectedResolution}: {
  type: string; params: Fields; change: (value: Fields) => void; items: string[]; tasks: Task[]; expectedResolution?: string;
}) {
  const set = (key: string, value: unknown) => change({...params, [key]: value})
  const numberField = (key: string, label: string, min?: number, step?: string) => <NumField label={label}
    value={params[key]} min={min} step={step} change={value => set(key, value)}/>
  switch (type) {
    case 'loop_start': return <div className="fields">{numberField('loop_count', '循环次数（0 为无限）', 0)}
      {numberField('interval', '每次间隔（秒）', 0, '0.01')}</div>
    case 'mouse_move': return <div className="stack">
      <Field label="目标"><select value={str(params.type, 'coordinate')} onChange={event => set('type', event.target.value)}>
        <option value="coordinate">窗口坐标</option><option value="item">物品位置</option>
      </select></Field>
      {params.type === 'item' ? <>
        <ItemPositionSelect value={str(params.item_name)} items={items} change={value => set('item_name', value)}/>
        <Check label="检查堆叠数量并尝试子项" checked={params.check_quantity === true} change={value => set('check_quantity', value)}/>
      </> : <CoordinateFields x={params.x} y={params.y} expectedResolution={expectedResolution}
        change={(x, y) => change({...params, x, y})}/>}
    </div>
    case 'use_item': return <div className="stack">
      <ItemPositionSelect value={str(params.item_name)} items={items} change={value => set('item_name', value)}/>
      <Field label="步骤间隔（毫秒）"><input type="number" step="any"
        value={typeof params.interval_ms === 'number' ? params.interval_ms : ''}
        onChange={event => set('interval_ms', event.target.value === '' ? undefined : event.target.valueAsNumber)}/></Field>
      <Check label="连用模式" checked={params.continuous_use_enabled === true}
        change={value => set('continuous_use_enabled', value)}/>
      <p className="muted">{params.continuous_use_enabled === true
        ? '下一步接洗练条件，未命中连回此节点，匹配接出回路。进入回路即按住 Shift，匹配后释放。'
        : '移到物品 → 右键 → 移到当前背包格 → 左键。三段等待共用此间隔。'}</p>
    </div>
    case 'click': return <div className="stack">
      <Field label="鼠标按钮"><select value={str(params.click_type, '左键点击')} onChange={event => set('click_type', event.target.value)}>
        {['左键点击','右键点击','中键点击'].map(value => <option key={value}>{value}</option>)}</select></Field>
      {params.click_type === '左键点击' && <Check label="检查物品是否已拾起" checked={params.check_item_picked === true}
        change={value => set('check_item_picked', value)}/>}
    </div>
    case 'place_item': return <Check label="按住 Shift" checked={params.hold_shift === true}
      change={value => set('hold_shift', value)}/>
    case 'keyboard': return <div className="fields">
      <Field label="按键"><input value={str(params.key)} onChange={event => set('key', event.target.value)}/></Field>
      <Field label="动作"><select value={str(params.action, 'press')} onChange={event => set('action', event.target.value)}>
        {Object.entries(keyboardActions).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></Field>
    </div>
    case 'clear_clipboard': return <p className="muted">清空 Windows 剪贴板的当前内容，完成后沿「下一步」继续。</p>
    case 'text_detection': return <div className="stack">
      <Field label="匹配文本（每行一条）"><textarea rows={5} value={str(params.match_text)}
        onChange={event => set('match_text', event.target.value)}/></Field>
      <NumField label="最少命中条数" min={1} max={maxTextMatchCount} value={params.min_matches ?? defaultTextMatchCount}
        change={value => set('min_matches', value)}/>
      <p className="muted">自动复制鼠标下的物品，检查文本是否包含填写的内容。</p>
    </div>
    case 'item_detection': {
      const count = affixCountEnabled(params)
      return <div className="stack">
        <Check label="复制前清空剪贴板" checked={params.clear_clipboard_before_copy === true}
          change={value => set('clear_clipboard_before_copy', value)}/>
        {Object.entries(itemDetectionCheckLabels).map(([key, label]) => <Check key={key} label={label}
          checked={params[key] === true} disabled={count && key === 'rarity_check_enabled'} change={value => set(key, value)}/>)}
        <Check label="检查词缀数量" checked={count} change={value => set('affix_count_check_enabled', value)}/>
        {count && <AffixCountFields params={params} change={change}/>}
        <p className="muted">已腐化和二次腐化共用「已腐化」出口。已接线时优先走命中的「已腐化」或「未鉴定」。</p>
        {count
          ? <p className="muted">只对魔法和稀有物品计数。请连接「词缀数量命中」「词缀数量未命中」和「跳过词缀检查」。</p>
          : <p className="muted">其余按稀有度或「找到物品」分流。读不到文本或无可走的稀有度出口时，走「未命中」。</p>}
      </div>
    }
    case 'reforge_item': return <div className="stack">
      <Check label="复制前清空剪贴板" checked={params.clear_clipboard_before_copy !== false}
        change={value => set('clear_clipboard_before_copy', value)}/>
      <AffixFields params={params} change={change}/>
    </div>
    case 'reference_task': return <Field label="目标子任务"><select value={str(params.task_id)} onChange={event => {
      const task = tasks.find(item => item.id === event.target.value)
      change({...params, task_id: event.target.value, task_name: task?.name ?? ''})
    }}><option value="">选择子任务</option>{tasks.map(task => <option value={task.id} key={task.id}>{task.name}</option>)}</select></Field>
    case 'move_to_inventory_start': return <div className="stack">
      <p>将鼠标移到「任务设置 → 背包配置」指定的起始格，并把它记为当前格。</p>
      <Check label="按任务轮次判断" checked={params.condition_enabled !== false} change={value => set('condition_enabled', value)}/>
      {params.condition_enabled !== false && <div className="fields">
        <Field label="判断条件"><select value={str(params.comparison, '=')} onChange={event => set('comparison', event.target.value)}>
          {['=', '>=', '<=', '!='].map(operator => <option key={operator}>{operator}</option>)}
        </select></Field>
        <NumField label="轮次" min={1} value={params.round ?? 1} change={value => set('round', value)}/>
      </div>}
      {params.condition_enabled !== false
        ? <p className="muted">命中时移动，未命中时跳过移动。可以分别连接「命中」与「未命中」，也可以只接「忽略命中」作为共用出口。切换接法前先断开原连线。</p>
        : <p className="muted">每次经过此节点都会移动，并从「下一步」继续。</p>}
    </div>
    case 'move_inventory_cells': return <div className="stack">
      <p>从记录的当前格出发。横向正数向右，纵向正数向下。鼠标移动成功后更新当前格。</p>
      <div className="fields">
        <NumField label="横向（格）" value={params.dx_cells ?? 0} change={value => set('dx_cells', value)}/>
        <NumField label="纵向（格）" value={params.dy_cells ?? 1} change={value => set('dy_cells', value)}/>
      </div>
      <p className="muted">都填 0 可移到当前格。纵向跨过列底或列顶时接到相邻列，超出整个背包时停止任务。</p>
    </div>
    default: return <p className="muted">此步骤使用当前鼠标或背包格子位置。</p>
  }
}
