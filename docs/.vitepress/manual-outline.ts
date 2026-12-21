/**
 * 旧阶段页正文里有一节手写的「## 本页目录」。VitePress 的右侧大纲会把它
 * 当成普通 h2 再列一遍，大纲第一项就成了重复的「本页目录」。
 * 这类标题加上 `.ignore-header`（VitePress resolveHeaders 认这个类），
 * 正文里的手写目录保持不动，只把它从右侧大纲里摘掉。
 */
import type MarkdownIt from 'markdown-it'

export function ignoreManualOutline(): (md: MarkdownIt) => void {
  return (md: MarkdownIt) => {
    md.core.ruler.push('bms-ignore-manual-outline', (state) => {
      const tokens = state.tokens
      for (let index = 0; index < tokens.length - 1; index += 1) {
        const heading = tokens[index]
        const inline = tokens[index + 1]
        if (
          heading.type === 'heading_open' &&
          inline?.type === 'inline' &&
          inline.content.trim() === '本页目录'
        ) {
          heading.attrJoin('class', 'ignore-header')
        }
      }
      return true
    })
  }
}
