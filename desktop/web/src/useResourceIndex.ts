import {useCallback, useEffect, useRef, useState} from 'react'
import {invoke, subscribe, subscribeSharedBuffers} from './bridge'
import type {ResourceIndexRequest, ResourceIndexResponse} from './resourceIndexWorker'
import type {ChangeSetting} from './settingsAutosave'

type Selection = {directory: string}
type Load = {id: string; selection: Promise<Selection | null>; worker?: Worker}
type OpenIndex = {worker: Worker; fileCount: number; indexId: string}
type Stage = 'choose' | 'read' | 'parse'

function errorMessage(value: unknown) {
  return value instanceof Error ? value.message : String(value)
}

export function useResourceIndex(savedDirectory: string, change: ChangeSetting, report: (error: unknown) => void) {
  const [selectedDirectory, setSelectedDirectory] = useState<string>()
  const [opened, setOpened] = useState<OpenIndex>()
  const [stage, setStage] = useState<Stage>()
  const [error, setError] = useState('')
  const [canceled, setCanceled] = useState(false)
  const load = useRef<Load>(undefined)
  const worker = useRef<Worker>(undefined)

  const releaseWorker = useCallback(() => {
    worker.current?.terminate()
    worker.current = undefined
  }, [])

  const fail = useCallback((request: Load, message: string) => {
    if (load.current !== request) return
    load.current = undefined
    if (request.worker) releaseWorker()
    setStage(undefined)
    setError(message)
  }, [releaseWorker])

  const stop = useCallback(() => {
    const request = load.current
    load.current = undefined
    if (!request) return
    if (request.worker) releaseWorker()
    void invoke('resources.cancel', {requestId:request.id}).catch(report)
  }, [releaseWorker, report])

  useEffect(() => {
    function parse(request: Load, bytes: ArrayBuffer, directory: string) {
      if (load.current !== request || request.worker) return
      const candidate = new Worker(new URL('./resourceIndexWorker.ts', import.meta.url), {type:'module'})
      request.worker = candidate
      worker.current = candidate
      candidate.addEventListener('message', ({data}: MessageEvent<ResourceIndexResponse>) => {
        if (load.current !== request) return
        if (data.kind === 'initialized') {
          const message: ResourceIndexRequest = {kind:'open', bytes}
          candidate.postMessage(message, [bytes])
        } else if (data.kind === 'ready') {
          load.current = undefined
          setStage(undefined)
          setOpened({worker:candidate, fileCount:data.fileCount, indexId:request.id})
          change('game_resource_directory', directory)
        } else if (data.kind === 'error') {
          fail(request, data.message)
        }
      })
      candidate.addEventListener('error', () => {
        if (worker.current !== candidate) return
        const message = '资源索引处理异常，请重新加载。'
        if (load.current === request) fail(request, message)
        else {
          releaseWorker()
          setOpened(undefined)
          setError(message)
        }
      })
      setStage('parse')
    }

    const unlisten = subscribeSharedBuffers((metadata, shared) => {
      const request = load.current
      const info = metadata as {kind?: string; requestId?: string} | null
      if (!request || info?.kind !== 'resources.index' || info.requestId !== request.id) return
      try {
        const bytes = shared.slice(0)
        void request.selection.then(selection => {
          if (selection) parse(request, bytes, selection.directory)
        }).catch(value => fail(request, errorMessage(value)))
      } catch (value) {
        fail(request, errorMessage(value))
      }
    })
    const unsubscribe = subscribe(event => {
      if (event.event !== 'resources.error') return
      const data = event.data as {requestId: string; message: string}
      const request = load.current
      if (request?.id === data.requestId) fail(request, data.message)
    })
    return () => {
      unlisten()
      unsubscribe()
      stop()
      releaseWorker()
    }
  }, [change, fail, releaseWorker, stop])

  const directory = selectedDirectory ?? savedDirectory

  function open(mode: 'choose' | 'reload') {
    if (load.current) return
    const id = crypto.randomUUID()
    const selection = invoke<Selection | null>('resources.open', {mode, directory, requestId:id})
    const request: Load = {id, selection}
    load.current = request
    setStage(mode === 'choose' ? 'choose' : 'read')
    setCanceled(false)
    setError('')
    void selection.then(result => {
      if (load.current !== request) return
      if (!result) {
        load.current = undefined
        setStage(undefined)
        return
      }
      releaseWorker()
      setOpened(undefined)
      setSelectedDirectory(result.directory)
      setStage('read')
    }, value => fail(request, errorMessage(value)))
  }

  function cancel() {
    stop()
    setStage(undefined)
    setCanceled(true)
  }

  return {directory, opened, stage, error, canceled, open, cancel}
}
