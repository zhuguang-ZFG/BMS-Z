// Lossless wire format for MiniSearch 7's JSON: preserve term order and every
// posting/frequency. This decoder is also embedded in the deferred search chunk.
export function unpackSearchIndex(bytes) {
  let cursor = 0
  const readByte = () => {
    if (cursor >= bytes.length) throw new Error('Truncated search index')
    return bytes[cursor++]
  }
  const read = () => {
    let value = 0
    let factor = 1
    for (let i = 0; i < 5; i++) {
      const byte = readByte()
      value += (byte & 127) * factor
      if (byte < 128) return value
      factor *= 128
    }
    throw new Error('Invalid search index integer')
  }
  const headerLength = read()
  const end = cursor + headerLength
  if (end > bytes.length) throw new Error('Truncated search index header')
  const header = JSON.parse(new TextDecoder().decode(bytes.subarray(cursor, end)))
  cursor = end
  if (header.codec !== 1) throw new Error('Unsupported search index codec')
  const result = header.metadata
  const index = []
  let previous = ''
  for (let i = 0; i < header.terms; i++) {
    const prefix = read()
    const length = read()
    if (prefix > previous.length) throw new Error('Invalid search index prefix')
    let word = previous.slice(0, prefix)
    for (let j = 0; j < length; j++) word += String.fromCharCode(readByte() | (readByte() << 8))
    index.push([word, {}])
    previous = word
  }
  for (const [, fields] of index) {
    const mask = read()
    if (mask < 1 || mask > 7) throw new Error('Invalid search index field mask')
    for (let field = 0; field < 3; field++) {
      if (!(mask & (1 << field))) continue
      const postings = fields[field] = {}
      const count = read()
      let document = 0
      for (let i = 0; i < count; i++) {
        document += read()
        postings[document] = 0
      }
    }
  }
  for (const [, fields] of index) {
    for (const postings of Object.values(fields)) {
      for (const document of Object.keys(postings)) postings[document] = read()
    }
  }
  if (cursor !== bytes.length) throw new Error('Trailing search index bytes')
  result.index = index
  return JSON.stringify(result)
}
