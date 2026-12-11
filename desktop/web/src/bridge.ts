type Result = { id: string; result?: unknown; error?: { message: string } }
type Event = { event: string; data: unknown }
type BufferEvent = { additionalData: unknown; getBuffer: () => ArrayBuffer }
type Bridge = {
  postMessage: (request: unknown) => void
  addEventListener(kind: 'message', callback: (event: MessageEvent) => void): void
  addEventListener(kind: 'sharedbufferreceived', callback: (event: BufferEvent) => void): void
  releaseBuffer(buffer: ArrayBuffer): void
}
const bridge = (window as unknown as { chrome?: { webview?: Bridge } }).chrome?.webview
const pending = new Map<string, { resolve(value: unknown): void; reject(error: Error): void; timeout: number }>()
const handlers = new Set<(event: Event) => void>()
const bufferHandlers = new Set<(metadata: unknown, buffer: ArrayBuffer) => void>()
let nextId = 1

bridge?.addEventListener('message', ({data}) => {
  if (!data || data.v !== 1) return
  if (typeof data.event === 'string') {
    for (const handler of handlers) handler(data as Event)
    return
  }
  const response = data as Result
  const request = pending.get(response.id)
  if (!request) return
  pending.delete(response.id)
  window.clearTimeout(request.timeout)
  if (response.error) request.reject(new Error(response.error.message))
  else request.resolve(response.result)
})

if (typeof bridge?.releaseBuffer === 'function') bridge.addEventListener('sharedbufferreceived', event => {
  const buffer = event.getBuffer()
  try {
    for (const handler of bufferHandlers) handler(event.additionalData, buffer)
  } finally {
    bridge.releaseBuffer(buffer)
  }
})

export function invoke<T = unknown>(method: string, params: object = {}): Promise<T> {
  if (!bridge) return Promise.reject(new Error('请从桌面应用打开此界面。'))
  const id = String(nextId++)
  return new Promise<T>((resolve, reject) => {
    const timeout = window.setTimeout(() => {
      pending.delete(id)
      reject(new Error('应用响应超时。'))
    }, 120_000)
    pending.set(id, {resolve: value => resolve(value as T), reject, timeout})
    bridge.postMessage({v: 1, id, method, params})
  })
}

export function subscribe(handler: (event: Event) => void) {
  handlers.add(handler)
  return () => { handlers.delete(handler) }
}

// Subscribers consume the view synchronously, before WebView2 releases the shared memory.
export function subscribeSharedBuffers(handler: (metadata: unknown, buffer: ArrayBuffer) => void) {
  bufferHandlers.add(handler)
  return () => { bufferHandlers.delete(handler) }
}
