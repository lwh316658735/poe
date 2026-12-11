import {resourceBundleReader, storeResourceBundle} from './resourceBundle'
import {prepareResourceOverlay, type ResourceRedirect} from './resourceIndex'
import type {ResourceLocation} from './resourceIndexModel'
import {visualRules, type VisualRule} from './resourceVisualRules'
import type {VisualProfile} from './resourceVisualModel'

type Entry = {path: string; record: number; location: ResourceLocation}
type Work = Entry & {rules: VisualRule[]}
const maxPayload = 256 * 1024 * 1024 - 8192

export class VisualOverlay {
  readonly #index: ReturnType<typeof prepareResourceOverlay>
  readonly #groups = new Map<string, Work[]>()
  readonly #redirects: ResourceRedirect[] = []
  readonly #offsets = new Map<Uint8Array, number>()
  readonly #chunks: Uint8Array[] = []
  readonly #changed = new Set<string>()
  readonly #ruleNames: string[]
  #length = 0

  constructor(index: ArrayBuffer, profile: VisualProfile) {
    const rules = visualRules(profile)
    this.#ruleNames = rules.map(rule => rule.name)
    this.#index = prepareResourceOverlay(new Uint8Array(index), path => {
      const normalized = path.toLowerCase()
      return rules.some(rule => rule.accepts(normalized) || rule.needs?.has(normalized))
    })
    const found = new Set(this.#index.entries.map(entry => entry.path.toLowerCase()))
    const compatible = rules.filter(rule => !rule.needs || [...rule.needs].every(path => found.has(path)))
    // One entry can be changed by several switches. Text edits are folded into one replacement.
    for (const entry of this.#index.entries) {
      const matching = compatible.filter(rule => rule.accepts(entry.path.toLowerCase()))
      if (!matching.length) continue
      const replacements = matching.map(rule => rule.replacement?.(entry.path.toLowerCase()))
        .filter((bytes): bytes is Uint8Array => !!bytes)
      if (replacements.length) {
        this.add(entry.record, replacements.at(-1)!)
        matching.forEach(rule => this.#changed.add(rule.name))
        continue
      }
      const name = entry.location.bundle
      const tasks = this.#groups.get(name) ?? []
      tasks.push({...entry, rules:matching})
      this.#groups.set(name, tasks)
    }
  }

  bundles() { return [...this.#groups.keys()] }

  edit(name: string, packed: ArrayBuffer) {
    const tasks = this.#groups.get(name)
    if (!tasks) throw new Error('资源包与优化任务不符。')
    const read = resourceBundleReader(new Uint8Array(packed), name)
    for (const task of tasks.sort((a, b) => a.location.offset - b.location.offset)) {
      const original = read(task.location)
      let current: Uint8Array = original
      for (const rule of task.rules) {
        const next = rule.edit?.(current, task.path.toLowerCase())
        if (!next) continue
        current = next
        this.#changed.add(rule.name)
      }
      if (current !== original) this.add(task.record, current)
    }
    this.#groups.delete(name)
  }

  finish(overlay: string) {
    if (this.#groups.size) throw new Error('还有资源包未处理。')
    const skipped = this.#ruleNames.filter(name => !this.#changed.has(name))
    if (!this.#redirects.length) throw new Error('所选功能在当前版本未找到可修改的资源。' + skipped.join('、'))
    const raw = new Uint8Array(this.#length)
    let offset = 0
    for (const bytes of this.#chunks) { raw.set(bytes, offset); offset += bytes.length }
    return {index:storeResourceBundle(this.#index.redirect(overlay, this.#length, this.#redirects), '新资源索引'),
      bundle:storeResourceBundle(raw, '优化资源包'), skipped}
  }

  private add(record: number, bytes: Uint8Array) {
    let offset = this.#offsets.get(bytes)
    if (offset === undefined) {
      offset = this.#length
      this.#length += bytes.length
      if (!bytes.length || this.#length > maxPayload) throw new Error('优化资源包超过 256 MiB，请减少同时启用的项目。')
      this.#chunks.push(bytes)
      this.#offsets.set(bytes, offset)
    }
    this.#redirects.push({record, offset, length:bytes.length})
  }
}
