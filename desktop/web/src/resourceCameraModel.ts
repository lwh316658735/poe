export const defaultCameraZoom = '2.4'
export const minimumCameraZoom = 12
export const maximumCameraZoom = 100

export function validCameraZoom(tenths: number) {
  return Number.isInteger(tenths) && tenths >= minimumCameraZoom && tenths <= maximumCameraZoom
}
