import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {copyFile, mkdir, mkdtemp, readFile, readdir, rm, writeFile} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {dirname, join} from 'node:path'
import {decodeDdsPreview} from '../src/ddsPreview.ts'
import {cameraZoomDraft, maximumCameraZoom, minimumCameraZoom} from '../src/resourceCameraModel.ts'
import {datIdRows, datRows, inspectDatTable} from '../src/resourceDatTable.ts'
import {saveResourceBytes} from '../src/resourceFile.ts'
import {resourcePathHashes} from '../src/resourcePathHash.ts'
import {searchResourceMods} from '../src/resourceVisualModCatalog.ts'
import chineseModLabels from '../src/resourceVisualModLabels.zh-CN.json' with {type:'json'}

const gameDirectory = process.argv[2]
const cameraChecks = process.argv[3]
const assets = new URL('../dist/assets/', import.meta.url)
const builtWorker = (await readdir(assets)).find(name => /^resourceIndexWorker-.*\.js$/.test(name))
assert.ok(builtWorker, 'Run npm run build before checking the packaged worker')

const messages = []
const savedProcess = globalThis.process
globalThis.process = undefined
globalThis.location = new URL(builtWorker, 'https://poe.local/assets/')
globalThis.importScripts = () => assert.fail('Expected a module worker')
globalThis.self = {location, postMessage: message => messages.push(message)}
try {
  await import(new URL(builtWorker, assets).href)
} finally {
  globalThis.process = savedProcess
}
assert.deepEqual(messages.shift(), {kind:'initialized'})

const send = data => self.onmessage({data})
async function roundTrip(data) {
  await send(data)
  assert.equal(messages.length, 1)
  return messages.shift()
}
const list = (id, directory, page, search = '') => ({kind:'list', id, directory, page, search})

function words(...values) {
  const bytes = Buffer.alloc(values.length * 4)
  values.forEach((value, index) => bytes.writeUInt32LE(value, index * 4))
  return bytes
}

function bundle(data) {
  // 0x4C flags a literal Oodle block. This builds a small readable fixture without a compressor.
  const blockSize = 256 * 1024
  const blocks = []
  for (let offset = 0; offset < data.length; offset += blockSize) {
    blocks.push(Buffer.concat([Buffer.from([0x4c, 0x06]), data.subarray(offset, offset + blockSize)]))
  }
  const payload = Buffer.concat(blocks)
  return Buffer.concat([
    words(data.length, payload.length, 48 + blocks.length * 4, 12, 1, data.length, 0, payload.length, 0,
      blocks.length, blockSize, 0, 0, 0, 0, ...blocks.map(block => block.length)),
    payload,
  ])
}

function fixture(directory, names, records = names.map((_, index) => words(index, 0, 0, index, 1)), size = names.length) {
  const section = Buffer.concat([
    words(0, 1), Buffer.from(directory + '/\0'), words(0),
    ...names.flatMap(name => [words(1), Buffer.from(name + '\0')]),
  ])
  return bundle(Buffer.concat([
    words(1, 1), Buffer.from('b'), words(size, records.length), ...records,
    words(1, 0, 0, 0, section.length, section.length), bundle(section),
  ]))
}

function arrayBuffer(data) {
  const {buffer, byteOffset, byteLength} = data
  return buffer.slice(byteOffset, byteOffset + byteLength)
}

function open(data) {
  return roundTrip({kind:'open', bytes:arrayBuffer(data)})
}

function dds(width, height, dxgi, payload) {
  const header = Buffer.alloc(148)
  header.write('DDS ', 0, 4, 'ascii')
  header.writeUInt32LE(124, 4)
  header.writeUInt32LE(height, 12)
  header.writeUInt32LE(width, 16)
  header.writeUInt32LE(32, 76)
  header.writeUInt32LE(4, 80)
  header.write('DX10', 84, 4, 'ascii')
  header.writeUInt32LE(dxgi, 128)
  header.writeUInt32LE(3, 132)
  header.writeUInt32LE(1, 140)
  return Buffer.concat([header, Buffer.from(payload)])
}

async function selectedFile(id, path, getBundle) {
  const located = await roundTrip({kind:'locate', id, path})
  assert.equal(located.kind, 'located', located.message)
  const bytes = await getBundle(located.bundle)
  const extracted = await roundTrip({kind:'extract', id, bytes:arrayBuffer(bytes)})
  assert.equal(extracted.kind, 'extracted', extracted.message)
  return extracted.file
}

