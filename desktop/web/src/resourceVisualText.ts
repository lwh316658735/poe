export function resourceText(bytes: Uint8Array) {
  const utf16 = bytes[0] === 0xff && bytes[1] === 0xfe
  let encoding = utf16 ? 'utf-16le' : 'utf-8'
  if (!utf16 && bytes.length > 2 && bytes[1] === 0 && bytes[0] !== 0) encoding = 'utf-16le'
  const bom = utf16 || bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf
  const text = new TextDecoder(encoding, {fatal:true}).decode(bytes)
  return {text, encode:(value: string) => encoding === 'utf-16le' ? encodeUtf16(value, bom)
    : new TextEncoder().encode(bom ? '\ufeff' + value : value)}
}

export function encodeUtf16(text: string, bom = true) {
  if (bom) text = '\ufeff' + text
  const bytes = new Uint8Array(text.length * 2)
  const view = new DataView(bytes.buffer)
  for (let index = 0; index < text.length; index++) view.setUint16(index * 2, text.charCodeAt(index), true)
  return bytes
}

type Block = {name: string; open: number; end: number}

// Strings and comments can contain brackets or braces. Ignore them while locating component blocks.
export function componentBlocks(text: string, start = 0, end = text.length) {
  const tokens = /"(?:\\[\s\S]|[^"\\])*"|'(?:\\[\s\S]|[^'\\])*'|\/\/[^\r\n]*|\/\*[\s\S]*?\*\/|\w+|[{}[\]=(),;]|\S/g
  tokens.lastIndex = start
  const result: Block[] = []
  const nesting: string[] = []
  let block: Omit<Block, 'end'> | undefined
  let name = ''
  for (let match = tokens.exec(text); match && match.index < end; match = tokens.exec(text)) {
    const [token] = match
    if (token.startsWith('//') || token.startsWith('/*')) continue
    if (token === '{' || token === '[' || token === '(') {
      if (!nesting.length && token === '{' && name) block = {name, open:match.index}
      nesting.push(token)
    } else if (token === '}' || token === ']' || token === ')') {
      const expected = token === '}' ? '{' : token === ']' ? '[' : '('
      if (nesting.pop() !== expected) return []
      if (!nesting.length && block) { result.push({...block, end:match.index}); block = undefined }
    }
    name = !nesting.length && /^\w+$/.test(token) ? token : ''
  }
  return nesting.length ? [] : result
}

export function rewriteBlocks(text: string, edits: {start: number; end: number; value: string}[]) {
  for (const {start, end, value} of edits.sort((a, b) => b.start - a.start)) text = text.slice(0, start) + value + text.slice(end)
  return text
}
