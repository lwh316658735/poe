import {useEffect, useId, useRef, useState, type ReactNode} from 'react'
import {invoke, subscribe} from './bridge'
import {MapAnalysisTable, type MapAnalysis} from './mapAnalysis'
import {rarityNames, type Rarity} from './model'
import {TradeResults, type PriceResult} from './tradeResults'
import {TradeUniqueName, type UniqueNames} from './tradeUniqueName'

type TradeRarity = Rarity | 'any'
type ModifierEffect = {text: string; filterable: boolean; boundsLocked?: boolean; defaultMin?: number}
type Modifier = ModifierEffect & {
  rowId: number; section: 'base' | 'prefix' | 'suffix' | 'affix'; effects?: ModifierEffect[]
  fractured?: boolean; canToggleFracture?: boolean
}
type StatusFilter = {id: string; label: string; selected: boolean}
type Gem = {level?: number; quality: number; vaal: boolean; canSelectVaal: boolean}
type Draft = {
  status: 'ready'; id: string; item: string; rarity: TradeRarity; rarityLabel: string
  modifiers: Modifier[]; catalogWarning: string; modifierMode: 'selected' | 'unselected'
  statusFilters?: StatusFilter[]
  uniqueNames?: UniqueNames
  gem?: Gem
}
type TradePriceState = (Draft | PriceResult | MapAnalysis |
  {status: 'catalog'; item: string; catalogNames?: boolean} |
  {status: 'searching' | 'restoring'; item: string} |
  {status: 'error' | 'mapAnalysisError'; message: string}) & {layoutId: string}
type EffectInput = {min: string; max: string}
type ModifierInput = {selected: boolean; fractured?: boolean; effects: EffectInput[]}
type EffectBounds = {min?: number; max?: number}
type ModifierSelection = EffectBounds & {rowId: number; fractured?: boolean; effects?: (EffectBounds & {effectId: number})[]}
type SearchParams = {
  draftId: string; rarity: TradeRarity; stats: ModifierSelection[]; statusFilters: string[]
  league?: 'season'
  uniqueName?: string
  gemVaal?: boolean
}
type PriceRequest = {kind: 'search'; params: SearchParams} | {kind: 'more'; params: {layoutId: string}}
const modifierSections = [
  {id: 'base', title: '基底属性'}, {id: 'prefix', title: '前缀'}, {id: 'suffix', title: '后缀'}, {id: 'affix', title: '词缀'},
] as const

function readBound(input: string) {
  const value = input.trim()
  if (!value) return undefined
  if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(value) || !Number.isFinite(Number(value))) {
    throw new Error('词缀上下限必须为有效数字。')
  }
  return Number(value)
}

function modifierEffects(row: Modifier) {
  return row.effects ?? [row]
}

function selectedBounds(effect: ModifierEffect, input: EffectInput): EffectBounds {
  if (effect.boundsLocked || effect.defaultMin === undefined) return {}
  const min = readBound(input.min)
  const max = readBound(input.max)
  if (min !== undefined && max !== undefined && min > max) throw new Error('词缀下限不能大于上限。')
  return {min, max}
}

function selectedModifier(row: Modifier, input: ModifierInput): ModifierSelection {
  const selection = {rowId: row.rowId, fractured: input.fractured}
  if (!row.effects) return {...selection, ...selectedBounds(row, input.effects[0])}
  return {...selection, effects: row.effects.flatMap((effect, effectId) =>
    effect.filterable ? [{effectId, ...selectedBounds(effect, input.effects[effectId])}] : [])}
}

function initialModifierInputs(draft: Draft): Record<number, ModifierInput> {
  return Object.fromEntries(draft.modifiers.map(row => [row.rowId, {
    selected: row.filterable && draft.modifierMode !== 'unselected',
    fractured: row.fractured,
    effects: modifierEffects(row).map(effect => ({min: effect.defaultMin?.toString() ?? '', max: ''})),
  }]))
}

