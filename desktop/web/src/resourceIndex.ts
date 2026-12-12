import {decompressResourceBundle} from './resourceBundle'
import {resourcePageSize, type ResourceEntry, type ResourceListing, type ResourceLocation} from './resourceIndexModel'
import {resourcePathHashes} from './resourcePathHash'

const maximumPathLength = 4096
const searchTimeSliceMs = 12
const searchClockInterval = 256
const fileRecordSize = 20
const decoder = new TextDecoder('utf-8', {fatal:true})

type PathSection = {offset: number; end: number}
type Directory = {children: string[]; sections: PathSection[]; fileCount: number}
type Bundle = {name: string; size: number}
type FileTable = {bundles: Bundle[]; records: DataView; count: number; recordsOffset: number}
export type ResourceRedirect = {record: number; offset: number; length: number}

function requireIndex(condition: unknown): asserts condition {
  if (!condition) throw new Error('资源索引格式无效或文件不完整。')
}

class IndexBytes {
  readonly view: DataView
  position = 0

  constructor(readonly bytes: Uint8Array) {
    this.view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  }

  uint32(offset = this.position) {
    requireIndex(offset >= 0 && offset <= this.bytes.length - 4)
    return this.view.getUint32(offset, true)
  }

  next() {
    const value = this.uint32()
    this.position += 4
    return value
  }

  skip(length: number) {
    requireIndex(length <= this.bytes.length - this.position)
    this.position += length
  }

  checkRecords(count: number, recordSize: number) {
    requireIndex(count * recordSize <= this.bytes.length - this.position)
  }
}

function readFileTable(index: IndexBytes, copyRecords = true): FileTable {
  const bundleCount = index.next()
  index.checkRecords(bundleCount, 8)
  const bundles: Bundle[] = []
  for (let bundle = 0; bundle < bundleCount; bundle++) {
    const length = index.next()
    requireIndex(length > 0 && length <= maximumPathLength)
    const start = index.position
    index.skip(length)
    const name = decoder.decode(index.bytes.subarray(start, index.position))
    bundles.push({name, size:index.next()})
  }
  const count = index.next()
  index.checkRecords(count, fileRecordSize)
  const start = index.position
  for (let file = 0; file < count; file++) {
    index.skip(8)
    const bundle = index.next()
    const offset = index.next()
    const length = index.next()
    requireIndex(bundle < bundleCount && offset + length <= bundles[bundle].size)
  }
  const bytes = copyRecords ? index.bytes.slice(start, index.position) : index.bytes.subarray(start, index.position)
  const records = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  return {bundles, records, count, recordsOffset:start}
}

function findFileRecord({records}: FileTable, hash: bigint) {
  const low = Number(hash & 0xffffffffn)
  const high = Number(hash >> 32n)
  for (let offset = 0; offset < records.byteLength; offset += fileRecordSize) {
    if (records.getUint32(offset, true) === low && records.getUint32(offset + 4, true) === high) return offset
  }
  return -1
}

function locateRecord(table: FileTable, path: string) {
  const [currentHash, oldHash] = resourcePathHashes(path)
  const current = findFileRecord(table, currentHash)
  const position = current >= 0 ? current : findFileRecord(table, oldHash)
  if (position < 0) throw new Error('资源在索引中没有对应的文件记录。')
  return position
}

function resourceLocation({records, bundles}: FileTable, position: number): ResourceLocation {
  const bundle = bundles[records.getUint32(position + 8, true)]
  return {bundle:bundle.name, bundleSize:bundle.size, offset:records.getUint32(position + 12, true),
    length:records.getUint32(position + 16, true)}
}

