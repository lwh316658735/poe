import {createHash} from 'node:crypto'
import {readFileSync, writeFileSync} from 'node:fs'

const sourceFile = process.argv[2]
if (!sourceFile) throw new Error('用法：node scripts/importDatSchema.mjs <schema.min.json>')

const input = readFileSync(sourceFile)
const source = JSON.parse(input.toString('utf8'))
if (source.version !== 7 || !Array.isArray(source.tables) || !Number.isInteger(source.createdAt)) {
  throw new Error('未知的 PoE 表结构文件格式')
}

const poe1 = 1
const arrayHeaderSize = 16
const types = {
  bool:['boolean', 1], i16:['int', 2], i32:['int', 4], u16:['uint', 2], u32:['uint', 4],
  enumrow:['uint', 4], f32:['float', 4], string:['text', 8], row:['foreign', 8], foreignrow:['foreign', 16],
}

function formatTable(table) {
  let width = 0
  const columns = []
  for (const col of table.columns) {
    if (col.until || col.interval) throw new Error('字段需要版本或区间处理：' + table.name + '.' + col.name)
    const type = Object.hasOwn(types, col.type) ? types[col.type] : undefined
    if (!type && !(col.array && col.type === 'array')) {
      throw new Error('未知字段类型：' + table.name + '.' + col.type)
    }
    if (col.name && type) columns.push([col.name, width, ...type, col.array])
    width += col.array ? arrayHeaderSize : type[1]
  }
  return columns.length ? [width, columns] : undefined
}

const tables = new Map()
for (const table of source.tables) {
  if (!(table.validFor & poe1)) continue
  const name = table.name.toLowerCase()
  const definition = formatTable(table)
  if (!definition) continue
  if (tables.has(name)) throw new Error('重复的数据表名称：' + name)
  tables.set(name, definition)
}

const provenance = {
  version:source.version,
  date:new Date(source.createdAt * 1000).toISOString(),
  sha256:createHash('sha256').update(input).digest('hex'),
}
// Keep one table per line so schema updates can be reviewed by table name.
const entries = [...tables.keys()].sort().map(name => '    ' + JSON.stringify(name) + ': ' + JSON.stringify(tables.get(name)))
const contents = '{\n  "source": ' + JSON.stringify(provenance) + ',\n  "tables": {\n' + entries.join(',\n') + '\n  }\n}\n'
writeFileSync(new URL('../src/resourceDatSchemaSnapshot.json', import.meta.url), contents, 'utf8')
console.log('已生成 ' + tables.size + ' 个 PoE 1 数据表布局')
