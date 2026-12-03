import { gzipSync } from 'node:zlib'

// Preserve the existing mobile budget; shrinking the wire format must not hide
// omissions in the separate document-coverage and keyword-recall checks.
export const MOBILE_GZIP_BUDGET = 1200 * 1024

export function reportSearch({ failures, chunk, documentCount, rows, searchableDocCount }) {
  const kb = (bytes) => `${(bytes / 1024).toFixed(1)} KiB`
  const gzipBytes = gzipSync(chunk.src, { level: 6 }).length
  const problems = [...failures]
  if (gzipBytes > MOBILE_GZIP_BUDGET) {
    problems.push(`搜索索引 gzip ${kb(gzipBytes)} 超过移动成本预算 ${kb(MOBILE_GZIP_BUDGET)}：先审内容增量或分片，不抬线`)
  }
  // Decide the exit status only after collecting every failure, including size.
  if (problems.length) {
    console.error(`FAIL: 检索门禁 ${problems.length} 处不过：`)
    for (const line of problems) console.error('  ' + line)
    return 1
  }
  console.log(`ok: 索引 ${chunk.file}，${documentCount} 个段落，${kb(Buffer.byteLength(chunk.src, 'utf8'))}（gzip ${kb(gzipBytes)}，移动预算 ${kb(MOBILE_GZIP_BUDGET)} 内）`)
  for (const [term, truth, hits] of rows) console.log(`  「${term}」正文 ${truth} 页 → 搜索命中 ${hits} 页`)
  console.log(`ok: 分词函数已随站点数据进浏览器，且与索引端一致；${searchableDocCount} 篇全部在索引里（含书籍）`)
  return 0
}
