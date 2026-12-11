export type DdsImage = {width: number; height: number; pixels: Uint8ClampedArray<ArrayBuffer>}
type PixelFormat = 'rgba' | 'bgra' | 'rgbx' | 'bgrx' | 'bc1' | 'bc2' | 'bc3'
type Surface = {width: number; height: number; offset: number; pitch: number; format: PixelFormat}

const legacyHeaderSize = 128
const dx10HeaderSize = 148
const maxPreviewDimension = 4096
const dxgiFormats: Partial<Record<number, PixelFormat>> = {
  28:'rgba', 29:'rgba', 71:'bc1', 72:'bc1', 74:'bc2', 75:'bc2', 77:'bc3', 78:'bc3',
  87:'bgra', 88:'bgrx', 91:'bgra', 93:'bgrx',
}
const legacyFormats: Record<string, PixelFormat> = {DXT1:'bc1', DXT3:'bc2', DXT5:'bc3'}

function invalidDds() { return new Error('DDS 图片不完整或文件头无效。') }
function unsupportedDds() { return new Error('此 DDS 像素格式暂时无法预览。') }

function legacyColorFormat(view: DataView): PixelFormat {
  const red = view.getUint32(92, true)
  const green = view.getUint32(96, true)
  const blue = view.getUint32(100, true)
  const alpha = view.getUint32(104, true)
  if (view.getUint32(88, true) === 32 && green === 0x0000ff00 && (alpha === 0 || alpha === 0xff000000)) {
    if (red === 0x000000ff && blue === 0x00ff0000) return alpha ? 'rgba' : 'rgbx'
    if (red === 0x00ff0000 && blue === 0x000000ff) return alpha ? 'bgra' : 'bgrx'
  }
  throw unsupportedDds()
}

function readSurface(bytes: Uint8Array, view: DataView): Surface {
  if (bytes.length < legacyHeaderSize || view.getUint32(0, true) !== 0x20534444 ||
      view.getUint32(4, true) !== 124 || view.getUint32(76, true) !== 32) throw invalidDds()
  const width = view.getUint32(16, true)
  const height = view.getUint32(12, true)
  if (!width || !height) throw invalidDds()
  if (Math.max(width, height) > maxPreviewDimension) throw new Error('图片超过 4096 像素的预览尺寸限制。')
  if (view.getUint32(112, true) & 0x00200200) throw unsupportedDds() // Volume or cubemap.
  const fourCC = String.fromCharCode(...bytes.subarray(84, 88))
  const dx10 = fourCC === 'DX10'
  if (dx10 && bytes.length < dx10HeaderSize) throw invalidDds()
  if (dx10 && (view.getUint32(132, true) !== 3 || view.getUint32(140, true) !== 1 ||
      (view.getUint32(136, true) & 4) !== 0)) throw unsupportedDds()
  const format = dx10 ? dxgiFormats[view.getUint32(128, true)] :
    (view.getUint32(80, true) & 4) ? legacyFormats[fourCC] : legacyColorFormat(view)
  if (!format) throw unsupportedDds()
  const pitch = (view.getUint32(8, true) & 8) !== 0 ? view.getUint32(20, true) : width * 4
  return {width, height, offset:dx10 ? dx10HeaderSize : legacyHeaderSize, pitch, format}
}

function decodeColorRows(bytes: Uint8Array, surface: Surface, pixels: Uint8ClampedArray) {
  const {width, height, offset, pitch, format} = surface
  if (pitch < width * 4 || offset + pitch * (height - 1) + width * 4 > bytes.length) throw invalidDds()
  const blueFirst = format[0] === 'b'
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const source = offset + y * pitch + x * 4
      const destination = (y * width + x) * 4
      pixels[destination] = bytes[source + (blueFirst ? 2 : 0)]
      pixels[destination + 1] = bytes[source + 1]
      pixels[destination + 2] = bytes[source + (blueFirst ? 0 : 2)]
      pixels[destination + 3] = format.endsWith('a') ? bytes[source + 3] : 255
    }
  }
}

