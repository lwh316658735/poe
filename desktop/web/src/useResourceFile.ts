import {useEffect, useState} from 'react'
import {invoke, subscribe, subscribeSharedBuffers} from './bridge'
import type {ResourceFile} from './resourceFile'
import type {ResourceIndexRequest, ResourceIndexResponse} from './resourceIndexWorker'

type State = {kind: 'loading'} | {kind: 'ready'; file: ResourceFile} | {kind: 'error'; message: string}

export function useResourceFile(worker: Worker, indexId: string, path: string) {
  const [state, set] = useState<State>({kind:'loading'})
  useEffect(() => {
    const id = crypto.randomUUID()
    let live = true
    let reading = false
    function fail(value: unknown) {
      if (live) set({kind:'error', message:value instanceof Error ? value.message : String(value)})
    }
    function post(message: ResourceIndexRequest, transfer: Transferable[] = []) {
      worker.postMessage(message, transfer)
    }
    function receive({data}: MessageEvent<ResourceIndexResponse>) {
      if (!('id' in data) || data.id !== id) return
      if (data.kind === 'located') {
        reading = true
        void invoke('resources.bundle', {requestId:id, indexId, bundle:data.bundle}).catch(value => {
          reading = false
          fail(value)
        })
      } else if (data.kind === 'extracted') {
        set({kind:'ready', file:data.file})
      } else if (data.kind === 'fileError') {
        fail(data.message)
      }
    }
    const unlisten = subscribeSharedBuffers((metadata, buffer) => {
      const data = metadata as {kind?: string; requestId?: string} | null
      if (data?.kind !== 'resources.bundle' || data.requestId !== id) return
      reading = false
      try {
        const bytes = buffer.slice(0)
        post({kind:'extract', id, bytes}, [bytes])
      } catch (value) { fail(value) }
    })
    const unsubscribe = subscribe(event => {
      if (event.event !== 'resources.error') return
      const data = event.data as {requestId: string; message: string}
      if (data.requestId !== id) return
      reading = false
      fail(data.message)
    })
    worker.addEventListener('message', receive)
    post({kind:'locate', id, path})
    return () => {
      live = false
      unlisten()
      unsubscribe()
      worker.removeEventListener('message', receive)
      if (reading) void invoke('resources.cancel', {requestId:id}).catch(console.error)
    }
  }, [worker, indexId, path])
  return state
}