async function checkExtraction() {
  const texturePath = '测试/图标.dds'
  const rgba = dds(2, 1, 28, [30, 60, 90, 128, 240, 120, 64, 255])
  const offset = 256 * 1024 - 50
  const packPayload = Buffer.concat([Buffer.alloc(offset, 0x7a), rgba, Buffer.from('unrelated')])
  const [hash] = resourcePathHashes(texturePath)
  const record = words(Number(hash & 0xffffffffn), Number(hash >> 32n), 0, offset, rgba.length)
  assert.deepEqual(await open(fixture('测试', ['图标.dds'], [record], packPayload.length)), {kind:'ready', fileCount:1})
  const file = await selectedFile('local-texture', texturePath, name => {
    assert.equal(name, 'b')
    return bundle(packPayload)
  })
  assert.deepEqual(Buffer.from(file.bytes), rgba)
  assert.equal(file.preview.kind, 'pixels')
  assert.deepEqual([...file.preview.image.pixels], [30, 60, 90, 128, 240, 120, 64, 255])
  const writes = []
  await saveResourceBytes({createWritable: async () => new WritableStream({write: part => writes.push(part)})}, file.bytes)
  assert.deepEqual(Buffer.concat(writes), rgba)
  const stale = await roundTrip({kind:'extract', id:'local-texture', bytes:arrayBuffer(bundle(rgba))})
  assert.match(stale.message, /位置与索引不符/)
}

function checkDdsFormats() {
  const redColorBlock = [0, 0xf8, 0, 0, 0, 0, 0, 0]
  const pixels = (format, data) => [...decodeDdsPreview(dds(1, 1, format, data)).pixels]
  assert.deepEqual(pixels(71, redColorBlock), [255, 0, 0, 255])
  assert.deepEqual(pixels(71, [0, 0, 0, 0xf8, 3, 0, 0, 0]), [0, 0, 0, 0])
  assert.deepEqual(pixels(74, [0x08, 0, 0, 0, 0, 0, 0, 0, ...redColorBlock]), [255, 0, 0, 136])
  assert.deepEqual(pixels(77, [80, 40, 0, 0, 0, 0, 0, 0, ...redColorBlock]), [255, 0, 0, 80])
  assert.throws(() => decodeDdsPreview(dds(4, 4, 71, [0])), /不完整/)
  assert.equal(resourcePathHashes('Art/UIDivinationImages.txt')[1], 0x574cc9062dcda786n)
}

function checkDatRows() {
  const schema = {rowWidth:33, columns:[
    {label:'名称', offset:0, kind:'text'}, {label:'关联行', offset:8, kind:'foreign'},
    {label:'等级', offset:24, kind:'int'}, {label:'编号', offset:28, kind:'uint'},
    {label:'状态', offset:32, kind:'boolean'},
  ]}
  const text = Buffer.from('磨刀石 🪨\0', 'utf16le')
  const row = Buffer.alloc(33)
  row.writeUInt32LE(8, 0)
  row.writeUInt32LE(7, 8)
  row.writeInt32LE(-5, 24)
  row.writeUInt32LE(0xffffffff, 28)
  row[32] = 1
  const second = Buffer.alloc(33, 0xfe)
  const bytes = Buffer.concat([words(2), row, second, Buffer.alloc(8, 0xbb), text])
  const info = inspectDatTable(bytes, schema)
  assert.equal(info.layout, 'named')
  assert.deepEqual(datRows(arrayBuffer(bytes), info, 0, 1), [['磨刀石 🪨', 7, -5, 0xffffffff, true]])
  assert.deepEqual(datRows(arrayBuffer(bytes), info, 1, 50)[0].filter((_, i) => [0,1,4].includes(i)), [null,null,null])
  const changed = inspectDatTable(bytes, {...schema, rowWidth:34})
  assert.equal(changed.layout, 'changed')
  assert.deepEqual(datRows(arrayBuffer(bytes), changed, 0, 1), [])
  assert.match(datRows(arrayBuffer(bytes), changed, 0, 1, true)[0][0], /^08 00 00 00/)
  assert.equal(inspectDatTable(bytes).layout, 'unknown')
  assert.equal(inspectDatTable(Buffer.concat([words(0), Buffer.alloc(8, 0xbb)]), schema).rowCount, 0)
  assert.throws(() => inspectDatTable(bytes.subarray(0, 13)), /行边界无效/)
}

