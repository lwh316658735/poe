import type {Game} from './model'

const minWidth = 800
const minHeight = 600
const maxDimension = 2147483647
export const minimumResolution = `${minWidth}×${minHeight}`

export function isSupportedResolution(value: unknown): value is string {
  if (typeof value !== 'string') return false
  const match = value.match(/^([1-9][0-9]{0,9})x([1-9][0-9]{0,9})$/)
  if (!match || match[0] !== value) return false
  const width = Number(match[1])
  const height = Number(match[2])
  return width >= minWidth && height >= minHeight && width <= maxDimension && height <= maxDimension
}

export function isCoordinateGroup(value: string) {
  return value === 'default' || isSupportedResolution(value)
}

export function currentGameResolution({available, resolution}: Game) {
  return available && isSupportedResolution(resolution) ? resolution : undefined
}
