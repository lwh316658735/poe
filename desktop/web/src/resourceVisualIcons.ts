import {iconObjects, type VisualProfile} from './resourceVisualModel'
import {componentBlocks} from './resourceVisualText'

const marker = 'Metadata/Terrain/Leagues/Heist/Objects/HeistPatrolMinimapIcon'
const character = 'metadata/characters/character.ot'
const monsters = 'metadata/monsters/monster.ot'
const wispBase = 'metadata/miscellaneousobjects/azmeri/azmeriresourcebase.ot'
const note = '// PoeDesktop minimap icons'
const clear = 'IfExists( this.poe_desktop_icon, () { this.poe_desktop_icon.HideMinimapIcon(); this.poe_desktop_icon.Delete(); this.poe_desktop_icon = null; } );'
const move = 'IfExists( this.poe_desktop_icon, () { this.poe_desktop_icon.SetLocation( this.GetLocation(), 1 ); } );'

function addClient(text: string, body: string, name: string) {
  const marker = `${note} ${name}`
  if (text.includes(marker)) return text
  const newline = text.includes('\r\n') ? '\r\n' : '\n'
  const lines = [marker, ...body.trim().split('\n')].map(line => `\t${line}`).join(newline) + newline
  const client = componentBlocks(text).find(block => block.name === 'client')
  if (client) return text.slice(0, client.end) + newline + lines + text.slice(client.end)
  return text + [newline, 'client', '{', lines.trimEnd(), '}', ''].join(newline)
}

function addBossStat(text: string, row: number) {
  const stats = componentBlocks(text).find(block => block.name === 'Stats')
  if (!stats) return text
  const newline = text.includes('\r\n') ? '\r\n' : '\n'
  const existing = text.slice(stats.open + 1, stats.end)
  const line = `set_monster_minimap_icon = ${row}`
  const content = /\bset_monster_minimap_icon\s*=\s*\d+/.test(existing)
    ? existing.replace(/\bset_monster_minimap_icon\s*=\s*\d+/, line) : existing + `\t${line}${newline}`
  return text.slice(0, stats.open + 1) + content + text.slice(stats.end)
}

function commonMonsterScript() {
  return `BaseEvents {
  on_construction_complete = {
    IfExists( this.owner, () { this.poe_desktop_skip = 1; } );
    IfTypeContains( 'Masters', () { this.poe_desktop_skip = 1; }, () {} );
    IfStat( monster_minimap_icon, 0, {}, { this.poe_desktop_skip = 1; } );
    IfExists( this.poe_desktop_skip, {}, () { this.poe_desktop_monster = 1; } );
  }
  on_delete = { ${clear} }
}
Life {
  on_death = { ${clear} }
  on_spawned_dead = { ${clear} }
}
StateMachine {
  define_state = "poe_desktop_icon_moving"
  on_timer_poe_desktop_icon_moving = {
    IfState( poe_desktop_icon_moving, 1, () {
      IfExists( this.poe_desktop_icon, () { this.poe_desktop_icon.SetLocation( this.GetLocation(), 1 ); StartStateTimer( poe_desktop_icon_moving, 0.05 ); } );
    } );
  }
}
Positioned {
  on_position_set = { ${move} }
  on_movement_started = {
    SetStateTo( poe_desktop_icon_moving, 1 );
    IfExists( this.poe_desktop_icon, () { this.poe_desktop_icon.SetLocation( this.GetLocation(), 1 ); StartStateTimer( poe_desktop_icon_moving, 0.05 ); } );
  }
  on_movement_finished = { ${move} SetStateTo( poe_desktop_icon_moving, 0 ); }
}`
}

function trackerType(mask: number) { return `Metadata/MiscellaneousObjects/TargetMarker${Math.log2(mask) + 1}` }
function otPath(type: string) { return type.toLowerCase() + '.ot' }

function characterScript(rarities: number[]) {
  const field = (mask: number) => `this.poe_desktop_tracker_${mask}`
  return `BaseEvents {
  on_construction_complete = {
    local me = this;
    Delay( 1.0, { If( IsLocalPlayer( me ), () { Call( poe_desktop_trackers_create ); } ); } );
  }
}
StateMachine {
  define_state = "poe_desktop_tracker_move"
  on_timer_poe_desktop_tracker_move = {
    ${rarities.map(mask => `IfExists( ${field(mask)}, () { ${field(mask)}.SetLocation( this.GetLocation(), 1 ); } );`).join('\n    ')}
    StartStateTimer( poe_desktop_tracker_move, 0.1 );
  }
}
Functions {
  poe_desktop_trackers_create = {
    ${rarities.map(mask => `IfExists( ${field(mask)}, {}, () { ${field(mask)} = SpawnObject( '${trackerType(mask)}' ); ${field(mask)}.SetLocation( this.GetLocation(), 1 ); } );`).join('\n    ')}
    StartStateTimer( poe_desktop_tracker_move, 0.1 );
  }
}`
}

function trackerScript(marker: string, mask: number, icon: string) {
  const enemy = 'enemy.poe_desktop_icon'
  return `BaseEvents {
  on_construction_complete = { AddNamedTask( EnemiesNearbyTracker, 250, 320, ${mask}, 1, 250 ); }
}
Functions {
  on_enemy_entered_range = {
    local enemy = target;
    IfExists( enemy.poe_desktop_special, {}, () {
      IfExists( enemy.poe_desktop_monster, () {
        IfExists( ${enemy}, {}, () { ${enemy} = SpawnObject( '${marker}' ); } );
        ${enemy}.SetLocation( enemy.GetLocation(), 1 );
        ${enemy}.SetMinimapIcon( ${icon} );
        ${enemy}.ShowMinimapIcon();
      } );
    } );
  }
  on_enemy_exited_range = {
    local enemy = target;
    IfExists( enemy.poe_desktop_special, {}, () { ${clear.replaceAll('this.', 'enemy.')} } );
  }
}`
}

