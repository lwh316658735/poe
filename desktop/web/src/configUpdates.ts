import type {ConfigName, Edit, State} from './model'

export type Update = {document: ConfigName; version: number; value?: object; entries?: Record<string, unknown>;
  task?: State['reforge']['tasks'][string] | State['timing']['tasks'][string]; task_counter?: number}

export function applyUpdate(state: State, result: Update, edit?: Edit): State {
  const {document, version} = result
  if (state.versions[document] >= version) return state
  const versions = {...state.versions, [document]:version}
  if (result.value) return {...state, versions, [document]:result.value}
  if (edit && 'resolution' in edit && result.entries)
    return {...state, versions, coordinates:{...state.coordinates, [edit.resolution]:result.entries}}
  if (edit && (document === 'timing' || document === 'reforge')) {
    const tasks = edit.op === 'clear' ? {} : {...state[document].tasks}
    if ('id' in edit) {
      if (result.task) tasks[edit.id] = result.task
      else delete tasks[edit.id]
    }
    return {...state, versions, [document]:{...state[document], tasks, task_counter:result.task_counter}}
  }
  return state
}