function unpack565(value: number, palette: Uint8Array, offset: number) {
  const red = value >>> 11
  const green = (value >>> 5) & 63
  const blue = value & 31
  palette[offset] = (red << 3) | (red >>> 2)
  palette[offset + 1] = (green << 2) | (green >>> 4)
  palette[offset + 2] = (blue << 3) | (blue >>> 2)
  palette[offset + 3] = 255
}

function makeColorPalette(view: DataView, offset: number, format: PixelFormat, palette: Uint8Array) {
  const first = view.getUint16(offset, true)
  const second = view.getUint16(offset + 2, true)
  const transparent = format === 'bc1' && first <= second
  unpack565(first, palette, 0)
  unpack565(second, palette, 4)
  for (let channel = 0; channel < 3; channel++) {
    const a = palette[channel]
    const b = palette[channel + 4]
    palette[channel + 8] = transparent ? (a + b) / 2 : (2 * a + b) / 3
    palette[channel + 12] = transparent ? 0 : (a + 2 * b) / 3
  }
  palette[11] = 255
  palette[15] = transparent ? 0 : 255
}

function makeAlphaPalette(bytes: Uint8Array, offset: number, palette: Uint8Array) {
  const a = bytes[offset]
  const b = bytes[offset + 1]
  palette[0] = a
  palette[1] = b
  const divisor = a > b ? 7 : 5
  for (let index = 1; index < divisor; index++) palette[index + 1] = ((divisor - index) * a + index * b) / divisor
  if (a <= b) {
    palette[6] = 0
    palette[7] = 255
  }
}

function pixelAlpha(bytes: Uint8Array, offset: number, pixel: number, format: PixelFormat, alpha: Uint8Array, fallback: number) {
  if (format === 'bc2') return ((bytes[offset + (pixel >> 1)] >>> ((pixel & 1) * 4)) & 15) * 17
  if (format === 'bc3') {
    const bit = pixel * 3
    const byte = offset + 2 + (bit >> 3)
    return alpha[((bytes[byte] | (bytes[byte + 1] << 8)) >>> (bit & 7)) & 7]
  }
  return fallback
}

function decodeBlocks(bytes: Uint8Array, view: DataView, surface: Surface, pixels: Uint8ClampedArray) {
  const {width, height, offset, format} = surface
  const size = format === 'bc1' ? 8 : 16
  const blocksWide = Math.ceil(width / 4)
  const count = blocksWide * Math.ceil(height / 4)
  if (offset + size * count > bytes.length) throw invalidDds()
  const colors = new Uint8Array(16)
  const alpha = new Uint8Array(8)
  for (let block = 0; block < count; block++) {
    const start = offset + block * size
    const colorOffset = start + size - 8
    const selectors = view.getUint32(colorOffset + 4, true)
    makeColorPalette(view, colorOffset, format, colors)
    if (format === 'bc3') makeAlphaPalette(bytes, start, alpha)
    const blockX = (block % blocksWide) * 4
    const blockY = Math.floor(block / blocksWide) * 4
    for (let pixel = 0; pixel < 16; pixel++) {
      const x = blockX + (pixel % 4)
      const y = blockY + (pixel >> 2)
      if (x >= width || y >= height) continue
      const target = (y * width + x) * 4
      const color = ((selectors >>> (pixel * 2)) & 3) * 4
      pixels[target] = colors[color]
      pixels[target + 1] = colors[color + 1]
      pixels[target + 2] = colors[color + 2]
      pixels[target + 3] = pixelAlpha(bytes, start, pixel, format, alpha, colors[color + 3])
    }
  }
}

export function decodeDdsPreview(bytes: Uint8Array): DdsImage {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  const surface = readSurface(bytes, view)
  const {width, height} = surface
  const pixels = new Uint8ClampedArray(width * height * 4)
  if (surface.format.startsWith('bc')) decodeBlocks(bytes, view, surface, pixels)
  else decodeColorRows(bytes, surface, pixels)
  return {width, height, pixels}
}