function checkDatArrays() {
  const schema = {rowWidth:24, columns:[
    {label:'signed', offset:0, kind:'int', bytes:2},
    {label:'unsigned', offset:2, kind:'uint', bytes:2},
    {label:'decimal', offset:4, kind:'float', bytes:4},
    {label:'values', offset:8, kind:'int', bytes:4, array:true},
  ]}
  const row = Buffer.alloc(24)
  row.writeInt16LE(-1000, 0)
  row.writeUInt16LE(65000, 2)
  row.writeFloatLE(2.5, 4)
  row.writeUInt32LE(20, 8)
  row.writeUInt32LE(8, 16)
  const values = Array.from({length:20}, (_, i) => i)
  const bytes = Buffer.concat([words(1), row, Buffer.alloc(8, 0xbb), words(...values)])
  const info = inspectDatTable(bytes, schema)
  assert.deepEqual(datRows(arrayBuffer(bytes), info, 0, 1), [[-1000, 65000, 2.5, {values:values.slice(0, 16), length:20}]])
  bytes.writeUInt32LE(0xffffffff, 4 + 8)
  assert.equal(datRows(arrayBuffer(bytes), info, 0, 1)[0][3], null)
}

function checkOptimizationSettings() {
  assert.deepEqual(cameraZoomDraft(), {enabled:false, tenths:24})
  assert.deepEqual(cameraZoomDraft(0), {enabled:false, tenths:24})
  for (const zoom of [minimumCameraZoom, 37, maximumCameraZoom]) {
    assert.deepEqual(cameraZoomDraft(zoom), {enabled:true, tenths:zoom})
  }

  const mods = searchResourceMods('')
  assert.deepEqual(mods.map(({id}) => id).sort(), Object.keys(chineseModLabels).sort())
  for (const {label, category} of mods) {
    assert.match(label, /\p{Script=Han}/u)
    assert.match(category, /\p{Script=Han}/u)
    assert.doesNotMatch(label, /[<>{}\[\]\\]/)
  }
  const damageId = 'map_monsters_damage_+%'
  const [damage] = searchResourceMods(damageId)
  assert.equal(damage.id, damageId)
  assert.ok(searchResourceMods('怪物伤害提高').includes(damage))
  assert.ok(searchResourceMods('  MONSTER DAMAGE  ').includes(damage))
  assert.ok(searchResourceMods('怪物').includes(damage))
  assert.ok(searchResourceMods('保险箱').some(mod => mod.id === 'chest_display_ice_nova'))
  assert.deepEqual(searchResourceMods('无匹配测试词缀'), [])
}

const fileNames = [...Array.from({length:205}, (_, i) => 'Item-' + String(i).padStart(3, '0') + '.dds'), '中文.datc64']
const input = fixture('数据/图标', fileNames)
assert.deepEqual(await open(input), {kind:'ready', fileCount:206})
assert.deepEqual((await roundTrip(list(1, '', 0))).result.entries, [{kind:'directory', path:'数据'}])
assert.deepEqual((await roundTrip(list(2, '数据', 0))).result.entries, [{kind:'directory', path:'数据/图标'}])
assert.equal((await roundTrip(list(3, '数据/图标', 0))).result.entries.length, 200)
const lastPage = (await roundTrip(list(4, '数据/图标', 1))).result
assert.equal(lastPage.entries.length, 6)
assert.equal(lastPage.total, 206)
const exact = (await roundTrip(list(5, '', 0, ' 数据\\图标\\ITEM-205.DDS '))).result
assert.equal(exact.total, 0)
const found = (await roundTrip(list(6, '', 0, ' 数据\\图标\\ITEM-204.DDS '))).result
assert.deepEqual(found.entries, [{kind:'file', path:'数据/图标/Item-204.dds'}])
assert.equal((await roundTrip(list(7, '', 0, '.DDS'))).result.overflow, true)