function TradeFilters({draft, busy, pending, submit}: {
  draft: Draft; busy: boolean; pending: string; submit(params: SearchParams): void
}) {
  const [rarity, setRarity] = useState(draft.rarity)
  const [uniqueName, setUniqueName] = useState(draft.uniqueNames?.baseType ?? '')
  const [inputs, setInputs] = useState(() => initialModifierInputs(draft))
  const statusFilters = draft.statusFilters?.filter(filter => filter.id !== 'mirrored' || rarity !== 'unique') ?? []
  const visibleStatuses = draft.gem?.canSelectVaal ?
    [...statusFilters, {id: 'vaal', label: '瓦尔技能', selected: draft.gem.vaal}] : statusFilters
  const [selectedStatuses, setSelectedStatuses] = useState(() => visibleStatuses.filter(filter => filter.selected).map(filter => filter.id))
  const [error, setError] = useState('')
  const originallyUnidentified = draft.statusFilters?.some(filter => filter.id === 'identified' && filter.selected)
  const suspendModifiers = !originallyUnidentified && selectedStatuses.includes('identified')

  function inputFor(row: Modifier) {
    const input = inputs[row.rowId]
    return rarity === 'unique' ? {...input, fractured: undefined} : input
  }

  function update(row: Modifier, changes: Partial<ModifierInput>) {
    setError('')
    setInputs(current => ({...current, [row.rowId]: {...current[row.rowId], ...changes}}))
  }

  function updateStatus(id: string, checked: boolean) {
    setError('')
    setSelectedStatuses(current => {
      const next = new Set(current)
      if (checked) next.add(id)
      else next.delete(id)
      if (draft.gem && checked && (id === 'twice_corrupted' || id === 'vaal')) next.add('corrupted')
      if (draft.gem && !checked && id === 'corrupted') {
        next.delete('twice_corrupted')
        next.delete('vaal')
      }
      return [...next]
    })
  }

  function search() {
    try {
      const stats = suspendModifiers ? [] : draft.modifiers.filter(row => row.filterable && inputs[row.rowId].selected)
        .map(row => selectedModifier(row, inputFor(row)))
      submit({draftId: draft.id, rarity, stats, uniqueName: draft.uniqueNames ? uniqueName : undefined,
        gemVaal: draft.gem?.canSelectVaal ? selectedStatuses.includes('vaal') : undefined,
        statusFilters: statusFilters.filter(filter => selectedStatuses.includes(filter.id)).map(filter => filter.id)})
    } catch (failure) { setError((failure as Error).message) }
  }

  return <section className="trade-price-filters" aria-label="查价条件">
    {draft.uniqueNames && <TradeUniqueName names={draft.uniqueNames} value={uniqueName} disabled={busy}
      change={value => { setUniqueName(value); setError('') }}/>}
    <div className="trade-price-controls">
      {draft.gem && <>
        <span>等级 {draft.gem.level ?? '—'}</span>
        <span>品质 {draft.gem.quality}%</span>
      </>}
      {draft.rarity === 'unique' ? <span>稀有度 {rarityNames.unique}</span> : draft.modifiers.length > 0 && <>
        <label>稀有度
          <select value={rarity} disabled={busy} onChange={event => setRarity(event.target.value as TradeRarity)}>
            <option value="any">不限</option>
            {Object.entries(rarityNames).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        {draft.rarityLabel && (draft.rarity === 'any' || draft.rarity !== rarity) && <span className="muted">读取值 {draft.rarityLabel}</span>}
      </>}
      <button className="primary" type="button" disabled={busy} onClick={search}>查价</button>
    </div>
    <TradeStatusOptions filters={visibleStatuses} selected={selectedStatuses} busy={busy} update={updateStatus}/>
    {pending && <p className="muted" role="status">{pending}</p>}
    {error && <p className="error" role="alert">{error}</p>}
    {!draft.gem && <div className="trade-price-details">
      <div className="trade-price-detail-content">
        <TradeModifiers draft={draft} inputFor={inputFor} busy={busy} suspended={suspendModifiers} update={update}/>
      </div>
    </div>}
  </section>
}

function TradeStatusOptions({filters, selected, busy, update}: {
  filters: StatusFilter[]; selected: string[]; busy: boolean; update(id: string, checked: boolean): void
}) {
  if (!filters.length) return null
  return <fieldset className="trade-status-filters" aria-label="物品状态，勾选为是，未勾选为否" disabled={busy}>
    {filters.map(filter => <label key={filter.id}>
      <input type="checkbox" checked={selected.includes(filter.id)}
        onChange={event => update(filter.id, event.target.checked)}/>
      {filter.label}
    </label>)}
  </fieldset>
}

function TradeModifiers({draft, inputFor, busy, suspended, update}: {
  draft: Draft; inputFor(row: Modifier): ModifierInput; busy: boolean; suspended: boolean
  update(row: Modifier, changes: Partial<ModifierInput>): void
}) {
  const hasNamedAffixSections = draft.modifiers.some(row => row.section === 'prefix' || row.section === 'suffix')
  return <>
    {draft.catalogWarning && <p className="muted" role="status">{draft.catalogWarning}</p>}
    {!draft.modifiers.length && <p className="muted">未读取到词缀。</p>}
    {modifierSections.map(({id, title}) => {
      const rows = draft.modifiers.filter(row => row.section === id)
      const heading = `trade-modifiers-${id}`
      return rows.length > 0 && <section key={id} className="trade-modifier-group" aria-labelledby={heading}>
        <div className="trade-modifier-columns">
          <h2 id={heading}>{id === 'affix' && hasNamedAffixSections ? '其他词缀' : title}</h2>
          {rows.some(row => modifierEffects(row).some(effect => effect.defaultMin !== undefined)) &&
            <><span>下限</span><span>上限</span></>}
        </div>
        {rows.map(row => {
          const input = inputFor(row)
          return <ModifierRow key={row.rowId} row={row} input={suspended ? {...input, selected: false} : input}
            busy={busy || suspended} update={changes => update(row, changes)}/>
        })}
      </section>
    })}
  </>
}

function ModifierRow({row, input, busy, update}: {
  row: Modifier; input: ModifierInput; busy: boolean; update(changes: Partial<ModifierInput>): void
}) {
  const toggleId = useId()
  const effects = modifierEffects(row)
  return <div className="trade-modifier" data-fractured={input.fractured}>
    <input id={toggleId} className="trade-modifier-toggle" type="checkbox" aria-label={row.text}
      data-has-bounds={effects[0].defaultMin !== undefined} checked={input.selected} disabled={busy || !row.filterable}
      onChange={event => update({selected: event.target.checked})}/>
    <div className="trade-modifier-effects">
      {effects.map((effect, index) => <ModifierEffectRow key={index} effect={effect} toggleId={toggleId}
        input={input.effects[index]} disabled={busy || !input.selected}
        change={changes => update({effects: input.effects.map((value, at) => at === index ? {...value, ...changes} : value)})}>
        {index === 0 && input.fractured !== undefined && <label className="trade-fracture-toggle"
          title={row.canToggleFracture ? '按破碎词缀查价' : '交易站目录中没有可切换的对应词缀'}>
          <input type="checkbox" aria-label={`${row.text} 破碎`} checked={input.fractured}
            disabled={busy || !row.canToggleFracture || !row.filterable}
            onChange={event => update({fractured: event.target.checked, selected: input.selected || event.target.checked})}/>
          破碎
        </label>}
      </ModifierEffectRow>)}
    </div>
  </div>
}

function ModifierEffectRow({effect, toggleId, input, disabled, change, children}: {
  effect: ModifierEffect; toggleId: string; input: EffectInput; disabled: boolean; change(changes: Partial<EffectInput>): void
  children: ReactNode
}) {
  return <div className="trade-modifier-effect">
    <div className="trade-modifier-content">
      <div>
        <label className="trade-modifier-label" htmlFor={toggleId}>{effect.text}</label>
        {!effect.filterable && <small className="muted">暂不可筛选</small>}
      </div>
      {children}
    </div>
    {effect.defaultMin !== undefined && <>
      <input className="trade-modifier-bound" aria-label={`${effect.text} 下限`} inputMode="decimal" placeholder="—"
        disabled={disabled} readOnly={effect.boundsLocked} value={input.min}
        onChange={event => change({min: event.target.value})}/>
      <input className="trade-modifier-bound" aria-label={`${effect.text} 上限`} inputMode="decimal" placeholder="—"
        disabled={disabled} readOnly={effect.boundsLocked} value={input.max}
        onChange={event => change({max: event.target.value})}/>
    </>}
  </div>
}

function observePopupHeight(popup: HTMLElement, layoutId: string) {
  const filters = popup.querySelector<HTMLElement>('.trade-price-filters')
  const details = popup.querySelector<HTMLElement>('.trade-price-details, .map-analysis-list')
  const results = popup.querySelector<HTMLElement>('.trade-price-result-pane')
  let frame = 0
  let lastHeight = 0
  const clippedHeight = (section: HTMLElement | null) => section ? Math.max(0, section.scrollHeight - section.clientHeight) : 0

  function schedule() {
    if (frame) return
    frame = requestAnimationFrame(() => {
      frame = 0
      const outer = Math.max(popup.getBoundingClientRect().height, popup.scrollHeight + popup.offsetHeight - popup.clientHeight)
      const sideBySide = results && filters && results.getBoundingClientRect().left >= filters.getBoundingClientRect().right
      const detailsClipped = clippedHeight(details)
      const resultsClipped = clippedHeight(results)
      const overflow = sideBySide ? Math.max(detailsClipped, resultsClipped) : detailsClipped + resultsClipped
      const height = Math.ceil(outer + overflow)
      if (height <= 0 || height === lastHeight) return
      lastHeight = height
      void invoke('trade.price.layout', {layoutId, height}).catch(error => console.warn('无法同步查价浮窗高度', error))
    })
  }

  const observer = new ResizeObserver(schedule)
  observer.observe(popup)
  for (const section of [details, results]) {
    if (section) observer.observe(section)
    if (section?.firstElementChild) observer.observe(section.firstElementChild)
  }
  schedule()
  return () => {
    observer.disconnect()
    cancelAnimationFrame(frame)
  }
}

export function TradePricePopup() {
  const [state, setState] = useState<TradePriceState>()
  const [draft, setDraft] = useState<Draft>()
  const [operation, setOperation] = useState<PriceRequest['kind']>()
  const [message, setMessage] = useState('')
  const [moreMessage, setMoreMessage] = useState('')
  const attempt = useRef(0)
  const submitting = useRef(false)
  const lastSearch = useRef<SearchParams | undefined>(undefined)
  const popup = useRef<HTMLElement>(null)
  const layoutId = state?.layoutId

  useEffect(() => {
    const dispose = subscribe(event => {
      if (event.event !== 'trade.price.changed') return
      const next = (event.data ?? undefined) as TradePriceState | undefined
      setState(next)
      if (next?.status === 'ready') {
        setDraft(next)
        lastSearch.current = undefined
      }
      if (!next || next.status === 'catalog' || next.status === 'mapAnalysis' || next.status === 'mapAnalysisError') {
        setDraft(undefined)
        lastSearch.current = undefined
        setMessage('')
        setMoreMessage('')
        ++attempt.current
      }
      if (next?.status !== 'searching' && next?.status !== 'restoring' && !(next?.status === 'result' && next.morePending)) {
        setOperation(undefined)
        submitting.current = false
      }
    })
    void invoke('trade.price.ready').catch(() => setMessage('无法加载查价窗口。'))
    return dispose
  }, [])

  useEffect(() => {
    if (layoutId && popup.current) return observePopupHeight(popup.current, layoutId)
  }, [layoutId])

  function requestPrice(request: PriceRequest) {
    if (submitting.current) return
    submitting.current = true
    if (request.kind === 'search') lastSearch.current = request.params
    setOperation(request.kind)
    setMessage('')
    setMoreMessage('')
    const requestAttempt = ++attempt.current
    void invoke(`trade.price.${request.kind}`, request.params).catch(error => {
      if (requestAttempt !== attempt.current) return
      submitting.current = false
      setOperation(undefined)
      if (request.kind === 'more') setMoreMessage(error.message)
      else setMessage(error.message)
    })
  }

  const search = (params: SearchParams) => requestPrice({kind: 'search', params})
  const busy = operation !== undefined || state?.status === 'restoring' || (state?.status === 'result' && !!state.morePending)
  const mapAnalysis = state?.status === 'mapAnalysis' || state?.status === 'mapAnalysisError'
  const label = mapAnalysis ? '地图词缀分析' : '查价'
  const title = state && 'item' in state ? state.item || label : draft?.item ?? (mapAnalysis ? label : '查价器')
  const pending = state?.status === 'catalog' ? (state.catalogNames ? '正在读取交易站物品目录…' : '正在匹配交易站词缀…')
    : state?.status === 'restoring' ? '正在恢复交易站登录…'
    : operation === 'search' || state?.status === 'searching' ? '正在查询挂牌价格…' : ''
  const result = !pending && state?.status === 'result' ? state : undefined
  const previousSearch = lastSearch.current
  const searchSeason = previousSearch && previousSearch.draftId === draft?.id && result?.total === 0 && result.league === '永久'
    ? () => search({...previousSearch, league: 'season'}) : undefined
  return <main ref={popup} className="trade-price-popup" aria-labelledby="trade-prices-heading">
    <header className="trade-price-header">
      <h1 id="trade-prices-heading">{title}</h1>
      <button type="button" className="quiet" aria-label={'关闭' + label + '浮窗'} onClick={() => {
        void invoke('trade.price.close').catch(() => setMessage('按 Esc 可关闭查价浮窗。'))
      }}>×</button>
    </header>
    {message && <p className="error" role="alert">{message}</p>}
    {(state?.status === 'error' || state?.status === 'mapAnalysisError') && !busy && !message &&
      <p className="error" role="alert">{state.message}</p>}
    {state?.status === 'mapAnalysis' ? <MapAnalysisTable analysis={state}/> : draft && !mapAnalysis ? <div className="trade-price-body" data-has-results={!!result}>
      <TradeFilters key={draft.id} draft={draft} busy={busy} pending={pending} submit={search}/>
      {result && <div className="trade-price-result-pane">
        <TradeResults result={result} searchSeason={searchSeason} busy={busy}
          more={() => requestPrice({kind: 'more', params: {layoutId: result.layoutId}})}
          message={busy ? '' : moreMessage || result.moreError || ''}/>
      </div>}
    </div> : pending && <p className="muted" role="status">{pending}</p>}
  </main>
}
