import {decompressUnsafe} from 'ooz-wasm'

const maximumExpandedSize = 256 * 1024 * 1024
const blockSizesOffset = 60
const bundlePrefixSize = 12
const storedBlockSize = 256 * 1024
export type ResourceRange = {offset: number; length: number; bundleSize: number}
type BundleHeader = {outputSize: number; blockSize: number; blockCount: number; payloadOffset: number; view: DataView}

function invalidBundle(resource: string) {
  return new Error(resource + '格式无效或文件不完整。')
}

function readHeader(bytes: Uint8Array, resource: string): BundleHeader {
  if (bytes.length < blockSizesOffset) throw invalidBundle(resource)
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  const outputSize = view.getUint32(0, true)
  const packedSize = view.getUint32(4, true)
  const payloadOffset = bundlePrefixSize + view.getUint32(8, true)
  const blockCount = view.getUint32(36, true)
  const blockSize = view.getUint32(40, true)
  if (!blockSize || blockSize > maximumExpandedSize || blockCount !== Math.ceil(outputSize / blockSize) ||
      payloadOffset !== blockSizesOffset + 4 * blockCount || payloadOffset + packedSize !== bytes.length) {
    throw invalidBundle(resource)
  }
  return {outputSize, blockSize, blockCount, payloadOffset, view}
}

export function decompressResourceBundle(bytes: Uint8Array, resource: string, range?: ResourceRange) {
  return resourceBundleReader(bytes, resource, false)(range)
}

export function resourceBundleReader(bytes: Uint8Array, resource: string, reuseBlocks = true) {
  const {outputSize, blockSize, blockCount, payloadOffset, view} = readHeader(bytes, resource)
  const offsets = new Uint32Array(blockCount + 1)
  offsets[0] = payloadOffset
  for (let block = 0; block < blockCount; block++) {
    const size = view.getUint32(blockSizesOffset + block * 4, true)
    if (!size || size > bytes.length - offsets[block]) throw invalidBundle(resource)
    offsets[block + 1] = offsets[block] + size
  }
  if (offsets[blockCount] !== bytes.length) throw invalidBundle(resource)
  let cachedIndex = -1
  let cached: Uint8Array | undefined
  return (range?: ResourceRange) => {
    const start = range?.offset ?? 0
    const length = range?.length ?? outputSize
    const end = start + length
    if (length > maximumExpandedSize) throw new Error('解包后的资源超过 256 MiB。')
    if (range && (range.bundleSize !== outputSize || start < 0 || length < 0 || end > outputSize)) {
      throw new Error('资源在包内的位置与索引不符，请在游戏更新完成后重新加载索引。')
    }

    const output = new Uint8Array(length)
    for (let index = Math.floor(start / blockSize); length && index < Math.ceil(end / blockSize); index++) {
      const rawStart = index * blockSize
      const rawSize = Math.min(blockSize, outputSize - rawStart)
      const from = Math.max(start, rawStart)
      const to = Math.min(end, rawStart + rawSize)
      try {
        // The decoded view lives in the WASM heap until the next call.
        const data = index === cachedIndex && cached
          ? cached : decompressUnsafe(bytes.subarray(offsets[index], offsets[index + 1]), rawSize)
        output.set(data.subarray(from - rawStart, to - rawStart), from - start)
        if (reuseBlocks && range && index !== cachedIndex && rawSize <= 4 * 1024 * 1024) { cached = data.slice(); cachedIndex = index }
      } catch (cause) {
        throw new Error(resource + '解压失败，文件可能已损坏或格式不受支持。', {cause})
      }
    }
    return output
  }
}

export function storeResourceBundle(bytes: Uint8Array<ArrayBuffer>, label: string) {
  const blockCount = Math.ceil(bytes.length / storedBlockSize)
  const payloadOffset = blockSizesOffset + 4 * blockCount
  const packedSize = bytes.length + 2 * blockCount
  if (!blockCount || payloadOffset + packedSize > maximumExpandedSize) {
    throw new Error(`${label}大小超出支持范围。`)
  }

  const packed = new Uint8Array(payloadOffset + packedSize)
  const view = new DataView(packed.buffer)
  const fields = [bytes.length, packedSize, payloadOffset - bundlePrefixSize, 12, 1,
    bytes.length, 0, packedSize, 0, blockCount, storedBlockSize]
  fields.forEach((value, index) => view.setUint32(index * 4, value, true))

  let destination = payloadOffset
  for (let block = 0; block < blockCount; block++) {
    const start = block * storedBlockSize
    const data = bytes.subarray(start, start + storedBlockSize)
    // The stock index uses 0xcc 0x06 for independent, uncompressed Oodle blocks.
    packed[destination] = 0xcc
    packed[destination + 1] = 0x06
    packed.set(data, destination + 2)
    const size = data.length + 2
    view.setUint32(blockSizesOffset + block * 4, size, true)
    destination += size
  }
  return packed.buffer
}
