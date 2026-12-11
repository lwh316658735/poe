import {rgb, type VisualProfile} from './resourceVisualModel'

export function recolorModDescriptions(text: string, profile: VisualProfile) {
  const newline = text.includes('\r\n') ? '\r\n' : '\n'
  const lines = text.split(newline)
  let color: string | undefined
  let nextIsKey = false
  let remaining = 0
  for (const [index, line] of lines.entries()) {
    if (/^\s*description\b/.test(line)) {
      nextIsKey = true
      color = undefined
      remaining = 0
    } else if (nextIsKey && line.trim()) {
      nextIsKey = false
      const key = line.trim().split(/\s+/)[1]
      const group = profile.mods[key]
      if (group && profile.colors[group]) color = `rgb(${rgb(profile.colors[group]).join(',')})`
    } else if (color && remaining > 0) {
      remaining--
      const markup = color
      lines[index] = line.replace(/"((?:\\.|[^"\\])*)"/, (_, body: string) => body.includes('<')
        ? `"${body.replace(/<[^>]*>/g, `<${markup}>`)}"` : `"<${markup}>{{${body}}}"`)
    } else if (color) {
      const count = /^\s*(\d+)\s*$/.exec(line)
      if (count) remaining = Number(count[1])
    }
  }
  return lines.join(newline)
}
