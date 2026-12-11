import type {DatColumn, DatSchema} from './resourceDatSchema'

export type DatTableInfo = {
  rowCount: number
  rowWidth: number
  dataOffset: number
  layout: 'named' | 'unknown' | 'changed'
  columns: DatColumn[]
}
export type DatScalar = string | number | boolean | null
export type DatArray = {values: DatScalar[]; length: number}
export type DatCell = DatScalar | DatArray

const rowStart = 4
const delimiterSize = 8
const delimiterWord = 0xbbbbbbbb
const nullReference = 0xfefefefe
const maxTextUnits = 1024
const arrayPreviewLimit = 16
const rawPreviewLimit = 32
const decoder = new TextDecoder('utf-16le', {fatal:true})

function invalidDat() { return new Error('数据表的文件头或行边界无效。') }

function boundary(view: DataView, rowCount: number) {
  const last = view.byteLength - delimiterSize
  if (!rowCount) {
    if (view.getUint32(rowStart, true) === delimiterWord && view.getUint32(rowStart + 4, true) === delimiterWord) {
      return rowStart
    }
    throw invalidDat()
  }
  // The variable section can begin only at a complete row boundary.
  for (let offset = rowStart + rowCount; offset <= last; offset += rowCount) {
    if (view.getUint32(offset, true) === delimiterWord && view.getUint32(offset + 4, true) === delimiterWord) return offset
  }
  throw invalidDat()
}

export function inspectDatTable(bytes: Uint8Array, schema?: DatSchema): DatTableInfo {
  if (bytes.byteLength < rowStart + delimiterSize) throw invalidDat()
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  const rowCount = view.getUint32(0, true)
  const dataOffset = boundary(view, rowCount)
  const rowWidth = rowCount ? (dataOffset - rowStart) / rowCount : 0
  if (!schema) return {rowCount, rowWidth, dataOffset, layout:'unknown', columns:[]}
  if (rowCount && rowWidth !== schema.rowWidth) return {rowCount, rowWidth, dataOffset, layout:'changed', columns:[]}
  return {rowCount, rowWidth, dataOffset, layout:'named', columns:schema.columns}
}

function readString(view: DataView, dataOffset: number, offset: number): string | null {
  const reference = view.getUint32(offset, true)
  const start = dataOffset + reference
  if (view.getUint32(offset + 4, true) || reference < delimiterSize || start > view.byteLength - 2) return null

  const limit = Math.min(view.byteLength - 1, start + maxTextUnits * 2)
  let end = start
  while (end < limit && view.getUint16(end, true) !== 0) end += 2
  if (end >= limit && end + 1 >= view.byteLength) return null
  // A bounded preview can end between the halves of a surrogate pair.
  const clipped = end >= limit
  if (clipped && end > start && (view.getUint16(end - 2, true) & 0xfc00) === 0xd800) end -= 2
  try {
    const decoded = decoder.decode(new Uint8Array(view.buffer, view.byteOffset + start, end - start))
    return clipped ? decoded + '…' : decoded
  } catch {
    return null
  }
}

export function datIdRows(bytes: ArrayBuffer) {
  const info = inspectDatTable(new Uint8Array(bytes))
  if (info.rowWidth < 8) return []
  const view = new DataView(bytes)
  return Array.from({length:info.rowCount}, (_, row) => readString(view, info.dataOffset, rowStart + row * info.rowWidth))
}

function readScalar(view: DataView, info: DatTableInfo, offset: number, column: DatColumn): DatScalar {
  switch (column.kind) {
    case 'text': return readString(view, info.dataOffset, offset)
    case 'int': return column.bytes === 2 ? view.getInt16(offset, true) : view.getInt32(offset, true)
    case 'uint': return column.bytes === 2 ? view.getUint16(offset, true) : view.getUint32(offset, true)
    case 'float': {
      const value = view.getFloat32(offset, true)
      return Number.isFinite(value) ? value : null
    }
    case 'boolean': {
      const value = view.getUint8(offset)
      return value < 2 ? value === 1 : null
    }
    case 'foreign': {
      const value = view.getUint32(offset, true)
      return value === nullReference || view.getUint32(offset + 4, true) ? null : value
    }
  }
}

function readArray(view: DataView, info: DatTableInfo, offset: number, column: DatColumn): DatArray | null {
  const length = view.getUint32(offset, true)
  if (view.getUint32(offset + 4, true)) return null
  if (!length) return {values:[], length}
  const reference = view.getUint32(offset + 8, true)
  const start = info.dataOffset + reference
  const size = column.bytes
  if (!size || view.getUint32(offset + 12, true) || reference < delimiterSize ||
      length * size > view.byteLength - start) return null
  const values: DatScalar[] = []
  const count = Math.min(length, arrayPreviewLimit)
  for (let item = 0; item < count; item++) {
    values.push(readScalar(view, info, start + item * size, column))
  }
  return {values, length}
}

function readCell(view: DataView, info: DatTableInfo, rowOffset: number, column: DatColumn): DatCell {
  const offset = rowOffset + column.offset
  return column.array ? readArray(view, info, offset, column) : readScalar(view, info, offset, column)
}

function rawPreview(view: DataView, info: DatTableInfo, rowOffset: number) {
  const size = Math.min(info.rowWidth, rawPreviewLimit)
  const cells = new Uint8Array(view.buffer, view.byteOffset + rowOffset, size)
  const value = Array.from(cells, byte => byte.toString(16).padStart(2, '0')).join(' ')
  return info.rowWidth > rawPreviewLimit ? value + ' …' : value
}

export function datRows(bytes: ArrayBuffer, info: DatTableInfo, start: number, limit: number, showRaw = false): DatCell[][] {
  if (info.layout !== 'named' && !showRaw) return []
  const view = new DataView(bytes)
  const end = Math.min(start + limit, info.rowCount)
  const rows: DatCell[][] = []
  for (let row = start; row < end; row++) {
    const offset = rowStart + row * info.rowWidth
    rows.push(info.layout === 'named'
      ? info.columns.map(column => readCell(view, info, offset, column))
      : [rawPreview(view, info, offset)])
  }
  return rows
}