function appendBundle(index: IndexBytes, table: FileTable, bundleName: string, size: number, redirects: ResourceRedirect[]) {
  requireIndex(!table.bundles.some(bundle => bundle.name.toLowerCase() === bundleName.toLowerCase()))
  // Preserve the original hash order and copy the directory and path tables unchanged.
  const insertion = table.recordsOffset - 4
  const name = new TextEncoder().encode(bundleName)
  const entrySize = 8 + name.length
  const result = new Uint8Array(index.bytes.length + entrySize)
  const view = new DataView(result.buffer)
  result.set(index.bytes.subarray(0, insertion))
  view.setUint32(0, table.bundles.length + 1, true)
  view.setUint32(insertion, name.length, true)
  result.set(name, insertion + 4)
  view.setUint32(insertion + 4 + name.length, size, true)
  result.set(index.bytes.subarray(insertion), insertion + entrySize)
  for (const redirect of redirects) {
    const record = table.recordsOffset + entrySize + redirect.record
    view.setUint32(record + 8, table.bundles.length, true)
    view.setUint32(record + 12, redirect.offset, true)
    view.setUint32(record + 16, redirect.length, true)
  }
  return result
}

function matchResourceRecords(table: FileTable, selected: string[]) {
  const hashWords = new Map<number, Map<number, number>>()
  const matches = new Map<bigint, number>()
  for (const path of selected) for (const hash of resourcePathHashes(path)) {
    const low = Number(hash & 0xffffffffn)
    const high = Number(hash >> 32n)
    const variants = hashWords.get(low) ?? new Map()
    variants.set(high, -1)
    hashWords.set(low, variants)
  }
  const {records} = table
  for (let record = 0; record < records.byteLength; record += fileRecordSize) {
    const low = records.getUint32(record, true)
    const variants = hashWords.get(low)
    if (!variants) continue
    const high = records.getUint32(record + 4, true)
    if (!variants.has(high)) continue
    const hash = BigInt(low) | (BigInt(high) << 32n)
    requireIndex(!matches.has(hash))
    matches.set(hash, record)
  }
  return selected.map(path => {
    const [hash, legacy] = resourcePathHashes(path)
    const record = matches.get(hash) ?? matches.get(legacy)
    requireIndex(record !== undefined)
    return {path, record, location:resourceLocation(table, record)}
  })
}

export function prepareResourceOverlay(bytes: Uint8Array, select: (path: string) => boolean) {
  const index = new IndexBytes(decompressResourceBundle(bytes, '资源索引'))
  const table = readFileTable(index, false)
  const sections = readSections(index)
  const paths = new IndexBytes(decompressResourceBundle(index.bytes.subarray(index.position), '资源路径表'))
  const selected: string[] = []
  for (const section of sections) for (const path of sectionPaths(paths, section)) {
    if (select(path)) selected.push(path)
  }
  return {
    entries:matchResourceRecords(table, selected),
    redirect:(bundle: string, size: number, redirects: ResourceRedirect[]) => appendBundle(index, table, bundle, size, redirects),
  }
}

function readSections(index: IndexBytes) {
  const count = index.next()
  index.checkRecords(count, 20)
  const sections: PathSection[] = []
  for (let section = 0; section < count; section++) {
    index.skip(8) // Directory hash.
    const offset = index.next()
    const size = index.next()
    index.skip(4) // Recursive size includes descendant sections.
    if (size) sections.push({offset, end:offset + size})
  }
  return sections
}

function* sectionPaths(paths: IndexBytes, {offset, end}: PathSection) {
  requireIndex(end <= paths.bytes.length && end - offset >= 4 && paths.uint32(offset) === 0)
  let basePhase = false
  let prefixes: string[] = []
  while (offset < end) {
    requireIndex(offset + 4 <= end)
    const reference = paths.uint32(offset)
    offset += 4
    if (!reference) {
      basePhase = !basePhase
      if (basePhase) prefixes = []
      continue
    }
    const suffix = paths.bytes.subarray(offset, Math.min(end, offset + maximumPathLength + 1))
    const terminator = suffix.indexOf(0)
    requireIndex(terminator >= 0)
    const path = (prefixes[reference - 1] ?? '') + decoder.decode(suffix.subarray(0, terminator))
    requireIndex(path.length <= maximumPathLength)
    offset += terminator + 1
    if (basePhase) prefixes.push(path)
    else yield path
  }
}

function parentDirectory(path: string) {
  const slash = path.lastIndexOf('/')
  return slash < 0 ? '' : path.slice(0, slash)
}

function addDirectory(directories: Map<string, Directory>, path: string) {
  const ancestors: string[] = []
  for (let name = path; !directories.has(name); name = parentDirectory(name)) ancestors.push(name)
  for (const name of ancestors.reverse()) {
    directories.set(name, {children:[], sections:[], fileCount:0})
    directories.get(parentDirectory(name))!.children.push(name)
  }
  return directories.get(path)!
}

