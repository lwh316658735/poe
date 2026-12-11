const defaultCameraZoom = 24
export const minimumCameraZoom = 12
export const maximumCameraZoom = 100

export function validCameraZoom(tenths: number) {
  return Number.isInteger(tenths) && tenths >= minimumCameraZoom && tenths <= maximumCameraZoom
}

export function cameraZoomDraft(savedZoom = 0) {
  const enabled = validCameraZoom(savedZoom)
  return {enabled, tenths:enabled ? savedZoom : defaultCameraZoom}
}
