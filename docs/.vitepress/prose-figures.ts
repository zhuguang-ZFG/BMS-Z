/**
 * 正文插图：独占一段的 `![]()` 与独占一段的原始 `<img>` 都渲染为带图注的
 * `<figure class="bms-figure">`。
 *
 * 为什么不直接在源稿里写 `<figure>`：站内正文有四百多张独占一段的插图，逐处手写
 * 图框与图注会让源稿翻倍，图注还容易和 alt 漂移。这里只接管「整段只有一张图」
 * 的段落（含整段就是一张链接缩略图，如视频封面）与单张 `<img>` 的 HTML 块，
 * 把 alt 原样作为图注；与文字同段、多图连排或已在图框内的写法保持原样。
 *
 * 手绘动画（handraw 导出）已由 pausable-handraw 在更早的 core 规则里接管成
 * `<figure class="book-motion">`，这里看不到它，也就不会二次包装；它的图注由那条
 * 规则一并写出。
 */
import type MarkdownIt from 'markdown-it'
import type { StateCore, Token } from 'markdown-it/index.js'

/** 独占一段的原始 `<img>`：整块只有这一个标签，前后没有别的 HTML。 */
const RAW_IMAGE_BLOCK = /^<img\b[^>]*>$/i
const ALT_ATTR = /\balt\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))/i

/** 原始 HTML 属性里的实体要还原成文字；这里只覆盖 alt 里可能出现的写法。 */
function decodeEntities(text: string): string {
  return text
    .replace(/&quot;/g, '"')
    .replace(/&#39;|&apos;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&#(\d+);/g, (_, code: string) => String.fromCodePoint(Number(code)))
    .replace(/&#x([0-9a-f]+);/gi, (_, code: string) => String.fromCodePoint(parseInt(code, 16)))
    .replace(/&amp;/g, '&')
}

function rawImageBlock(token: Token | undefined): { html: string; caption: string } | null {
  if (!token || token.type !== 'html_block') return null
  const html = token.content.trim()
  if (!RAW_IMAGE_BLOCK.test(html)) return null
  const match = ALT_ATTR.exec(html)
  const rawAlt = match ? (match[1] ?? match[2] ?? match[3] ?? '') : ''
  return {
    html,
    caption: decodeEntities(rawAlt).replace(/\s+/g, ' ').trim(),
  }
}

export function proseFigures(): (md: MarkdownIt) => void {
  return (md: MarkdownIt) => {
    md.core.ruler.push('bms-prose-figures', (state: StateCore) => {
      const tokens = state.tokens
      const out: Token[] = []
      let figures = 0
      // 伴读书（卷二 book/、卷一 volume-1/）自带阅读版式：小照片按原始 width 居中摆放，
      // 包进通用 bms-figure 后 `.book-reading figure img` 会把它拉满整栏，故只接普通页。
      const env = state.env as
        | { relativePath?: string; frontmatter?: { pageClass?: unknown } }
        | undefined
      const bookReading =
        (typeof env?.frontmatter?.pageClass === 'string' &&
          env.frontmatter.pageClass.includes('book-reading')) ||
        /^(?:book|volume-1)\//.test(env?.relativePath ?? '')

      const captionTokens = (caption: string): Token[] => {
        const captionOpen = new state.Token('bms_figcaption_open', 'figcaption', 1)
        captionOpen.block = true
        captionOpen.attrSet('class', 'bms-figure-caption')
        const captionInline = new state.Token('inline', '', 0)
        captionInline.content = caption
        const text = new state.Token('text', '', 0)
        text.content = md.utils.escapeHtml(caption)
        captionInline.children = [text]
        const captionClose = new state.Token('bms_figcaption_close', 'figcaption', -1)
        captionClose.block = true
        return [captionOpen, captionInline, captionClose]
      }

      const figureTokens = (source: Token, classes: string[], imageTokens: Token[], caption: string): Token[] => {
        // 未注册的自定义 token 走 renderToken 兜底：按 tag / nesting / attrs 输出。
        const figureOpen = new state.Token('bms_figure_open', 'figure', 1)
        figureOpen.block = true
        figureOpen.map = source.map
        figureOpen.attrSet('class', classes.join(' '))
        const figureClose = new state.Token('bms_figure_close', 'figure', -1)
        figureClose.block = true
        return [figureOpen, ...imageTokens, ...(caption ? captionTokens(caption) : []), figureClose]
      }

      for (let index = 0; index < tokens.length; index += 1) {
        const open = tokens[index]
        const inline = tokens[index + 1]
        const close = tokens[index + 2]
        const isParagraph =
          open?.type === 'paragraph_open' &&
          inline?.type === 'inline' &&
          close?.type === 'paragraph_close'

        if (!isParagraph) {
          const rawImage = bookReading ? null : rawImageBlock(open)
          if (!rawImage) {
            out.push(open)
            continue
          }
          const imageToken = new state.Token('html_block', '', 0)
          imageToken.block = true
          imageToken.content = rawImage.html
          const classes = ['bms-figure']
          if (!rawImage.caption) classes.push('bms-figure--uncaptioned')
          out.push(...figureTokens(open, classes, [imageToken], rawImage.caption))
          figures += 1
          continue
        }

        const kids = (inline.children ?? []).filter(
          (token) => !(token.type === 'text' && !token.content.trim())
        )
        const direct = kids.length === 1 && kids[0].type === 'image'
        const linked =
          kids.length === 3 &&
          kids[0].type === 'link_open' &&
          kids[1].type === 'image' &&
          kids[2].type === 'link_close'

        if (!direct && !linked) {
          out.push(open, inline, close)
          index += 2
          continue
        }

        const image = linked ? kids[1] : kids[0]
        const caption = md.renderer
          .renderInlineAsText(image.children ?? [], {}, {})
          .replace(/\s+/g, ' ')
          .trim()
        const classes = ['bms-figure']
        if (linked) classes.push('bms-figure--linked')
        if (!caption) classes.push('bms-figure--uncaptioned')
        out.push(...figureTokens(open, classes, [inline], caption))
        figures += 1
        index += 2
      }

      if (figures > 0) state.tokens = out
      return true
    })
  }
}