function catalogDirectories(paths: IndexBytes, sections: PathSection[], recordCount: number) {
  const directories = new Map<string, Directory>([['', {children:[], sections:[], fileCount:0}]])
  let fileCount = 0
  for (const section of sections) {
    let directoryPath: string | undefined
    let count = 0
    for (const path of sectionPaths(paths, section)) {
      const parent = parentDirectory(path)
      requireIndex(path && !path.startsWith('/') && !path.endsWith('/') && !path.includes('//'))
      directoryPath ??= parent
      requireIndex(parent === directoryPath && ++fileCount <= recordCount)
      count++
    }
    if (directoryPath === undefined) continue
    const directory = addDirectory(directories, directoryPath)
    directory.sections.push(section)
    directory.fileCount += count
  }
  for (const directory of directories.values()) directory.children.sort()
  // The file table can also contain records without a path in the directory table.
  return {directories, fileCount}
}

export class ResourceIndex {
  private constructor(private readonly paths: IndexBytes, private readonly directories: Map<string, Directory>,
                      private readonly filesTable: FileTable, readonly fileCount: number) {}

  hasDirectory(path: string) { return this.directories.has(path) }

  static open(bytes: Uint8Array) {
    const index = new IndexBytes(decompressResourceBundle(bytes, '资源索引'))
    const fileTable = readFileTable(index)
    const sections = readSections(index)
    const paths = new IndexBytes(decompressResourceBundle(index.bytes.subarray(index.position), '资源路径表'))
    const {directories, fileCount} = catalogDirectories(paths, sections, fileTable.count)
    return new ResourceIndex(paths, directories, fileTable, fileCount)
  }

  locate(path: string): ResourceLocation {
    return resourceLocation(this.filesTable, locateRecord(this.filesTable, path))
  }

  // 每个索引仅保留当前目录。搜索仍按索引原顺序返回首批结果。
  private pageCache?: {directory: Directory; original: string[]; sorted: string[]}

  private sortedFiles(directory: Directory) {
    if (this.pageCache?.directory === directory) return this.pageCache.sorted
    this.pageCache = undefined
    const original = [...this.files(directory)]
    if (original.length > 200_000 || original.reduce((n, path) => n + path.length, 0) > 8 * 1024 * 1024)
      return original.sort()
    const sorted = original.slice().sort()
    this.pageCache = {directory, original, sorted}
    return sorted
  }

  private *files(directory: Directory) {
    for (const section of directory.sections) yield* sectionPaths(this.paths, section)
  }

  list(path: string, page: number): ResourceListing {
    const directory = this.directories.get(path)
    if (!directory) throw new Error('资源目录不存在。')
    const start = page * resourcePageSize
    const end = start + resourcePageSize
    const entries = directory.children.slice(start, end).map<ResourceEntry>(path => ({kind:'directory', path}))
    if (end > directory.children.length && directory.fileCount) {
      const firstFile = Math.max(0, start - directory.children.length)
      const files = this.sortedFiles(directory).slice(firstFile, firstFile + resourcePageSize - entries.length)
      for (const path of files) entries.push({kind:'file', path})
    }
    return {entries, total:directory.children.length + directory.fileCount}
  }

  async search(query: string, current: () => boolean): Promise<ResourceListing | undefined> {
    const entries: ResourceEntry[] = []
    let examined = 0
    let sliceStarted = performance.now()
    for (const directory of this.directories.values()) {
      const paths = this.pageCache?.directory === directory ? this.pageCache.original : this.files(directory)
      for (const path of paths) {
        if (path.toLowerCase().includes(query)) {
          if (entries.length === resourcePageSize) return {entries, total:entries.length, overflow:true}
          entries.push({kind:'file', path})
        }
        if (++examined % searchClockInterval !== 0 || performance.now() - sliceStarted < searchTimeSliceMs) continue
        await new Promise(resolve => setTimeout(resolve, 0))
        if (!current()) return undefined
        sliceStarted = performance.now()
      }
    }
    return {entries, total:entries.length}
  }
}
