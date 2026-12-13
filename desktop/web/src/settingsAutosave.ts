import {useCallback, useRef, useState} from 'react'
import {invoke} from './bridge'
import type {Fields} from './model'

export type ChangeSetting = (key: string, value: boolean | number | string | null) => void

export function useSettingsAutosave(confirm: (settings: Fields) => void, report: (error: unknown) => void) {
  const [pending, setPending] = useState<Fields>({})
  const queued = useRef<Fields>({})
  const inFlight = useRef<Fields>({})
  const saving = useRef<Promise<{error: unknown} | undefined>>(undefined)

  const saveQueued = useCallback(async () => {
    let failure: {error: unknown} | undefined
    try {
      while (Object.keys(queued.current).length) {
        const changes = queued.current
        queued.current = {}
        inFlight.current = changes
        try {
          confirm(await invoke<Fields>('config.updateSettings', {changes}))
        } catch (error) {
          failure = {error}
          report(error)
        } finally {
          inFlight.current = {}
          setPending(queued.current)
        }
      }
      return failure
    } finally {
      saving.current = undefined
    }
  }, [confirm, report])

  const change = useCallback<ChangeSetting>((key, value) => {
    queued.current = {...queued.current, [key]:value}
    setPending({...inFlight.current, ...queued.current})
    saving.current ??= Promise.resolve().then(saveQueued)
  }, [saveQueued])

  const wait = useCallback(async () => {
    while (saving.current) {
      const failure = await saving.current
      if (failure) throw failure.error
    }
  }, [])

  return {pending, change, wait}
}
