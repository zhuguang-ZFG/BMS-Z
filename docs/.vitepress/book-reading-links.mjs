import { splitBookReading } from './book-reading-split.mjs'

// Keep in sync with .github/scripts/check_docs.py and the site's heading anchors.
export function githubSlugify(heading) {
  return heading.normalize('NFC').trim().toLowerCase()
    .replace(/[^\p{L}\p{N}\p{M}\s_-]/gu, '').replace(/ /g, '-')
}

function headingIds(markdown, source) {
  const tokens = markdown.parse(source, {})
  const ids = new Set()
  for (let index = 0; index < tokens.length; index += 1) {
    if (tokens[index].type !== 'heading_open') continue
    const text = tokens[index + 1].children
      .filter((token) => ['text', 'code_inline'].includes(token.type))
      .map((token) => token.content).join('')
    const slug = githubSlugify(text)
    let id = slug
    for (let suffix = 1; ids.has(id); suffix += 1) id = `${slug}-${suffix}`
    ids.add(id)
  }
  return ids
}

export function createChapterReadingResolver(renderer) {
  // A plain parser avoids reentering site plugins or changing VitePress's renderer cache.
  const markdown = new renderer.constructor({ html: true })
  const targets = new WeakMap()
  return (chapter, fragment = '') => {
    if (!fragment) return chapter.slug
    if (!targets.has(chapter)) {
      const split = splitBookReading(chapter.file, chapter.source)
      targets.set(chapter, { main: headingIds(markdown, split.main), deep: headingIds(markdown, split.deep) })
    }
    const { main, deep } = targets.get(chapter)
    const id = decodeURIComponent(fragment)
    return !main.has(id) && deep.has(id) ? `${chapter.slug}-进阶` : chapter.slug
  }
}
