import assert from 'node:assert/strict'
import {applyUpdate} from '../src/configUpdates.ts'

const handlers = new Map()
let sent = 0
let released = 0
const webview = {
  addEventListener(name, handler) { handlers.set(name, handler) },
  postMessage({id, method}) {
    if (method === 'buffer.released') { released++; return }
    sent++
    if (method === 'failed') throw new Error('同步发送失败')
    handlers.get('message')({data:{v:1, id, result:true}})
  },
  releaseBuffer() { released++ }
}
globalThis.window = {chrome:{webview}, setTimeout, clearTimeout}
const {invoke, subscribeSharedBuffers} = await import('../src/bridge.ts')
await assert.rejects(invoke('config.mutate', {value:'中'.repeat(2_097_152)}), /通信上限/)
assert.equal(sent, 0)
await assert.rejects(invoke('failed'), /同步发送失败/)
assert.ok(await invoke('config.mutate', {id:'1'}))
const unsubscribe = subscribeSharedBuffers(() => { throw new Error('预览异常') })
assert.throws(() => handlers.get('sharedbufferreceived')({additionalData:{transfer:'a'}, getBuffer:() => new ArrayBuffer(10)}), /预览异常/)
unsubscribe()
assert.equal(released, 2)
const initial = {versions:{timing:0, coordinates:0}, timing:{tasks:{}, custom:true}, coordinates:{}}
const save = (state, id, version) => applyUpdate(state, {
  document:'timing', version, task:{id:Number(id)}, task_counter:version,
}, {op:'put', id})
const both = save(save(initial, '1', 1), '2', 2)
assert.deepEqual(Object.keys(both.timing.tasks), ['1', '2'])
assert.equal(both.timing.custom, true)
assert.equal(applyUpdate(both, {document:'timing', version:1, value:{tasks:{}}}), both)
const deleted = applyUpdate(both, {document:'timing', version:3, task:null, task_counter:2}, {op:'remove', id:'1'})
assert.deepEqual(Object.keys(deleted.timing.tasks), ['2'])
const updated = applyUpdate(both, {document:'coordinates', version:1, entries:{item:[1,2]}}, {resolution:'800x600'})
assert.equal(updated.timing, both.timing)
assert.deepEqual(updated.coordinates['800x600'].item, [1,2])
console.log('通信边界与增量保存检查通过')
