/**
 * 正文插图：独占一段的 `![]()` 渲染为带图注的 `<figure class="bms-figure">`。
 *
 * 为什么不直接在源稿里写 `<figure>`：站内正文有四百多张独占一段的插图，逐处手写
 * 图框与图注会让源稿翻倍，图注还容易和 alt 漂移。这里只接管「整段只有一张图」
 * 的段落（含整段就是一张链接缩略图，如视频封面），把 alt 原样作为图注；
 * 与文字同段或多图连排的写法保持行内原样。
 *
 * 手绘动画（handraw 导出）已由 pausable-handraw 在更早的 core 规则里接管成
 * `<figure class="book-motion">`，这里看不到它，也就不会二次包装；它的图注由那条
 * 规则一并写出。
 */
import type MarkdownIt from 'markdown-it'
import type { StateCore, Token } from 'markdown-it/index.js'

export function proseFigures(): (md: MarkdownIt) => void {
  return (md: MarkdownIt) => {
    md.core.ruler.push('bms-prose-figures', (state: StateCore) => {
      const tokens = state.tokens
      const out: Token[] = []
      let figures = 0

      for (let index = 0; index < tokens.length; index += 1) {
        const open = tokens[index]
        const inline = tokens[index + 1]
        const close = tokens[index + 2]
        const isParagraph =
          open?.type === 'paragraph_open' &&
          inline?.type === 'inline' &&
          close?.type === 'paragraph_close'

        if (!isParagraph) {
          out.push(open)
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

        // 未注册的自定义 token 走 renderToken 兜底：按 tag / nesting / attrs 输出。
        const figureOpen = new state.Token('bms_figure_open', 'figure', 1)
        figureOpen.block = true
        figureOpen.map = open.map
        const classes = ['bms-figure']
        if (linked) classes.push('bms-figure--linked')
        if (!caption) classes.push('bms-figure--uncaptioned')
        figureOpen.attrSet('class', classes.join(' '))

        out.push(figureOpen, inline)
        if (caption) {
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
          out.push(captionOpen, captionInline, captionClose)
        }
        const figureClose = new state.Token('bms_figure_close', 'figure', -1)
        figureClose.block = true
        out.push(figureClose)
        figures += 1
        index += 2
      }

      if (figures > 0) state.tokens = out
      return true
    })
  }
}