function showIcon(marker: string, icon: string, field = 'this.poe_desktop_icon') {
  return `IfExists( ${field}, {}, () { ${field} = SpawnObject( '${marker}' ); } );
    ${field}.SetLocation( this.GetLocation(), 1 ); ${field}.SetMinimapIcon( ${icon} ); ${field}.ShowMinimapIcon();`
}

function staticObject(text: string, marker: string, id: string, icon: string, kind: string, activated = false) {
  const state = id === 'breach' ? 'open' : id === 'delve' ? 'delve_chest_open' : ''
  const close = clear.replaceAll('poe_desktop_icon', 'poe_desktop_object') + ' this.poe_desktop_used = 1;'
  const handlers = state ? [['StateMachine',`on_or_create_state_${state}_1`], ['Chest','on_open']] : [
    ['Transitionable','on_transition'], ['Transitionable','create_transitioned'],
    ...(activated ? [['StateMachine','on_or_create_state_activated_1']] : []),
  ]
  if (id === 'delve') handlers.push(['Transitionable','on_transition'])
  const extras = new Map<string, string[]>()
  for (const [component, handler] of handlers) {
    const match = new RegExp(`(\\b${handler}\\s*=\\s*\\{)`).exec(text)
    if (match) text = text.slice(0, match.index + match[0].length) + ' ' + close + text.slice(match.index + match[0].length)
    else extras.set(component, [...(extras.get(component) ?? []), `${handler} = { ${close} }`])
  }
  const spawn = `IfExists( this.poe_desktop_used, {}, () { ${showIcon(marker, icon, 'this.poe_desktop_object')} } );`
  const init = state ? `IfState( ${state}, 1, () {}, () { ${spawn} } );` : spawn
  const extra = [...extras].map(([component, lines]) => `${component} {\n  ${lines.join('\n  ')}\n}`).join('\n')
  return addClient(text, `BaseEvents {\n  on_construction_complete = { ${init} }\n  on_delete = { ${close} }\n}\n${extra}`, kind + '_' + id)
}

function wispParent(text: string, marker: string, looks: {look: string; icon: string}[]) {
  const models = looks.flatMap(({look, icon}) => ['', '_sml', '_med', '_big'].map(size =>
    `IfAnimatedObject( 'Metadata/Effects/Spells/monsters_effects/League_Azmeri/resources/wisp_doodads/wisp_${look}${size}.ao', { ${showIcon(marker, icon)} }, {} );`))
  return addClient(text, `BaseEvents {\n  on_construction_complete = { ${models.join('\n    ')} }\n  on_delete = { ${clear} }\n}\n` +
    `Transitionable {\n  on_transition = { ${clear} }\n}`, 'wisp_base')
}

export function planIconEdits(profile: VisualProfile) {
  const edits = new Map<string, (text: string) => string>()
  const needs = new Set<string>()
  const select = (key: string) => {
    const icon = profile.icons[key]
    return icon && /^[A-Za-z0-9_]{1,100}$/.test(icon) && Number.isInteger(profile.iconRows[icon]) ? icon : undefined
  }
  const rarity = ['normal','magic','rare','unique'].flatMap((key, index) => {
    const icon = select(key)
    return icon ? [{mask:1 << index, icon}] : []
  })
  if (rarity.length) addRarityEdits(edits, needs, marker, rarity)
  const boss = select('bosses')
  if (boss) for (const path of ['metadata/monsters/standalonemapboss.ot','metadata/monsters/bossbase.ot','metadata/monsters/bosslifebar.ot']) {
    edits.set(path, text => addBossStat(text, profile.iconRows[boss]))
  }
  const wisps: {look: string; icon: string}[] = []
  for (const [id, target] of Object.entries(iconObjects)) {
    const icon = select(id)
    if (!icon) continue
    needs.add(otPath(marker))
    if (target.kind === 'beast' && !edits.has(monsters)) edits.set(monsters, text => addClient(text, commonMonsterScript(), 'monsters'))
    if (target.look) wisps.push({look:target.look, icon})
    for (const path of target.files) edits.set(path, text => target.kind === 'beast'
      ? addClient(text, `BaseEvents {\n  on_construction_complete = { this.poe_desktop_special = 1; ${showIcon(marker, icon)} }\n  on_wake = { IfDead( {}, { ${showIcon(marker, icon)} } ); }\n}`, id)
      : staticObject(text, marker, id, icon, target.kind, target.activated))
  }
  if (wisps.length) edits.set(wispBase, text => wispParent(text, marker, wisps))
  return {edits, needs}
}

function addRarityEdits(edits: Map<string, (text: string) => string>, needs: Set<string>, marker: string,
                        rarity: {mask: number; icon: string}[]) {
  for (const path of [character, monsters, otPath(marker), ...rarity.map(({mask}) => otPath(trackerType(mask)))]) needs.add(path)
  edits.set(monsters, text => addClient(text, commonMonsterScript(), 'monsters'))
  edits.set(character, text => addClient(text, characterScript(rarity.map(({mask}) => mask)), 'trackers'))
  for (const {mask, icon} of rarity) edits.set(otPath(trackerType(mask)), text => addClient(text, trackerScript(marker, mask, icon), 'tracker'))
}
