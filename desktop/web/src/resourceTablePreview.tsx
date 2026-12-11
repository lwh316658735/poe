import {useMemo, useRef, useState} from 'react'
import type {DatColumn} from './resourceDatSchema'
import {datRows, type DatCell, type DatScalar, type DatTableInfo} from './resourceDatTable'
import {useResourceFile} from './useResourceFile'

const pageSize = 50
const numberFormat = new Intl.NumberFormat('zh-CN')
const layoutMessages = {
  unknown:'此表暂无可用的字段定义。',
  changed:'此表的行宽与已知布局不同。',
}

type Table = {bytes: ArrayBuffer; info: DatTableInfo}
type ItemClassName = (row: number) => string | undefined

function displayScalar(value: DatScalar, column?: DatColumn, itemClassName?: ItemClassName) {
  if (value === null || value === '') return '—'
  if (typeof value === 'boolean') return value ? '是' : '否'
  if (column?.reference === 'itemClasses' && typeof value === 'number') {
    return itemClassName?.(value) || '第 ' + value + ' 行'
  }
  return value
}

function displayCell(value: DatCell, column?: DatColumn, itemClassName?: ItemClassName) {
  if (!value || typeof value !== 'object') return displayScalar(value, column, itemClassName)
  const list = value.values.map(item => displayScalar(item, column, itemClassName)).join(', ')
  const remaining = value.length > value.values.length ? ' …（共 ' + value.length + ' 项）' : ''
  return '[' + list + remaining + ']'
}

function TablePreview({bytes, info, itemClassName}: Table & {itemClassName?: ItemClassName}) {
  const [page, setPage] = useState(0)
  const [showRaw, setShowRaw] = useState(false)
  const scroll = useRef<HTMLDivElement>(null)
  const start = page * pageSize
  const pageCount = Math.ceil(info.rowCount / pageSize)
  const rows = useMemo(() => datRows(bytes, info, start, pageSize, showRaw), [bytes, info, start, showRaw])
  const headings = info.layout === 'named' ? info.columns.map(column => column.label) : ['原始行（最多 32 字节）']

  function go(target: number) {
    setPage(target)
    if (scroll.current) scroll.current.scrollTop = 0
  }

  return <section className="resource-data stack" aria-label="数据表预览">
    <div className="toolbar resource-data-controls">
      <span className="muted" role="status">
        {numberFormat.format(info.rowCount)} 行{info.layout !== 'named' && ' · 每行 ' + info.rowWidth + ' 字节'}
      </span>
      {rows.length > 0 && pageCount > 1 && <div className="toolbar" aria-label="数据表分页">
        <button type="button" disabled={!page} onClick={() => go(page - 1)}>上一页</button>
        <span className="muted">第 {page + 1} / {pageCount} 页</span>
        <button type="button" disabled={page + 1 >= pageCount} onClick={() => go(page + 1)}>下一页</button>
      </div>}
    </div>
    {info.layout !== 'named' && <div className="toolbar">
      <p className="muted">{layoutMessages[info.layout]}</p>
      {info.rowCount > 0 && <button type="button" aria-expanded={showRaw} onClick={() => setShowRaw(!showRaw)}>
        {showRaw ? '隐藏原始字节' : '查看原始字节'}
      </button>}
    </div>}
    {!info.rowCount && <p className="muted">此数据表为空。</p>}
    {rows.length > 0 &&
      <div className="resource-data-scroll sheet" ref={scroll} tabIndex={0} role="region" aria-label="数据表行">
        <table className="resource-data-table">
          <thead><tr><th scope="col">行号</th>{headings.map((heading, index) =>
            <th key={info.columns[index]?.offset ?? index} scope="col">{heading}</th>)}</tr></thead>
          <tbody>{rows.map((row, index) => <tr key={start + index}>
            <th scope="row">{start + index}</th>
            {row.map((value, column) => <td key={column}>
              {displayCell(value, info.columns[column], itemClassName)}
            </td>)}
          </tr>)}</tbody>
        </table>
      </div>}
  </section>
}

function WithItemClasses({worker, indexId, path, ...table}: Table & {worker: Worker; indexId: string; path: string}) {
  const directory = path.slice(0, path.lastIndexOf('/') + 1)
  const state = useResourceFile(worker, indexId, directory + 'itemclasses.datc64')
  function itemClassName(row: number) {
    if (state.kind !== 'ready' || state.file.preview.kind !== 'table') return undefined
    const {info} = state.file.preview
    if (info.layout !== 'named') return undefined
    const nameIndex = info.columns.findIndex(column => column.name === 'Name')
    const name = datRows(state.file.bytes, info, row, 1)[0]?.[nameIndex]
    return typeof name === 'string' ? name : undefined
  }
  return <TablePreview {...table} itemClassName={itemClassName}/>
}

export function ResourceTablePreview({worker, indexId, path, ...table}: Table & {
  worker: Worker; indexId: string; path: string
}) {
  return table.info.columns.some(column => column.reference === 'itemClasses')
    ? <WithItemClasses {...table} worker={worker} indexId={indexId} path={path}/>
    : <TablePreview {...table}/>
}
