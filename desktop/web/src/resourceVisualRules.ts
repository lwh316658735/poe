import {updateCharacter} from './resourceCameraPatch'
import {componentBlocks, encodeUtf16, resourceText, rewriteBlocks} from './resourceVisualText'
import {rgb, visualKeep, type Sweep, type VisualProfile} from './resourceVisualModel'
import {recolorModDescriptions} from './resourceVisualMods'
import {planIconEdits} from './resourceVisualIcons'

export const visualPaths = {
  camera:'metadata/characters/character.ot', monster:'metadata/monsters/monster.ot',
  minimapVisibility:'shaders/minimap_visibility_pixel.hlsl', minimapBlend:'shaders/minimap_blending_pixel.hlsl',
  filters:'shaders/postprocessuber.hlsl',
  delirium:'metadata/effects/environment/league_affliction/', environment:'metadata/environmentsettings/',
} as const

export type VisualRule = {
  name: string
  accepts: (path: string) => boolean
  edit?: (bytes: Uint8Array, path: string) => Uint8Array | undefined
  replacement?: (path: string) => Uint8Array | undefined
  needs?: ReadonlySet<string>
}

export function editVisualText(edit: (text: string, path: string) => string | undefined) {
  return (bytes: Uint8Array, path: string) => {
    const source = resourceText(bytes)
    const updated = edit(source.text, path)
    return updated === undefined || updated === source.text ? undefined : source.encode(updated)
  }
}

function exact(name: string, target: string, edit: (text: string) => string | undefined): VisualRule {
  return {name, accepts:path => path === target, edit:editVisualText(edit)}
}

const envKeys = ['fog', 'screenspace_fog', 'area', 'effect_spawner', 'post_processing', 'directional_light', 'player_light',
  'environment_mapping', 'global_illumination'] as const
const envNumbers = ['rain_intensity', 'clouds_intensity'] as const

function environment(profile: VisualProfile): VisualRule | undefined {
  const enabled = new Set(profile.enabled)
  const keys = envKeys.filter(key => enabled.has(key))
  const numbers = envNumbers.filter(key => enabled.has(key))
  const shadows = enabled.has('shadows')
  if (!keys.length && !numbers.length && !shadows) return
  return {name:'环境与光照', accepts:path => path.startsWith(visualPaths.environment) && path.endsWith('.env'),
    edit:editVisualText(text => {
      for (const key of keys) text = text.replaceAll(new RegExp(`"${key}"(?=\\s*:)`, 'g'), `"x${key.slice(1)}"`)
      for (const key of numbers) text = text.replaceAll(new RegExp(`("${key}"\\s*:\\s*)-?\\d+(?:\\.\\d+)?`, 'g'), (_, prefix) => `${prefix}0.0`)
      return shadows ? text.replaceAll(/("shadows_enabled"\s*:\s*)true\b/g, '$1false') : text
    })}
}

function shaderNumber(value: number) {
  if (!Number.isFinite(value) || value < 0 || value > 12) throw new Error('小地图数值无效。')
  return value.toFixed(5).replace(/(\.\d*?[1-9])0+$|\.0+$/, (_, decimals) => decimals ?? '.0') + 'f'
}

function shaderColor(color: string, gain: number, opacity: number) {
  return `float4(${[...rgb(color).map(value => value / 255 * gain), opacity].map(shaderNumber).join(', ')})`
}

function minimap(profile: VisualProfile): VisualRule[] {
  const {reveal, floor, floorOpacity, edge, edgeOpacity} = profile.minimap
  const fill = shaderColor(floor, 1, floorOpacity)
  const margin = shaderColor(edge, 12, edgeOpacity)
  return [exact('小地图可见度', visualPaths.minimapVisibility, text => text.replace(
    /(res_color\s*=\s*float4\(\s*1\.0f\s*,\s*0\.0f\s*,\s*0\.0f\s*,\s*1\.0f\s*\);[^\S\r\n]*)(\r?\n)/,
    (_, line, newline) => `${line}${newline}\tres_color = max(res_color, ${shaderNumber(reveal)});${newline}`)),
  exact('小地图颜色', visualPaths.minimapBlend, text => {
    const walkable = /float4 walkable_color\s*=\s*float4\([^;]*\);/
    const wall = /float4 walkability_map_color\s*=\s*lerp\(walkable_color,\s*float4\([^)]*\),\s*walkable_to_edge_ratio\);/
    if (!walkable.test(text) || !wall.test(text)) return
    return text.replace(walkable, `float4 walkable_color = ${fill};`)
      .replace(wall, `float4 walkability_map_color = lerp(walkable_color, ${margin}, walkable_to_edge_ratio);`)
  })]
}

