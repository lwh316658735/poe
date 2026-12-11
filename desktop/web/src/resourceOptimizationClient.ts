import {invoke, subscribe, subscribeSharedBuffers} from './bridge'
import type {ResourceIndexRequest, ResourceIndexResponse} from './resourceIndexWorker'
import type {VisualProfile} from './resourceVisualModel'

export type OptimizationStatus = {state: 'original' | 'applied' | 'changed' | 'damaged'; zoom: number; profile: VisualProfile | null; files: number}
type Session = {indexId: string; signal: AbortSignal; operation?: string}
type Patch = {index: ArrayBuffer; bundle: ArrayBuffer}
type Listen<T> = (done: (value: T) => void, fail: (error: unknown) => void) => () => void
const responseTimeoutMs = 120_000

function waitFor<T>(signal: AbortSignal, listen: Listen<T>) {
  signal.throwIfAborted()
  return new Promise<T>((resolve, reject) => {
    const timeout = window.setTimeout(() => fail(new Error('优化设置响应超时，请刷新状态。')), responseTimeoutMs)
    const abort = () => fail(signal.reason)
    const stop = listen(done, fail)
    signal.addEventListener('abort', abort, {once:true})
    function cleanup() {
      stop()
      window.clearTimeout(timeout)
      signal.removeEventListener('abort', abort)
    }
    function done(value: T) { cleanup(); resolve(value) }
    function fail(error: unknown) { cleanup(); reject(error) }
  })
}

function awaitBuffer<T>(signal: AbortSignal, requestId: string, kind: string, consume: (memory: ArrayBuffer) => T) {
  return waitFor<T>(signal, (done, fail) => subscribeSharedBuffers((metadata, buffer) => {
    const info = metadata as {requestId?: string; kind?: string} | null
    if (info?.requestId !== requestId || info.kind !== kind) return
    try { done(consume(buffer)) } catch (error) { fail(error) }
  }))
}

function command(session: Session, method: string, requestId: string, params: object) {
  return invoke(`resources.optimization.${method}`, {indexId:session.indexId, operation:session.operation, requestId, ...params})
}

async function native<T>(session: Session, method: string, params: object = {}, hasBytes = false) {
  const requestId = crypto.randomUUID()
  const response = waitFor<T>(session.signal, (done, fail) => subscribe(event => {
    if (event.event !== 'resources.optimization.result') return
    const data = event.data as {requestId: string; result: T; error?: string}
    if (data.requestId !== requestId) return
    if (data.error) fail(new Error(data.error))
    else done(data.result)
  }))
  const bytes = hasBytes ? awaitBuffer(session.signal, requestId, 'resources.optimization.bytes', memory => memory.slice(0)) : undefined
  const [result, data] = await Promise.all([response, bytes, command(session, method, requestId, params)])
  return {result, bytes:data}
}

function workerResult<K extends ResourceIndexResponse['kind']>(worker: Worker, signal: AbortSignal, kind: K) {
  return waitFor<Extract<ResourceIndexResponse, {kind: K}>>(signal, (done, fail) => {
    function receive({data}: MessageEvent<ResourceIndexResponse>) {
      if (data.kind === 'visualError') fail(new Error(data.message))
      if (data.kind === kind) done(data as Extract<ResourceIndexResponse, {kind: K}>)
    }
    function failed() { fail(new Error('优化资源处理异常，请重试。')) }
    worker.addEventListener('message', receive)
    worker.addEventListener('error', failed)
    return () => {
      worker.removeEventListener('message', receive)
      worker.removeEventListener('error', failed)
    }
  })
}

function sendToWorker(worker: Worker, request: ResourceIndexRequest & {bytes: ArrayBuffer}) {
  worker.postMessage(request, [request.bytes])
}

async function upload(session: Session, {index, bundle}: Patch) {
  const requestId = crypto.randomUUID()
  const indexSize = index.byteLength
  const bundleSize = bundle.byteLength
  const filled = awaitBuffer(session.signal, requestId, 'resources.optimization.upload', memory => {
    if (memory.byteLength !== indexSize + bundleSize) throw new Error('优化补丁缓冲区大小不符。')
    const destination = new Uint8Array(memory)
    destination.set(new Uint8Array(index))
    destination.set(new Uint8Array(bundle), indexSize)
  })
  await Promise.all([filled, command(session, 'upload', requestId, {indexSize, bundleSize})])
}

export async function readOptimizationStatus(indexId: string, signal: AbortSignal) {
  return (await native<OptimizationStatus>({indexId, signal}, 'status')).result
}

export async function restoreOptimization(indexId: string, signal: AbortSignal) {
  return (await native<OptimizationStatus>({indexId, signal}, 'restore')).result
}

async function buildVisual(session: Session, profile: VisualProfile, progress: (text: string) => void) {
  const baseline = await native<{overlay: string}>(session, 'begin', {zoom:profile.camera, profile:{...profile, iconRows:{}}}, true)
  const worker = new Worker(new URL('./resourceIndexWorker.ts', import.meta.url), {type:'module'})
  try {
    await workerResult(worker, session.signal, 'initialized')
    const plan = workerResult(worker, session.signal, 'visualPlanned')
    sendToWorker(worker, {kind:'visualPlan', bytes:baseline.bytes!, profile})
    const {bundles} = await plan
    for (const [index, bundle] of bundles.entries()) {
      progress(`正在处理资源包 ${index + 1} / ${bundles.length}…`)
      const original = await native<null>(session, 'bundle', {bundle}, true)
      const edited = workerResult(worker, session.signal, 'visualEdited')
      sendToWorker(worker, {kind:'visualBundle', bytes:original.bytes!, bundle})
      await edited
    }
    progress('正在生成优化索引…')
    const result = workerResult(worker, session.signal, 'visualBuilt')
    const finish: ResourceIndexRequest = {kind:'visualFinish', overlay:baseline.result.overlay}
    worker.postMessage(finish)
    return await result
  } finally {
    worker.terminate()
  }
}

export async function applyVisual(indexId: string, signal: AbortSignal, profile: VisualProfile, progress: (text: string) => void) {
  const session = {indexId, signal, operation:crypto.randomUUID().replaceAll('-', '')}
  try {
    const patch = await buildVisual(session, profile, progress)
    progress('正在核对并发布优化补丁…')
    await upload(session, patch)
    return {status:(await native<OptimizationStatus>(session, 'commit')).result, skipped:patch.skipped}
  } catch (error) {
    void command(session, 'cancel', crypto.randomUUID(), {}).catch(console.error)
    throw error
  }
}
