export const resourcePageSize = 200

export type ResourceEntry = {kind: 'directory' | 'file'; path: string}
export type ResourceListing = {entries: ResourceEntry[]; total: number; overflow?: boolean}
export type ResourceLocation = {bundle: string; bundleSize: number; offset: number; length: number}

export function resourceName(path: string) {
  return path.slice(path.lastIndexOf('/') + 1)
}

export function normalizeResourceSearch(text: string) {
  return text.trim().replaceAll('\\', '/').toLowerCase()
}
