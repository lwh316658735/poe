import {useId} from 'react'
import {maximumCameraZoom, minimumCameraZoom, type cameraZoomDraft} from './resourceCameraModel'
import type {ProfileControls} from './resourceOptimizationSettings'
import {ColorOptions} from './resourceVisualColorOptions'
import {visualSwitches, type VisualSwitch} from './resourceVisualModel'
import {EffectsOptions, IconOptions, MinimapOptions, OptimizationGroup, OptimizationRange} from './resourceVisualOptions'

const sections = [['display','界面显示'], ['effects','环境与特效'], ['mods','地图词缀']] as const
const environment = ['fog', 'screenspace_fog', 'area', 'effect_spawner', 'post_processing', 'rain_intensity', 'clouds_intensity'] as const
const lighting = ['directional_light', 'player_light', 'environment_mapping', 'global_illumination', 'shadows'] as const
const filters = ['vignette', 'depth_of_field', 'desaturation', 'delirium'] as const

export type OptimizationPanel = typeof sections[number][0]
type CameraDraft = ReturnType<typeof cameraZoomDraft>
type PanelsProps = ProfileControls & {
  camera: CameraDraft; updateCamera: (camera: CameraDraft) => void; worker: Worker; indexId: string
  panel: OptimizationPanel; selectPanel: (panel: OptimizationPanel) => void; disabled: boolean
}

function Switches({title, keys, profile, toggle}: {title: string; keys: readonly VisualSwitch[]} & ProfileControls) {
  return <OptimizationGroup title={title}>
    <div className="resource-optimization-checks">{keys.map(key => <label key={key}>
      <input type="checkbox" checked={profile.enabled.includes(key)} onChange={() => toggle(key)}/>{visualSwitches[key]}
    </label>)}</div>
  </OptimizationGroup>
}

function CameraOptions({camera, update}: {camera: CameraDraft; update: (camera: CameraDraft) => void}) {
  return <OptimizationGroup title="镜头距离">
    <div className="resource-optimization-camera">
      <label><input type="checkbox" checked={camera.enabled}
        onChange={event => update({...camera, enabled:event.target.checked})}/>设置初始镜头距离</label>
      <OptimizationRange label="镜头倍率" text={`${(camera.tenths / 10).toFixed(1)} 倍`} disabled={!camera.enabled}
        value={camera.tenths} min={minimumCameraZoom} max={maximumCameraZoom} step={1}
        onChange={tenths => update({...camera, tenths})}/>
    </div>
  </OptimizationGroup>
}

export function OptimizationPanels({camera, updateCamera, worker, indexId, panel, selectPanel, disabled, ...controls}: PanelsProps) {
  const id = useId()
  return <div className="sheet resource-optimization-sheet">
    <div className="resource-optimization-tabs" role="group" aria-label="优化分类">
      {sections.map(([key, label]) => <button key={key} type="button" aria-pressed={key === panel}
        aria-controls={`${id}-${key}`} id={`${id}-${key}-button`} onClick={() => selectPanel(key)}>{label}</button>)}
    </div>
    <fieldset disabled={disabled} className="resource-optimization-fields" aria-label="优化项目">
      {/* Keep controls mounted while switching categories so edits and resource reads survive. */}
      <section hidden={panel !== 'display'} id={`${id}-display`} aria-labelledby={`${id}-display-button`}>
        <CameraOptions camera={camera} update={updateCamera}/>
        <MinimapOptions {...controls}/>
        <Switches title="怪物显示" keys={['lifeBars','corpses']} {...controls}/>
        <IconOptions {...controls} worker={worker} indexId={indexId}/>
      </section>
      <section hidden={panel !== 'effects'} id={`${id}-effects`} aria-labelledby={`${id}-effects-button`}>
        <Switches title="关闭天气与环境层" keys={environment} {...controls}/>
        <Switches title="关闭光照与阴影" keys={lighting} {...controls}/>
        <Switches title="关闭全屏滤镜与谵妄特效" keys={filters} {...controls}/>
        <EffectsOptions {...controls}/>
      </section>
      <section hidden={panel !== 'mods'} id={`${id}-mods`} aria-labelledby={`${id}-mods-button`}>
        <ColorOptions {...controls}/>
      </section>
    </fieldset>
  </div>
}
