import {validCameraZoom} from './resourceCameraModel'
import {encodeUtf16} from './resourceVisualText'

export function updateCharacter(raw: Uint8Array, tenths: number) {
  if (!validCameraZoom(tenths)) throw new Error('请输入 1.2–10.0 倍，精确到一位小数。')
  const unsupported = '当前客户端的角色资源格式不受支持，未生成镜头补丁。'
  if (raw[0] !== 0xff || raw[1] !== 0xfe || raw.length % 2) throw new Error(unsupported)
  const script = new TextDecoder('utf-16le', {fatal:true}).decode(raw)
  const sections = [...script.matchAll(/^[\t ]*Positioned[\t ]*\r?\n[\t ]*\{\r?\n([^{}]*)^[\t ]*\}/gm)]
  if (sections.length !== 1 || /\b(?:on_initial_position_set|CreateCameraZoomNode)\b/.test(script)) {
    throw new Error(unsupported)
  }
  const [section, body] = sections[0]
  const teams = [...body.matchAll(/^([\t ]*)team[\t ]*=[\t ]*1[\t ]*(\r?\n)/gm)]
  if (teams.length !== 1) throw new Error(unsupported)
  const [line, indent, newline] = teams[0]
  const insertion = sections[0].index + section.indexOf(body) + teams[0].index + line.length
  const multiplier = (tenths / 10).toFixed(1)
  const event = `${indent}on_initial_position_set = {CreateCameraZoomNode(5000.0, 5000.0, ${multiplier});}${newline}`
  return encodeUtf16(script.slice(0, insertion) + event + script.slice(insertion))
}
