import type {DdsImage} from './ddsPreview'
import type {DatTableInfo} from './resourceDatTable'

export type ResourcePreview =
  | {kind: 'pixels'; image: DdsImage}
  | {kind: 'image'; mime: string}
  | {kind: 'table'; info: DatTableInfo}
  | {kind: 'unavailable'; message: string}

export type ResourceFile = {bytes: ArrayBuffer; preview: ResourcePreview}

const imageMimeTypes: Record<string, string> = {
  avif:'image/avif', bmp:'image/bmp', gif:'image/gif', ico:'image/x-icon',
  jpg:'image/jpeg', jpeg:'image/jpeg', png:'image/png', webp:'image/webp',
}

export function resourceImageMime(path: string) {
  const dot = path.lastIndexOf('.')
  const extension = path.slice(dot + 1).toLowerCase()
  return dot > path.lastIndexOf('/') && Object.hasOwn(imageMimeTypes, extension) ? imageMimeTypes[extension] : undefined
}

export async function saveResourceBytes(file: FileSystemFileHandle, bytes: ArrayBuffer) {
  const output = await file.createWritable()
  await new Blob([bytes]).stream().pipeTo(output)
}

export function pickResourceDestination(filename: string) {
  const picker = (window as Window & {
    showSaveFilePicker?: (options: {suggestedName: string}) => Promise<FileSystemFileHandle>
  }).showSaveFilePicker
  if (!picker) throw new Error('当前 WebView2 不支持另存文件，请更新运行时后重试。')
  // Calling the picker before awaiting anything preserves the export button's user activation.
  return picker.call(window, {suggestedName:filename})
}
