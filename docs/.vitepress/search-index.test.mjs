import assert from 'node:assert/strict'
import { test } from 'node:test'
import { spawnSync } from 'node:child_process'
import MiniSearch from 'minisearch'
import { tokenizeCjk } from './cjk-search.ts'
import { packSearchIndex, compactIndexModule, compactSearchIndexPlugin } from './compact-search-index.mjs'
import { unpackSearchIndex } from './search-index-codec.mjs'

const options = { fields: ['title', 'titles', 'text'], storeFields: ['title', 'titles'], tokenize: tokenizeCjk }
const documents = [
  { id: '/book/one#test', title: '体二极管', titles: ['MOS 教程'], text: '背靠背 MOS 的体二极管还通着。油箱 油箱 油箱。' },
  { id: '/volume-1/two', title: '电流采样', titles: ['模拟电路'], text: '均衡 老化 卡尔曼 预充 采样 短路。𠀀 😀 supplementary symbols.' },
  { id: '/book/three', title: '长词', titles: [], text: `SOC ${'a'.repeat(300)} Ω 中文` },
]

function fixture() {
  const index = new MiniSearch(options)
  index.addAll(documents)
  return index
}

test('wire format preserves every field, frequency, UTF-16 term and original term order', async () => {
  const index = fixture()
  const original = index.toJSON()
  const packed = packSearchIndex(original)
  assert.deepEqual(JSON.parse(unpackSearchIndex(packed)), original)
  const source = compactIndexModule(original)
  const imported = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`)
  const restored = MiniSearch.loadJSON(await imported.default, options)
  const baseline = MiniSearch.loadJSON(JSON.stringify(original), options)
  assert.deepEqual(restored.toJSON(), baseline.toJSON())
  for (const term of ['油箱', '体二极管', '均衡', '老化', '卡尔曼', '预充', '采样', '短路', 'MOS', 'SOC', '𠀀', '😀']) {
    assert.deepEqual(restored.search(term, { fuzzy: 0.2, prefix: true }), baseline.search(term, { fuzzy: 0.2, prefix: true }))
  }
})

test('empty index roundtrips with all metadata intact', async () => {
  const original = new MiniSearch(options).toJSON()
  const source = compactIndexModule(original)
  const imported = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`)
  assert.deepEqual(JSON.parse(await imported.default), original)
})

test('broken payload and changed MiniSearch format fail explicitly', () => {
  const packed = packSearchIndex(fixture().toJSON())
  assert.throws(() => unpackSearchIndex(packed.subarray(0, packed.length - 1)), /Truncated/)
  assert.throws(() => unpackSearchIndex(Uint8Array.from([...packed, 0])), /Trailing/)
  assert.throws(() => packSearchIndex({ ...fixture().toJSON(), serializationVersion: 99 }), /Unsupported/)
})

test('Vite plugin adapts only search modules and waits for decoded locale JSON', async () => {
  const plugin = compactSearchIndexPlugin()
  assert.equal(plugin.transform('unchanged', '/page.vue'), undefined)
  assert.equal(plugin.transform("export default {root: () => import('@localSearchIndexroot')}", '/@localSearchIndex'),
    "export default {root: () => import('@localSearchIndexroot').then(async module => ({ default: await module.default }))}")
  const source = plugin.transform(`export default ${JSON.stringify(JSON.stringify(fixture()))}`, '/@localSearchIndexroot')
  const imported = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`)
  assert.deepEqual(JSON.parse(await imported.default), fixture().toJSON())
  assert.throws(() => plugin.transform('export default unknown', '/@localSearchIndexroot'), /Unsupported/)
})

function reportProcess(oversize, failures = []) {
  return spawnSync(process.execPath, ['--input-type=module', '-e', `
    import { randomBytes } from 'node:crypto';
    import { reportSearch } from ${JSON.stringify(new URL('../../.github/scripts/search-report.mjs', import.meta.url).href)};
    process.exit(reportSearch({
      failures: ${JSON.stringify(failures)},
      chunk: { file: 'fixture.js', src: ${oversize ? "randomBytes(2 * 1024 * 1024).toString('base64')" : "'small index'"} },
      documentCount: 3, rows: [['油箱', 1, 1]], searchableDocCount: 3
    }));
  `], { encoding: 'utf8' })
}

test('sole gzip-budget failure exits 1 and never prints a success claim', () => {
  const result = reportProcess(true)
  assert.equal(result.status, 1, result.stderr)
  assert.match(result.stderr, /超过移动成本预算 1200\.0 KiB/)
  assert.equal(result.stdout, '')
})

test('report combines recall and budget failures; small valid index exits 0', () => {
  const invalid = reportProcess(true, ['missing chapter'])
  assert.equal(invalid.status, 1)
  assert.match(invalid.stderr, /2 处不过/)
  assert.match(invalid.stderr, /missing chapter/)
  const valid = reportProcess(false)
  assert.equal(valid.status, 0, valid.stderr)
  assert.match(valid.stdout, /移动预算 1200\.0 KiB 内/)
  assert.equal(valid.stderr, '')
})