await Promise.all([send(list(8, '', 0, '不存在')), send(list(9, '数据', 0))])
assert.deepEqual(messages.map(message => message.id), [9])
messages.length = 0
assert.deepEqual(await open(fixture('另一个资源目录', ['test.txt'])), {kind:'ready', fileCount:1})
assert.equal((await roundTrip(list(10, '', 0, 'Item-'))).result.total, 0)
assert.match((await open(input.subarray(0, 12))).message, /格式无效/)
const records = [words(0, 0, 0, 0, 1), words(1, 0, 0, 1, 1)]
assert.deepEqual(await open(fixture('数据', ['test.txt'], records, 2)), {kind:'ready', fileCount:1})
assert.deepEqual((await roundTrip(list(10, '数据', 0))).result, {
  entries:[{kind:'file', path:'数据/test.txt'}], total:1,
})
assert.match((await open(fixture('数据', ['test.txt', 'extra.txt'], records.slice(0, 1)))).message, /格式无效/)
checkDdsFormats()
await checkExtraction()
checkDatRows()
checkDatArrays()
checkOptimizationSettings()

async function checkNamedTables(readBundle, basePath) {
  const base = await selectedFile('real-data', basePath, readBundle)
  assert.equal(base.preview.kind, 'table')
  assert.equal(base.preview.info.layout, 'named')
  const [name, itemClass, level] = datRows(base.bytes, base.preview.info, 0, 1)[0]
  assert.match(name, /\p{Script=Han}/u)
  assert.equal(typeof itemClass, 'number')
  assert.equal(typeof level, 'number')
  const classes = await selectedFile('real-classes', 'data/simplified chinese/itemclasses.datc64', readBundle)
  assert.equal(classes.preview.info.layout, 'named')
  assert.match(datRows(classes.bytes, classes.preview.info, itemClass, 1)[0][0], /\p{Script=Han}/u)
  for (const path of ['data/simplified chinese/mods.datc64','data/simplified chinese/activeskills.datc64']) {
    const table = await selectedFile(path, path, readBundle)
    assert.equal(table.preview.info.layout, 'named')
    assert.match(datRows(table.bytes, table.preview.info, 0, 1)[0][0], /\p{Script=Han}/u)
    assert.equal(datRows(table.bytes, table.preview.info, 50, 50).length, 50)
  }
  const achievements = await selectedFile('real-achievements', 'data/simplified chinese/achievements.datc64', readBundle)
  assert.equal(achievements.preview.info.layout, 'named')
  const description = achievements.preview.info.columns.findIndex(column => column.name === 'Description')
  assert.ok(description >= 0)
  const rows = datRows(achievements.bytes, achievements.preview.info, 0, 50)
  assert.ok(rows.some(row => typeof row[description] === 'string' && /\p{Script=Han}/u.test(row[description])))
  const changed = await selectedFile('real-changed', 'data/mapdevices.datc64', readBundle)
  assert.equal(changed.preview.info.layout, 'changed')
  assert.deepEqual(datRows(changed.bytes, changed.preview.info, 0, 1), [])
  assert.match(datRows(changed.bytes, changed.preview.info, 0, 1, true)[0][0], /^[0-9a-f]{2}/)
}

const characterPath = 'metadata/characters/character.ot'
const testOverlay = suffix => 'poedesktop_camera_' + suffix.repeat(32)
const visualProfile = (settings = {}) => ({camera:0, enabled:[], kept:{},
  minimap:{reveal:0.18,floor:'#000000',floorOpacity:0.3,edge:'#ffffff',edgeOpacity:0.1},
  colors:{dangerous:'#d12e2e'}, icons:{}, iconRows:{}, mods:{}, ...settings})

async function checkCameraFixture() {
  const source = Buffer.from('\ufeffPositioned\r\n{\r\n\tteam = 1\r\n}\r\n', 'utf16le')
  const [hash] = resourcePathHashes(characterPath)
  const record = words(Number(hash & 0xffffffffn), Number(hash >> 32n), 0, 0, source.length)
  const index = fixture('metadata/characters', ['character.ot'], [record], source.length)
  const original = name => { assert.equal(name, 'b'); return bundle(source) }
  await assert.rejects(() => buildVisual(index, visualProfile({camera:11}), original, testOverlay('a')), /1\.2–10\.0/)
  const valid = await buildVisual(index, visualProfile({camera:12}), original, testOverlay('a'))
  assert.equal(valid.kind, 'visualBuilt', valid.message)
  const invalid = name => { assert.equal(name, 'b'); return bundle(Buffer.alloc(source.length)) }
  await assert.rejects(() => buildVisual(index, visualProfile({camera:24}), invalid, testOverlay('a')), /角色资源格式/)
}

