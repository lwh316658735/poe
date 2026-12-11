import {decodeDdsPreview} from './ddsPreview'
import {decompressResourceBundle} from './resourceBundle'
import {VisualOverlay} from './resourceVisualOverlay'
import type {VisualProfile} from './resourceVisualModel'
import {findDatSchema} from './resourceDatSchema'
import {inspectDatTable} from './resourceDatTable'
import {resourceImageMime, type ResourceFile, type ResourcePreview} from './resourceFile'
import {ResourceIndex} from './resourceIndex'
import {normalizeResourceSearch, resourceName, type ResourceListing, type ResourceLocation} from './resourceIndexModel'

export type ResourceIndexRequest =
  | {kind: 'open'; bytes: ArrayBuffer}
  | {kind: 'list'; id: number; directory: string; page: number; search: string}
  | {kind: 'locate'; id: string; path: string}
  | {kind: 'extract'; id: string; bytes: ArrayBuffer}
  | {kind: 'visualPlan'; bytes: ArrayBuffer; profile: VisualProfile}
  | {kind: 'visualBundle'; bytes: ArrayBuffer; bundle: string}
  | {kind: 'visualFinish'; overlay: string}
  | {kind: 'gameEdition'}

export type ResourceIndexResponse =
  | {kind: 'initialized'}
  | {kind: 'ready'; fileCount: number}
  | {kind: 'listing'; id: number; result: ResourceListing}
  | {kind: 'error'; id?: number; message: string}
  | {kind: 'located'; id: string; bundle: string}
  | {kind: 'extracted'; id: string; file: ResourceFile}
  | {kind: 'fileError'; id: string; message: string}
  | {kind: 'visualError'; message: string}
  | {kind: 'visualPlanned'; bundles: string[]}
  | {kind: 'visualEdited'}
  | {kind: 'visualBuilt'; index: ArrayBuffer; bundle: ArrayBuffer; skipped: string[]}
  | {kind: 'gameEdition'; supportsOptimization: boolean}

let index: ResourceIndex | undefined
let selected: {id: string; path: string; location: ResourceLocation} | undefined
let currentListing = 0
let visualPatch: VisualOverlay | undefined
const send = (response: ResourceIndexResponse, transfer: Transferable[] = []) =>
  self.postMessage(response, {transfer})

function preview(path: string, bytes: Uint8Array): ResourcePreview {
  const name = resourceName(path)
  const lowerName = name.toLowerCase()
  if (lowerName.endsWith('.datc64')) {
    try {
      const schema = findDatSchema(lowerName.slice(0, -'.datc64'.length))
      return {kind:'table', info:inspectDatTable(bytes, schema)}
    } catch (value) {
      return {kind:'unavailable', message:value instanceof Error ? value.message : '无法解析数据表。'}
    }
  }
  if (lowerName.endsWith('.dds')) {
    try {
      return {kind:'pixels', image:decodeDdsPreview(bytes)}
    } catch (value) {
      return {kind:'unavailable', message:value instanceof Error ? value.message : '无法解码 DDS 图片。'}
    }
  }
  const mime = resourceImageMime(path)
  return mime ? {kind:'image', mime} : {kind:'unavailable', message:'此资源格式没有图片预览。'}
}

function extract(data: Extract<ResourceIndexRequest, {kind: 'extract'}>) {
  if (selected?.id !== data.id) return
  const raw = decompressResourceBundle(new Uint8Array(data.bytes), '资源包', selected.location)
  const image = preview(selected.path, raw)
  const transfer: Transferable[] = [raw.buffer]
  if (image.kind === 'pixels') transfer.push(image.image.pixels.buffer)
  send({kind:'extracted', id:data.id, file:{bytes:raw.buffer, preview:image}}, transfer)
}

self.onmessage = async ({data}: MessageEvent<ResourceIndexRequest>) => {
  try {
    if (data.kind === 'visualPlan') {
      visualPatch = new VisualOverlay(data.bytes, data.profile)
      send({kind:'visualPlanned', bundles:visualPatch.bundles()})
      return
    }
    if (data.kind === 'visualBundle' || data.kind === 'visualFinish') {
      if (!visualPatch) throw new Error('请先分析优化资源。')
      if (data.kind === 'visualBundle') {
        visualPatch.edit(data.bundle, data.bytes)
        send({kind:'visualEdited'})
      } else {
        const result = visualPatch.finish(data.overlay)
        visualPatch = undefined
        send({kind:'visualBuilt', ...result}, [result.index, result.bundle])
      }
      return
    }
    if (data.kind === 'open') {
      index = undefined
      selected = undefined
      index = ResourceIndex.open(new Uint8Array(data.bytes))
      send({kind:'ready', fileCount:index.fileCount})
      return
    }
    if (!index) return
    if (data.kind === 'gameEdition') {
      send({kind:'gameEdition', supportsOptimization:index.hasDirectory('metadata/statdescriptions') && index.hasDirectory('metadata/monsters')})
      return
    }
    if (data.kind === 'locate') {
      const location = index.locate(data.path)
      selected = {id:data.id, path:data.path, location}
      send({kind:'located', id:data.id, bundle:location.bundle})
      return
    }
    if (data.kind === 'extract') {
      extract(data)
      return
    }
    currentListing = data.id
    const isCurrent = () => currentListing === data.id
    const query = normalizeResourceSearch(data.search)
    const result = query
      ? await index.search(query, isCurrent)
      : index.list(data.directory, data.page)
    if (result && isCurrent()) send({kind:'listing', id:data.id, result})
  } catch (value) {
    const message = value instanceof Error ? value.message : String(value)
    if (data.kind === 'visualPlan' || data.kind === 'visualBundle' || data.kind === 'visualFinish') {
      send({kind:'visualError', message})
      return
    }
    if (data.kind === 'locate' || data.kind === 'extract') {
      send({kind:'fileError', id:data.id, message})
      return
    }
    if (data.kind === 'open' || data.kind === 'list' && currentListing === data.id) {
      send({kind:'error', id:data.kind === 'list' ? data.id : undefined, message})
    }
  }
}

// The WASM import initializes asynchronously before the worker is ready to receive the index.
send({kind:'initialized'})