function monster(text: string, lifeBars: boolean, corpses: boolean) {
  const newline = text.includes('\r\n') ? '\r\n' : '\n'
  if (lifeBars) text = text.replace(/^([\t ]*)item_drop_slots[\t ]*=[\t ]*1[\t ]*(\r?\n)/m, (line, indent) =>
    /\bbase_maximum_(?:life|energy_shield)\s*=/.test(text) ? line
      : line + [`${indent}base_maximum_energy_shield = 1`, `${indent}base_maximum_life = 1`, ''].join(newline))
  if (!corpses) return text
  const blocks = componentBlocks(text)
  const life = blocks.find(block => block.name === 'Life' && !text.slice(block.open + 1, block.end).trim())
  const actor = blocks.find(block => block.name === 'Actor')
  if (!life || !actor || /\bon_start_Revive\s*=/.test(text)) return text
  return rewriteBlocks(text, [
    {start:life.open + 1, end:life.end, value:[
      '', '\ton_spawned_dead = {RemoveEffects(); DisableRendering();}',
      '\ton_death = {Delay( 1.0, { DisableRendering(); } );}', '',
    ].join(newline)},
    {start:actor.end, end:actor.end, value:`\ton_start_Revive = {RemoveEffects(); EnableRendering();}${newline}`},
  ])
}

function delirium(text: string) {
  const fromFmt = /extends\s+"Metadata\/FmtParent"/i.test(text)
  const newline = text.includes('\r\n') ? '\r\n' : '\n'
  if (fromFmt) return ['version 3', 'extends "Metadata/FmtParent"', ...(/AnimatedRender/.test(text)
    ? ['', 'client', '{', '\tAnimatedRender', '\t{', '\t\tcannot_be_disabled = true', '\t}', '}'] : [])].join(newline)
  if (!/extends\s+"Metadata\/Parent"/i.test(text)) return
  const blocks = componentBlocks(text)
  const keep = new Set(['BaseAnimationEvents', 'AnimationController', 'ClientAnimationController', 'BoneGroups'])
  const edits = blocks.flatMap(block => block.name === 'client'
    ? componentBlocks(text, block.open + 1, block.end).filter(child => !keep.has(child.name))
    : [])
  return rewriteBlocks(text, edits.map(block => ({start:block.open + 1, end:block.end, value:''})))
}

const shopRoot = 'metadata/effects/microtransactions'
const effectBlocks = new Set(['ParticleEffects', 'TrailsEffects', 'AnimatedRender', 'FixedMesh', 'DecalEvents',
  'WindEvents', 'Lights', 'EffectPack', 'ScreenShake'])

function cleanObject(text: string) {
  const parts = componentBlocks(text).filter(part => part.name === 'client')
    .flatMap(part => componentBlocks(text, part.open + 1, part.end))
  return rewriteBlocks(text, parts.filter(part => effectBlocks.has(part.name))
    .map(part => ({start:part.open + 1, end:part.end, value:''})))
}

function sweep(profile: VisualProfile, name: Sweep): VisualRule {
  const kept = profile.kept[name] ?? visualKeep[name]
  const blankParticle = encodeUtf16('0')
  const blankEffect = encodeUtf16('')
  const extensions = {particles:/\.(pet|trl)$/, effects:/\.(epk|ao)$/, mtx:/\.(pet|trl|epk|ao)$/}
  return {name, accepts:path => path.startsWith('metadata/') && path.startsWith(shopRoot + '/') === (name === 'mtx') &&
      extensions[name].test(path) && !kept.some(keep => path.startsWith(keep)),
    replacement:path => /\.(pet|trl)$/.test(path) ? blankParticle : path.endsWith('.epk') ? blankEffect : undefined,
    edit:editVisualText(cleanObject)}
}

export function visualRules(profile: VisualProfile): VisualRule[] {
  const rules: VisualRule[] = []
  const enabled = new Set(profile.enabled)
  if (profile.camera) rules.push({name:'镜头距离', accepts:path => path === visualPaths.camera, edit:bytes => updateCharacter(bytes, profile.camera)})
  if (enabled.has('minimap')) rules.push(...minimap(profile))
  if (enabled.has('lifeBars') || enabled.has('corpses')) rules.push(exact('怪物血条与尸体', visualPaths.monster,
    text => monster(text, enabled.has('lifeBars'), enabled.has('corpses'))))
  const env = environment(profile)
  if (env) rules.push(env)
  const filters = [['vignette','vignette_enable'], ['depth_of_field','dof_enable'], ['desaturation','desaturation_enable']] as const
  const removed = filters.filter(([key]) => enabled.has(key))
  if (removed.length) rules.push(exact('屏幕滤镜', visualPaths.filters, text => {
    for (const [, flag] of removed) text = text.replace(new RegExp(`(\\bif\\s*\\(\\s*)${flag}(?=\\s*\\))`), (_, prefix) => `${prefix}0`)
    return text
  }))
  if (enabled.has('delirium')) rules.push({name:'谵妄', accepts:path => path.startsWith(visualPaths.delirium) && /\.aoc?$/.test(path),
    edit:editVisualText(delirium)})
  for (const key of ['particles', 'effects', 'mtx'] as const) if (enabled.has(key)) rules.push(sweep(profile, key))
  if (enabled.has('colorMods')) rules.push({name:'词缀着色',
    accepts:path => /^metadata\/statdescriptions\/.+\.csd$/.test(path),
    edit:editVisualText(text => recolorModDescriptions(text, profile))})
  if (enabled.has('monsterIcons')) {
    const {edits, needs} = planIconEdits(profile)
    rules.push({name:'怪物图标', accepts:path => edits.has(path), needs, edit:editVisualText((text, path) => edits.get(path)?.(text))})
  }
  return rules
}
