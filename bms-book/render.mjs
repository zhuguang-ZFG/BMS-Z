import { readFileSync } from 'node:fs'
import path from 'node:path'
import process from 'node:process'
import { createMarkdownRenderer } from 'vitepress'
import { bookRoot, bookChapters } from '../docs/.vitepress/book-sources.mjs'
import { splitBookReading } from '../docs/.vitepress/book-reading-split.mjs'
import { degradeCrossLinks } from '../docs/.vitepress/cross-volume.mjs'
import { BASE, SITE_ORIGIN } from '../docs/.vitepress/base.ts'

const md = await createMarkdownRenderer(bookRoot, { math: true })
const kinds = { story: '现场', principle: '原理', trap: '坑', lab: '动手' }

function renderChapterRoute(title, content) {
  const entries = content.trim().split(/\r?\n/).filter(Boolean).map((line) => {
    const match = line.match(/^- \*\*(第一次主线|第二遍深挖|动手验证)\*\*[：:]\s*(.+)$/)
    if (!match) throw new Error(`阅读路径格式错误：${line}`)
    return `<li><strong>${md.utils.escapeHtml(match[1])}</strong><span>${md.renderInline(match[2])}</span></li>`
  })
  if (entries.length !== 3) throw new Error(`阅读路径必须恰好三条：${content}`)
  return `<aside class="chapter-route" aria-label="阅读路径"><p class="chapter-route__eyebrow">${md.utils.escapeHtml(title || '阅读路径')}</p><ol>${entries.join('')}</ol></aside>`
}

const chapterPrefixes = new Map(bookChapters.map((chapter, index) => [
  chapter.slug, `ch-${String(index + 1).padStart(2, '0')}`,
]))