async function checkCameraCopy(root, count, texturePath, texture, executable) {
  const scratch = await mkdtemp(join(tmpdir(), 'poe-camera-copy-'))
  const bundles = join(scratch, 'Bundles2')
  const index = join(bundles, '_.index.bin')
  const readBundle = name => readFile(join(bundles, `${name}.bundle.bin`))
  try {
    await mkdir(bundles)
    await copyFile(join(root, '_.index.bin'), index)
    const baseline = await readFile(index)
    assert.equal((await open(baseline)).kind, 'ready')
    for (const path of [characterPath, texturePath]) {
      const entry = await roundTrip({kind:'locate', id:path, path})
      assert.equal(entry.kind, 'located', entry.message)
      const pathToCopy = join(bundles, `${entry.bundle}.bundle.bin`)
      await mkdir(dirname(pathToCopy), {recursive:true})
      await copyFile(join(root, `${entry.bundle}.bundle.bin`), pathToCopy)
    }
    const original = Buffer.from((await selectedFile('stock-character', characterPath, readBundle)).bytes)
    const originalText = original.toString('utf16le')
    for (const [suffix, zoom] of [['a', 24], ['b', 100]]) {
      const overlay = testOverlay(suffix)
      const patch = await buildVisual(baseline, visualProfile({camera:zoom}), readBundle, overlay)
      const newIndex = join(scratch, 'patch.index')
      const newBundle = join(scratch, 'patch.bundle')
      await writeFile(newIndex, new Uint8Array(patch.index))
      await writeFile(newBundle, new Uint8Array(patch.bundle))
      execFileSync(executable, ['--apply-copy', scratch, overlay, String(zoom), newIndex, newBundle])
      assert.deepEqual(await open(await readFile(index)), {kind:'ready', fileCount:count})
      assert.equal((await roundTrip({kind:'locate', id:'patched-character', path:characterPath})).bundle, overlay)
      const actor = await selectedFile('patched-character', characterPath, readBundle)
      const patched = Buffer.from(actor.bytes).toString('utf16le')
      const event = `\ton_initial_position_set = {CreateCameraZoomNode(5000.0, 5000.0, ${(zoom / 10).toFixed(1)});}\r\n`
      assert.ok(patched.includes('\tteam = 1\r\n' + event))
      assert.equal(patched.replace(event, ''), originalText)
    }
    const preview = await selectedFile('patched-icon', texturePath, readBundle)
    assert.deepEqual(preview.preview, texture.preview)
    const exported = []
    await saveResourceBytes({createWritable: async () => new WritableStream({write: part => exported.push(part)})}, preview.bytes)
    assert.deepEqual(Buffer.concat(exported), Buffer.from(texture.bytes))
    execFileSync(executable, ['--restore-copy', scratch])
    assert.ok((await readFile(index)).equals(baseline), 'The restored index must match the original bytes')
    assert.ok((await readdir(bundles)).every(name => !name.startsWith('poedesktop_camera_')))
    console.log('真实游戏资源副本的镜头应用、重复应用、预览、导出和还原通过')
  } finally {
    await rm(scratch, {recursive:true, force:true})
  }
}

async function buildVisual(index, profile, readBundle, overlay) {
  const plan = await roundTrip({kind:'visualPlan', bytes:arrayBuffer(index), profile})
  assert.equal(plan.kind, 'visualPlanned', plan.message)
  if (process.env.POE_FULL_VISUAL_CHECK && plan.bundles.length > 30) console.log(`批量优化读取 ${plan.bundles.length} 个资源包`)
  for (const name of plan.bundles) {
    const data = await readBundle(name)
    const edited = await roundTrip({kind:'visualBundle', bundle:name, bytes:arrayBuffer(data)})
    assert.equal(edited.kind, 'visualEdited', `${name} · ${edited.message}`)
  }
  const patch = await roundTrip({kind:'visualFinish', overlay})
  assert.equal(patch.kind, 'visualBuilt', patch.message)
  return patch
}

