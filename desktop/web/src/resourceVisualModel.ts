import data from './poeReduxPatchData.json'
import targets from './poeReduxIconTargets.json'

export const visualSwitches = {
  minimap:'小地图显示未探索区域', lifeBars:'显示怪物血条',
  fog:'雾', screenspace_fog:'屏幕雾', area:'场景叠加层', effect_spawner:'环境特效', post_processing:'后处理层', rain_intensity:'雨', clouds_intensity:'云',
  directional_light:'日月光照', player_light:'角色光晕', environment_mapping:'反射', global_illumination:'间接光照', shadows:'阴影',
  vignette:'暗角', depth_of_field:'景深模糊', desaturation:'灰度滤镜', delirium:'谵妄雾与灰烬', corpses:'死亡一秒后隐藏尸体',
  particles:'粒子与拖尾', effects:'技能与增益特效', mtx:'商城外观特效', colorMods:'词缀着色', monsterIcons:'怪物与目标图标',
} as const
export type VisualSwitch = keyof typeof visualSwitches
export type Sweep = keyof typeof data.keep
export type ModGroup = keyof typeof modGroups
export const modGroups = {dangerous:'危险', annoying:'棘手', good:'有利', great:'极佳', neutral:'中性'} as const
export const visualKeep = data.keep
export const modCatalog = data.mods.poe1 as [string, string, string][]
type IconTarget = {name: string; icon: string; files: string[]; kind: string; activated?: boolean; look?: string}
export const iconObjects: Record<string, IconTarget> = {
  breach:{name:'裂隙箱', icon:'RewardChestBreach', files:['metadata/chests/breach/brequelchestbase.ot'], kind:'chest'},
  delve:{name:'矿坑箱', icon:'RewardChestFossil', files:['metadata/chests/delvechests/delvechestbase.ot'], kind:'chest'},
  ...targets,
}
export const rarityIcons = {normal:'普通怪物', magic:'魔法怪物', rare:'稀有怪物', unique:'传奇怪物', bosses:'首领'}

export type VisualProfile = {
  camera: number
  enabled: VisualSwitch[]
  minimap: {reveal: number; floor: string; floorOpacity: number; edge: string; edgeOpacity: number}
  kept: Partial<Record<Sweep, string[]>>
  colors: Record<ModGroup, string>
  mods: Record<string, ModGroup>
  icons: Record<string, string>
  iconRows: Record<string, number>
}

export function defaultVisualProfile(): VisualProfile {
  return {camera:0, enabled:[], minimap:{reveal:0.18, floor:'#000000', floorOpacity:0.3, edge:'#ffffff', edgeOpacity:0.1},
    kept:{}, colors:{dangerous:'#d12e2e', annoying:'#ead500', good:'#55d440', great:'#38a6ff', neutral:'#ff86c7'},
    mods:{}, icons:{}, iconRows:{}}
}

export function rgb(color: string) {
  if (!/^#[0-9a-f]{6}$/i.test(color)) throw new Error('颜色值无效。')
  return [1, 3, 5].map(offset => Number.parseInt(color.slice(offset, offset + 2), 16))
}