const chapters = bookChapters.map((chapter, index) => {
  const prefix = `ch-${String(index + 1).padStart(2, '0')}`
  const callouts = []
  const split = splitBookReading(chapter.file, chapter.source)
  const manuscript = split.deep
    ? `${split.main}\n<!--BOOK-DEEP-START-->\n\n## 进阶与复算\n\n${split.deep}\n<!--BOOK-DEEP-END-->\n`
    : chapter.source
  const routed = degradeCrossLinks(
    manuscript, path.join(bookRoot, 'book', chapter.file)).replace(
    /^::: chapter-route[ \t]*([^\n]*)\n([\s\S]*?)\n:::[ \t]*$/gm,
    (_, title, content) => {
      callouts.push(renderChapterRoute(title, content))
      return `\n\n<!--CALLOUT:${callouts.length - 1}-->\n\n`
    },
  )
  const source = routed.replace(
    /^::: (story|principle|trap|lab)[ \t]*([^\n]*)\n([\s\S]*?)\n:::[ \t]*$/gm,
    (_, kind, title, content) => {
      callouts.push(`<aside class="callout ${kind}"><div class="callout-title">${md.utils.escapeHtml(title || kinds[kind])}</div>${md.render(content)}</aside>`)
      return `\n\n<!--CALLOUT:${callouts.length - 1}-->\n\n`
    },
  )
  let body = md.render(source)
  // 书稿的回链相对 bms-book/book/；单文件下载可移动，库外文档须指向发布站点。
  body = body.replace(/(<a\b[^>]*\bhref=")(?:\.\/)?\.\.\/\.\.\/docs\//g,
    `$1${SITE_ORIGIN}${BASE}`)
  body = body.replace(/(<a\b[^>]*\bhref=")(?:\.\/)?\.\.\/\.\.\/bms-book\//g,
    '$1https://github.com/zhuguang-ZFG/BMS-Z/blob/main/bms-book/')
  // Local book chapters become anchors in the movable one-file edition.
  body = body.replace(/(<a\b[^>]*\bhref=")(?:\.\/)?([^"/#?]+)\.(?:md|html)(#[^"]*)?(")/g,
    (whole, start, name, fragment, end) => {
      const target = chapterPrefixes.get(decodeURIComponent(name))
      return target && !fragment ? `${start}#${target}${end}` : whole
    })
  // WebP 不带宽高属性可读：VP8X 的 24 位画布尺寸就在头里，VP8L/VP8 各有一套打包。
  // 读不出来就抛错，别静默嵌一张不知道多大的图。
  const webpSize = (buffer, file) => {
    if (buffer.length < 30 || buffer.toString('ascii', 0, 4) !== 'RIFF'
        || buffer.toString('ascii', 8, 12) !== 'WEBP') throw new Error(`WebP 缺 RIFF/WEBP 头：${file}`)
    const fourcc = buffer.toString('ascii', 12, 16)
    if (fourcc === 'VP8X') {
      return [buffer.readUIntLE(24, 3) + 1, buffer.readUIntLE(27, 3) + 1]
    }
    if (fourcc === 'VP8L') {
      const bits = buffer.readUInt32LE(21)
      return [(bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1]
    }
    if (fourcc === 'VP8 ') {
      if (buffer[23] !== 0x9d || buffer[24] !== 0x01 || buffer[25] !== 0x2a) {
        throw new Error(`VP8 缺起始码：${file}`)
      }
      return [buffer.readUInt16LE(26) & 0x3fff, buffer.readUInt16LE(28) & 0x3fff]
    }
    throw new Error(`未知 WebP 分块 ${fourcc}：${file}`)
  }

  callouts.forEach((block, i) => { body = body.replace(`<!--CALLOUT:${i}-->`, block) })
  let heading = 0
  const headingIds = new Map()
  body = body.replace(/<h([1-5])([^>]*)>/g, (_, level, attrs) => {
    heading += 1
    const id = heading === 1 ? prefix : `${prefix}-s${heading}`
    const oldId = attrs.match(/\bid="([^"]+)"/)?.[1]
    if (oldId) headingIds.set(oldId, id)
    return `<h${Number(level) + 1}${attrs.replace(/\s+id="[^"]*"/g, '')} id="${id}">`
  }).replace(/<\/h([1-5])>/g, (_, level) => `</h${Number(level) + 1}>`)
  body = body.replace(/((?:href|xlink:href)="#)([^"]+)/g,
    (_, start, id) => `${start}${headingIds.get(decodeURIComponent(id)) ?? id}`)

  // 包含 MathJax 内部 id：跨章避免重复，SVG 引用与 ARIA IDREF 必须同向改写。
  const ids = new Map()
  body.replace(/\bid="([^"]+)"/g, (_, id) => {
    ids.set(id, id.startsWith(prefix) ? id : `${prefix}-${id}`)
    return ''
  })
  body = body.replace(/\bid="([^"]+)"/g, (_, id) => `id="${ids.get(id)}"`)
    .replace(/\baria-labelledby="([^"]+)"/g, (_, value) =>
      `aria-labelledby="${value.split(/\s+/).map(id => ids.get(id) ?? id).join(' ')}"`)
    .replace(/((?:href|xlink:href)="#)([^"]+)/g, (_, start, id) => `${start}${ids.get(id) ?? id}`)
    .replace(/url\(#([^)]+)\)/g, (_, id) => `url(#${ids.get(id) ?? id})`)
  body = body.replace(/<img\b([^>]*?)\ssrc="\.\.\/assets\/([^"]+)"([^>]*)>/g, (_, before, file, after) => {
    let attrs = before + after
    const asset = readFileSync(path.join(bookRoot, 'assets', file))
    const extension = path.extname(file).toLowerCase()
    // stack-diagram R2 起书内插图有 raster：PNG 读 IHDR 固有尺寸（签名 8 B + IHDR 类型在 12..16，
    // 宽高在 16..24），其余 raster 先拒绝，避免静默嵌入量不出尺寸的图。
    if (extension === '.svg' || extension === '.webp') {
      // 动画源与静态帧格式无关：静态帧是首帧 WebP 时，动画仍是同名的可暂停 WebP。
      attrs = attrs.replace(/data-motion-src="\.\.\/\.\.\/docs\/circuits\/([^"]+)"/g,
        (whole, animation) => {
          const motion = readFileSync(path.join(bookRoot, '../docs/circuits', animation))
          const mime = path.extname(animation).toLowerCase() === '.webp' ? 'image/webp' : 'image/svg+xml'
          return `data-motion-src="data:${mime};base64,${motion.toString('base64')}"`
        })
      if (extension === '.svg') {
        const text = asset.toString('utf8')
        const [, width, height] = text.match(/viewBox="[-\d.]+\s+[-\d.]+\s+([\d.]+)\s+([\d.]+)"/) ?? []
        if (!width || !height) throw new Error(`缺少插图尺寸：${file}`)
        return `<img src="data:image/svg+xml;base64,${asset.toString('base64')}"${attrs} width="${width}" height="${height}" loading="lazy">`
      }
      const [width, height] = webpSize(asset, file)
      return `<img src="data:image/webp;base64,${asset.toString('base64')}"${attrs} width="${width}" height="${height}" loading="lazy">`
    }
    if (extension === '.png') {
      if (asset.length < 24 || asset.readUInt32BE(12) !== 0x49484452) throw new Error(`PNG 缺 IHDR 头：${file}`)
      const width = asset.readUInt32BE(16)
      const height = asset.readUInt32BE(20)
      return `<img src="data:image/png;base64,${asset.toString('base64')}"${attrs} width="${width}" height="${height}" loading="lazy">`
    }
    throw new Error(`不支持的书内插图格式：${file}`)
  })
  body = body.replace(/<img\b([^>]*?)\ssrc="\.\.\/\.\.\/docs\/stages\/assets\/([^"/]+\.svg)"([^>]*)>/g,
    (_, before, file, after) => {
      const asset = readFileSync(path.join(bookRoot, '../docs/stages/assets', file))
      const [, width, height] = asset.toString('utf8').match(/viewBox="[-\d.]+\s+[-\d.]+\s+([\d.]+)\s+([\d.]+)"/) ?? []
      if (!width || !height) throw new Error('阶段插图缺少尺寸：' + file)
      const attrs = (before + after).replace(/\s(?:width|height|loading)="[^"]*"/g, '')
      return '<img src="data:image/svg+xml;base64,' + asset.toString('base64') + '"' + attrs + ' width="' + width + '" height="' + height + '" loading="lazy">'
    })
  body = body.replace(/<img\b([^>]*?)\ssrc="\.\.\/\.\.\/docs\/circuits\/assets\/photos\/([^"]+)"([^>]*)>/g,
    (_, before, file, after) => {
      const attrs = before + after
      const width = attrs.match(/\swidth="(\d+)"/)?.[1]
      const height = attrs.match(/\sheight="(\d+)"/)?.[1]
      if (!width || !height) throw new Error(`书内照片缺少 width/height：${file}`)
      const extension = path.extname(file).toLowerCase()
      const mime = extension === '.png' ? 'image/png' : 'image/jpeg'
      if (!['.jpg', '.jpeg', '.png'].includes(extension)) throw new Error(`不支持的书内照片格式：${file}`)
      const asset = readFileSync(path.join(bookRoot, '../docs/circuits/assets/photos', file))
      return `<img src="data:${mime};base64,${asset.toString('base64')}"${attrs} loading="lazy">`
    })
  body = body.replace(/\s+v-book-(?:motion|lab)(?=[\s>])/g, '')
  body = body.replace('<!--BOOK-DEEP-START-->',
    '<details class="chapter-deep"><summary>展开本章进阶推导与练习</summary>')
    .replace('<!--BOOK-DEEP-END-->', '</details>')
  return { title: chapter.title, prefix, body, part: chapter.part.id }
})
process.stdout.write(JSON.stringify(chapters))