function visualFixture(files) {
  const groups = new Map()
  const records = []
  const pieces = []
  let position = 0
  for (const [path, text] of Object.entries(files)) {
    const slash = path.lastIndexOf('/')
    const directory = path.slice(0, slash)
    const names = groups.get(directory) ?? []
    names.push(path.slice(slash + 1))
    groups.set(directory, names)
    const bytes = Buffer.from('\ufeff' + text, 'utf16le')
    const [hash] = resourcePathHashes(path)
    records.push(words(Number(hash & 0xffffffffn), Number(hash >> 32n), 0, position, bytes.length))
    pieces.push(bytes)
    position += bytes.length
  }
  const sections = []
  const sectionRecords = []
  let offset = 0
  for (const [directory, names] of groups) {
    const section = Buffer.concat([words(0, 1), Buffer.from(directory + '/\0'), words(0),
      ...names.flatMap(name => [words(1), Buffer.from(name + '\0')])])
    sections.push(section)
    sectionRecords.push(words(0, 0, offset, section.length, section.length))
    offset += section.length
  }
  const index = bundle(Buffer.concat([words(1, 1), Buffer.from('b'), words(position, records.length), ...records,
    words(sections.length), ...sectionRecords, bundle(Buffer.concat(sections))]))
  return {index, stock:bundle(Buffer.concat(pieces))}
}

async function checkVisualSweepsFixture() {
  const weather = 'metadata/environmentsettings/demo.env'
  const particle = 'metadata/effects/spells/test/hidden.pet'
  const shop = 'metadata/effects/microtransactions/skill/test.epk'
  const object = 'metadata/objects/actor.ao'
  const portal = 'metadata/effects/spells/portal/required.pet'
  const kept = 'metadata/effects/spells/kept/visible.pet'
  const {index, stock} = visualFixture({
    [weather]:'{"fog": true, "screenspace_fog": true, "rain_intensity": 0.8, "clouds_intensity": 0.4, "player_light": [], "shadows_enabled": true}',
    [particle]:'particle', [shop]:'EffectPack', [portal]:'portal effect', [kept]:'keep this particle',
    [object]:'version 3\r\nclient {\r\nParticleEffects { name = "}" }\r\nAnimationController { keep = 1 }\r\n}',
  })
  const overlay = testOverlay('d')
  const profile = visualProfile({enabled:['fog','rain_intensity','player_light','shadows','particles','effects','mtx'],
    kept:{particles:['metadata/effects/spells/portal','metadata/effects/spells/kept']}})
  const built = await buildVisual(index, profile, () => stock, overlay)
  assert.deepEqual(built.skipped, [])
  assert.equal((await open(Buffer.from(built.index))).kind, 'ready')
  const readBundle = async name => name === overlay ? Buffer.from(built.bundle) : stock
  const read = async path => Buffer.from((await selectedFile(path, path, readBundle)).bytes).toString('utf16le').replace(/^\ufeff/, '')
  assert.match(await read(weather), /"xog": true.*"screenspace_fog": true.*"rain_intensity": 0\.0.*"clouds_intensity": 0\.4.*"xlayer_light": \[\].*"shadows_enabled": false/)
  assert.equal(await read(particle), '0')
  assert.equal(await read(shop), '')
  assert.equal(await read(portal), 'portal effect')
  assert.equal(await read(kept), 'keep this particle')
  assert.match(await read(object), /ParticleEffects \{\}\r\nAnimationController \{ keep = 1 \}/)
}

