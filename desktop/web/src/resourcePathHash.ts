const encoder = new TextEncoder()
const murmurMultiplier = 0xc6a4a7935bd1e995n
const murmurSeed = 0x1337b33fn
const murmurShift = 47n
const fnvOffset = 0xcbf29ce484222325n
const fnvPrime = 0x100000001b3n
const uint64 = (value: bigint) => BigInt.asUintN(64, value)

// Bundles2 has used MurmurHash64A for paths since 3.21.2.
function murmurHash(bytes: Uint8Array) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  let hash = murmurSeed ^ uint64(BigInt(bytes.length) * murmurMultiplier)
  let position = 0
  for (; position + 8 <= bytes.length; position += 8) {
    const word = uint64(view.getBigUint64(position, true) * murmurMultiplier)
    const mixed = uint64((word ^ (word >> murmurShift)) * murmurMultiplier)
    hash = uint64((hash ^ mixed) * murmurMultiplier)
  }
  if (position < bytes.length) {
    let tail = 0n
    for (let index = bytes.length - 1; index >= position; index--) tail = (tail << 8n) | BigInt(bytes[index])
    hash = uint64((hash ^ tail) * murmurMultiplier)
  }
  hash = uint64((hash ^ (hash >> murmurShift)) * murmurMultiplier)
  return hash ^ (hash >> murmurShift)
}

function legacyHash(path: string) {
  let hash = fnvOffset
  for (const byte of encoder.encode(path + '++')) hash = uint64((hash ^ BigInt(byte)) * fnvPrime)
  return hash
}

export function resourcePathHashes(path: string) {
  const normalized = path.toLowerCase()
  return [murmurHash(encoder.encode(normalized)), legacyHash(normalized)] as const
}
