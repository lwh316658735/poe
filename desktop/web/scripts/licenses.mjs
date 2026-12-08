import {existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync} from 'node:fs'
import {resolve, relative, sep} from 'node:path'
import {fileURLToPath} from 'node:url'

const root = fileURLToPath(new URL('../', import.meta.url))
const output = process.argv[2]
if (!output) throw new Error('缺少许可证输出路径')
const lock = JSON.parse(readFileSync(resolve(root, 'package-lock.json'), 'utf8'))
const contents = []
for (const [location, entry] of Object.entries(lock.packages)) {
  if (!location.startsWith('node_modules/') || entry.dev) continue
  const directory = resolve(root, location)
  if (relative(root, directory).startsWith('..' + sep) || !existsSync(directory)) continue
  const name = location.split('node_modules/').at(-1)
  for (const file of readdirSync(directory, {withFileTypes: true})) {
    if (file.isFile() && /^(license|notice|copying)(\.|$)/i.test(file.name)) {
      contents.push(name + ' ' + entry.version + ' · ' + file.name + '\n' + readFileSync(resolve(directory, file.name), 'utf8'))
    }
  }
}
mkdirSync(output, {recursive: true})
writeFileSync(resolve(output, 'web-dependencies.txt'), contents.join('\n\n' + '='.repeat(70) + '\n\n'), 'utf8')
