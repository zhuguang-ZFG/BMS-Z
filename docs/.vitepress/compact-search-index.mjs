import { gzipSync } from 'node:zlib'
import { isDeepStrictEqual } from 'node:util'
import { unpackSearchIndex } from './search-index-codec.mjs'

export function packSearchIndex(index) {
  if (index.serializationVersion !== 2 || JSON.stringify(index.fieldIds) !== '{"title":0,"titles":1,"text":2}') {
    throw new Error('Unsupported MiniSearch serialization: review the search codec before upgrading')
  }
  const bytes = []
  const write = (value) => {
    if (!Number.isInteger(value) || value < 0 || value > 0xffffffff) throw new Error('Invalid search index integer')
    while (value >= 128) {
      bytes.push((value & 127) | 128)
      value >>>= 7
    }
    bytes.push(value)
  }
  const { index: terms, ...metadata } = index
  const header = Buffer.from(JSON.stringify({ codec: 1, terms: terms.length, metadata }))
  write(header.length)
  for (const byte of header) bytes.push(byte)
  let previous = ''
  for (const [word] of terms) {
    let prefix = 0
    while (prefix < word.length && word[prefix] === previous[prefix]) prefix++
    write(prefix)
    write(word.length - prefix)
    for (let i = prefix; i < word.length; i++) bytes.push(word.charCodeAt(i) & 255, word.charCodeAt(i) >>> 8)
    previous = word
  }
  for (const [, fields] of terms) {
    write(Object.keys(fields).reduce((mask, field) => mask | (1 << Number(field)), 0))
    for (const postings of Object.values(fields)) {
      write(Object.keys(postings).length)
      let previousDocument = 0
      for (const document of Object.keys(postings)) {
        write(Number(document) - previousDocument)
        previousDocument = Number(document)
      }
    }
  }
  // Frequencies compress better as their own stream than interleaved with IDs.
  for (const [, fields] of terms) {
    for (const postings of Object.values(fields)) {
      for (const frequency of Object.values(postings)) write(frequency)
    }
  }
  return Uint8Array.from(bytes)
}

export function compactIndexModule(index) {
  const packed = packSearchIndex(index)
  // Guard the actual build against format drift, not only the small test fixture.
  const restored = JSON.parse(unpackSearchIndex(packed))
  if (!isDeepStrictEqual(restored, index)) throw new Error('Search index roundtrip failed')
  const payload = gzipSync(packed, { level: 9 }).toString('base64')
  return `const unpack = ${unpackSearchIndex.toString()};
const bytes = Uint8Array.from(atob(${JSON.stringify(payload)}), c => c.charCodeAt(0));
const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
export default new Response(stream).arrayBuffer().then(buffer => unpack(new Uint8Array(buffer)));`
}

export function compactSearchIndexPlugin() {
  // VitePress 1.6.4's localSearchPlugin virtual modules, with MiniSearch 7.2.0.
  // Payload decode needs DecompressionStream (modern Chromium/Firefox/Safari).
  return {
    name: 'bms-compact-search-index',
    enforce: 'post',
    transform(source, id) {
      if (id === '/@localSearchIndex') {
        // VitePress expects each locale import to resolve with a JSON string.
        return source.replace(/import\(('@localSearchIndex[^']+')\)/g,
          'import($1).then(async module => ({ default: await module.default }))')
      }
      if (!id.startsWith('/@localSearchIndex')) return
      const match = source.match(/^export default ("[\s\S]*")\s*;?$/)
      if (!match) throw new Error(`Unsupported VitePress search module: ${id}`)
      return compactIndexModule(JSON.parse(JSON.parse(match[1])))
    },
  }
}