async function checkVisualCopy(root, executable) {
  const scratch = await mkdtemp(join(tmpdir(), 'poe-camera-copy-'))
  const bundles = join(scratch, 'Bundles2')
  const index = join(bundles, '_.index.bin')
  const overlay = testOverlay('c')
  const readBundle = name => readFile(join(root, `${name}.bundle.bin`))
  try {
    await mkdir(bundles)
    await copyFile(join(root, '_.index.bin'), index)
    const baseline = await readFile(index)
    const opened = await open(baseline)
    assert.equal(opened.kind, 'ready', opened.message)
    assert.equal((await roundTrip({kind:'gameEdition'})).supportsOptimization, true)
    const icons = await selectedFile('game-icons', 'data/minimapicons.datc64', readBundle)
    const iconRows = Object.fromEntries(datIdRows(icons.bytes).flatMap((id, index) => id ? [[id, index + 1]] : []))
    assert.ok(iconRows.BlightBoss > 0)
    const sweep = process.env.POE_FULL_VISUAL_CHECK ? ['fog','screenspace_fog','rain_intensity','clouds_intensity','player_light',
      'directional_light','global_illumination','shadows','particles','effects','mtx'] : []
    const profile = visualProfile({camera:24, enabled:['minimap','lifeBars','corpses','vignette','delirium','monsterIcons','colorMods', ...sweep],
      mods:{'map_monsters_damage_+%':'dangerous'}, icons:{rare:'BlightBoss', bosses:'BlightBoss', breach:'RewardChestBreach'}, iconRows})
    const patch = await buildVisual(baseline, profile, readBundle, overlay)
    assert.deepEqual(patch.skipped, [])
    const newIndex = join(scratch, 'multi.index')
    const newBundle = join(scratch, 'multi.bundle')
    await writeFile(newIndex, new Uint8Array(patch.index))
    await writeFile(newBundle, new Uint8Array(patch.bundle))
    // Only material settings are needed to check manifest persistence. The icon catalog can be read again in the UI.
    execFileSync(executable, ['--apply-copy', scratch, overlay, '24', newIndex, newBundle,
      JSON.stringify({...profile, iconRows:{}})])
    assert.equal((await open(await readFile(index))).fileCount, opened.fileCount)
    const readOverlay = name => { assert.equal(name, overlay); return readFile(join(bundles, `${name}.bundle.bin`)) }
    const actor = await selectedFile('multi-actor', characterPath, readOverlay)
    const characterText = new TextDecoder('utf-16le').decode(actor.bytes)
    assert.match(characterText, /CreateCameraZoomNode\(5000\.0, 5000\.0, 2\.4\)/)
    assert.match(characterText, /TargetMarker3/)
    const monster = await selectedFile('multi-monster', 'metadata/monsters/monster.ot', readOverlay)
    const monsterText = new TextDecoder('utf-16le').decode(monster.bytes)
    assert.match(monsterText, /base_maximum_life = 1/)
    assert.match(monsterText, /DisableRendering/)
    const minimap = await selectedFile('multi-minimap', 'shaders/minimap_visibility_pixel.hlsl', readOverlay)
    assert.match(new TextDecoder().decode(minimap.bytes), /max\(res_color, 0\.18f\)/)
    execFileSync(executable, ['--restore-copy', scratch])
    assert.ok((await readFile(index)).equals(baseline))
    assert.ok(!(await readdir(bundles)).some(name => name.startsWith('poedesktop_camera_')))
    console.log('真实国服多项优化资源与一键还原通过')
  } finally {
    await rm(scratch, {recursive:true, force:true})
  }
}

await checkCameraFixture()
await checkVisualSweepsFixture()

if (gameDirectory) {
  const bundleRoot = join(gameDirectory, 'Bundles2')
  const readBundle = name => readFile(join(bundleRoot, name + '.bundle.bin'))
  const {kind, fileCount, message} = await open(await readFile(join(bundleRoot, '_.index.bin')))
  assert.equal(kind, 'ready', message)
  assert.ok(fileCount > 0)
  const knownPaths = ['data/simplified chinese/baseitemtypes.datc64', 'art/2dart/skillicons/zigzagwand.dds']
  for (const [index, path] of knownPaths.entries()) {
    const {result} = await roundTrip(list(11 + index, '', 0, path))
    assert.ok(result.entries.some(entry => entry.path === path), path)
  }
  const icon = await selectedFile('real-icon', knownPaths[1], readBundle)
  assert.equal(Buffer.from(icon.bytes).toString('ascii', 0, 4), 'DDS ')
  assert.equal(icon.preview.kind, 'pixels')
  assert.ok(icon.preview.image.pixels.some((value, index) => index % 4 === 3 && value > 0))
  const itemPath = 'art/2ditems/jewels/hypnoticeyeunique.dds'
  const item = await selectedFile('real-item', itemPath, readBundle)
  assert.equal(item.preview.kind, 'pixels')
  assert.ok(item.preview.image.width > 0 && item.preview.image.height > 0)
  await checkNamedTables(readBundle, knownPaths[0])
  if (cameraChecks) {
    await checkCameraCopy(bundleRoot, fileCount, knownPaths[1], icon, cameraChecks)
    await checkVisualCopy(bundleRoot, cameraChecks)
  }
  console.log('真实技能图标、物品图标和数据表预览通过')
  console.log('真实游戏索引通过，路径数：' + fileCount)
}

console.log('资源 Worker 检查通过')
