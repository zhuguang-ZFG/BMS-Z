import { existsSync, readFileSync } from 'node:fs'
import path from 'node:path'

import { defineConfig } from 'vitepress'
import type { HeadConfig } from 'vitepress'

import { BASE, SITE_ORIGIN } from './base'
import { checklistTaskItems } from './checklist-render'
import { tokenizeCjk } from './cjk-search'
import { compactSearchIndexPlugin } from './compact-search-index.mjs'
import { escapingLinksToGitHub } from './escaping-links'
import { INTERNAL_DOC_GLOBS } from './internal-docs.mjs'
import { lazyImagesWithDimensions } from './lazy-images'
import { ignoreManualOutline } from './manual-outline'
import { installMathJaxPageCache, mathJaxSvgStyle } from './mathjax-page-cache.mjs'
import { reducedMotionAssetsPlugin, reducedMotionImageRenderer } from './reduced-motion-assets.mjs'
import { pausableHandrawImages } from './pausable-handraw'
import { proseFigures } from './prose-figures'
import { multiSidebar } from './sidebar'
import { bookChapters } from './book-sources.mjs'
import { githubSlugify } from './book-reading-links.mjs'
import { SITE_OUT_DIR } from './site-paths.mjs'
import { READER_BOOT_SCRIPT } from '../../bms-book/reader.js'
import { publishEngineering } from './engineering-publication.mjs'

// 卷一的 ngspice 网表是 `.cir` 下载文件，不在 VitePress 的已知静态后缀里；
// 不登记就会被当成页面并补 `.html`，链接直接死掉。
process.env.VITE_EXTRA_EXTENSIONS = [process.env.VITE_EXTRA_EXTENSIONS, 'cir']
  .filter(Boolean).join(',')

// 站点根 = 仓库的 docs/。构建命令固定为 `vitepress build docs`（本地脚本与 CI 同一条），
// 所以按 cwd 定位；一旦不在仓库根调用就当场报错，而不是静默生成一个缺页面的站点。
const DOCS_DIR = path.resolve('docs')
if (!existsSync(path.join(DOCS_DIR, 'stages'))) {
  throw new Error(`找不到站点根：${DOCS_DIR}（请在仓库根目录运行 vitepress build docs）`)
}

// 标题锚点必须和 GitHub 渲染出来的 slug 一模一样：仓库里有数百处 `xxx.md#中文锚点`
// 的内链，而 GitHub 与 VitePress 默认是两套 slug 规则（VitePress 把 `.` 换成 `-`，
// 并给数字开头的标题加 `_` 前缀），不覆盖就会全线失配。
//
// 这份实现是 .github/scripts/check_docs.py 里 slugify() 的 JS 孪生体：那里的 `\w` 认
// 中文、也认 ①⑳ 这类带圈数字，所以这里用 Unicode 属性类别而不是只认 ASCII 的 JS `\w`。
// 两边必须同步改——deploy workflow 里的 Pages 锚点对账会拦住漂移。
// 仓库根上由站点自己托管的文件：正文照旧写 `../BMS学习路径.html`（GitHub 与 Obsidian
// 都靠这个相对路径），构建后拷进 site-dist，Pages 上指向站点内的绝对 URL。
// 清单只有 site-assets.json 这一份，config 与 copy-site-assets.mjs 共用，不会各说各话。
const SITE_ASSETS: Record<string, string> = JSON.parse(
  readFileSync(path.join(DOCS_DIR, '.vitepress', 'site-assets.json'), 'utf8')
).assets

/**
 * 篇首那句「本篇你会学到」。59 篇里 27 篇有，是正文作者自己写的摘要。
 * 分享卡片没有 frontmatter description 时拿它兜底——比整站复读站点简介实在，
 * 也不新编文案：只认正文那一行，链接剥成文字，超长截断。
 */
function leadSummary(relPath: string): string | null {
  const file = path.join(DOCS_DIR, relPath)
  if (!existsSync(file)) return null
  const line = readFileSync(file, 'utf8').match(/^> \*\*本篇你会学到\*\*　?(.+)$/m)?.[1]
  if (!line) return null
  const text = line
    .replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/[*`]/g, '')
    .trim()
  if (!text) return null
  return text.length > 140 ? `${text.slice(0, 140)}…` : text
}

export default defineConfig({
  outDir: SITE_OUT_DIR,
  buildEnd: publishEngineering,
  base: BASE,
  lang: 'zh-CN',
  title: 'BMS-Z',
  description:
    '两卷中文工程书：卷一从欧姆定律讲到芯片内部结构，卷二从入门讲到产品级 BMS——配 183 张动画电路图、可调计算器与 PC 可跑的代码。',

  // 站点级 <head>，全站一份。每篇自己的 og:title / og:url / 摘要由下面的
  // transformHead 补，两边不重复推同一个键。
  head: [
    // 伴读书的静读模式与字号要在首次绘制前落到 <html> 上，和 VitePress 自己那段
    // 深色模式防闪烁脚本同一个道理：等到 hydration 之后再应用，存了偏好的读者
    // 每次冷启动都会先看到默认版式再被跳一下（实测偏好在 FCP 之后 15 ms 才生效）。
    // 脚本正文由 bms-book/reader.js 的 READER_BOOT_SCRIPT 生成——边界常量与运行时
    // 同一处来源，离线整书也内联同一段。
    ['script', {}, READER_BOOT_SCRIPT],
    // MathJax SVG 输出的样式表每页逐字节相同，全站一份即可。放进 <head> 而不是
    // 正文：Vue 客户端模板会丢弃 <style>，SSR 却会输出，两端首节点错位会让整页
    // hydration 全部对不上（实测 lab 控件被整段丢弃）。
    ['style', { id: 'MJX-SVG-styles' }, mathJaxSvgStyle()],
    // docs/public/ 下的文件由 VitePress 原样拷到 site-dist 根，favicon 走 base 前缀。
    ['link', { rel: 'icon', type: 'image/svg+xml', href: `${BASE}favicon.svg` }],
    ['meta', { property: 'og:site_name', content: 'BMS-Z 电池管理系统自学路线' }],
    // 预览图借 GitHub 仓库社交预览图：对任何公开仓库稳定出图，不需要构建产物。
    // 站点自己的 1200×630 封面还没有——有了就换这两行，别拿 AI 生成图凑数。
    [
      'meta',
      {
        property: 'og:image',
        content: 'https://opengraph.githubassets.com/1/zhuguang-ZFG/BMS-Z',
      },
    ],
    ['meta', { name: 'twitter:card', content: 'summary_large_image' }],
    [
      'meta',
      {
        name: 'twitter:image',
        content: 'https://opengraph.githubassets.com/1/zhuguang-ZFG/BMS-Z',
      },
    ],
  ],

  // site-dist/sitemap.xml。VitePress 把每条 url 用 `new URL(item, hostname)` 解析，
  // 而 hostname 少了尾斜杠就会连路径一起被丢掉（实测：hostname 写成 …/BMS-Z 时
  // 产出 https://host/AI陪练卡.html，base 整段没了）。BASE 自带尾斜杠，直接拼。
  sitemap: { hostname: `${SITE_ORIGIN}${BASE}` },

  // 每篇自己的分享卡片。VitePress 默认只发 title 和 description，没有 og:*，
  // 链接发到聊天里就是一行裸文字。站点级的 og:site_name / og:image 在上面 head 里
  // 全站一份，这里补每篇四件：标题带站点名后缀、绝对地址、摘要、类型。
  // 绝对地址自己拼：pageData.url 在这个钩子里还没填，而 page 是源文件相对路径。
  transformHead({ page, pageData, siteData, description }) {
    const rel = page === 'index.md' ? '' : page.replace(/\.md$/, '.html')
    const encoded = rel.split('/').map(encodeURIComponent).join('/')
    const title = pageData.title || siteData.title
    // 首页没有 H1，标题就是站点名本身——再拼一次「· BMS-Z」会自我重复。
    const ogTitle = title === siteData.title ? title : `${title} · BMS-Z`
    // 摘要优先级：frontmatter 写的 > 正文那句「本篇你会学到」> 站点级简介。
    // ctx.description 已经掺了站点级默认值，分不出来源，所以按同一个顺序自己走一遍。
    const explicit = !!description && description !== siteData.description
    const summary = explicit ? description : leadSummary(page) || siteData.description
    const tags: HeadConfig[] = [
      ['meta', { property: 'og:title', content: ogTitle }],
      ['meta', { property: 'og:description', content: summary }],
      ['meta', { property: 'og:url', content: `${SITE_ORIGIN}${BASE}${encoded}` }],
      ['meta', { property: 'og:type', content: 'article' }],
    ]
    return tags
  },

  transformPageData(pageData) {
    const chapter = bookChapters.find((item) => `book/${item.slug}.md` === pageData.relativePath)
    if (chapter) {
      pageData.frontmatter.editLink = {
        pattern: `https://github.com/zhuguang-ZFG/BMS-Z/edit/main/bms-book/book/${chapter.file}`,
      }
    } else if (pageData.relativePath === 'book/书籍清单.md') {
      pageData.frontmatter.editLink = {
        pattern: 'https://github.com/zhuguang-ZFG/BMS-Z/edit/main/BMS书籍清单.md',
      }
    }
  },

  // 跨出 docs/ 的相对链接（README、code/、.github 模板…）在 Pages 上没有对应页面，
  // VitePress 会判死链。源码不能改：Obsidian 和 GitHub 都依赖这些相对路径。
  // 渲染期由下面的 markdown.config 钩子改写成 GitHub blob URL，所以这里放开内置检查；
  // 链接指向的文件是否真存在，由 .github/scripts/check_docs.py 把关。
  ignoreDeadLinks: true,

  // PDF 与本地产物不进站点。
  //
  // 内部工作文档同样不进站点：`superpowers/`（计划与设计）、`circuits/handraw/`（提示词、
  // 真源树、runbook）与根上的画风包是给 agent 与维护者的，不是读者页。它们一旦成页，
  // 就是一批孤儿（没有正文档链进来，check_pages.py 判红），还会挤进根侧栏的「其他」兜底
  // 组、把「维护说明」的主题下一页顶掉。名单与侧栏共用 `internal-docs.mjs`：只改这一处
  // 会让侧栏留下指向未构建页面的 href。读者面的画风规范是 `circuits/动画画风规范.md`。
  srcExclude: ['**/*.pdf', ...INTERNAL_DOC_GLOBS],

  markdown: {
    // 这里只需要 markdown-it-mathjax3 的 $ / $$ 分词器；渲染规则在 config() 里
    // 换成每页一份 global 字形缓存。原插件每条公式都新建 MathJax 文档，local
    // cache 只能把字形压进单条公式，长公式页因此膨胀到 2 MB。
    math: { svg: { fontCache: 'local' } },
    anchor: { slugify: githubSlugify },
    toc: { slugify: githubSlugify },
    config(md) {
      installMathJaxPageCache(md)
      md.use(escapingLinksToGitHub(SITE_ASSETS))
      md.use(lazyImagesWithDimensions())
      // 手绘导出在渲染期补「播放 / 停止」控件：正文照常写 ![]()，
      // 否则每处约 390 字符的可暂停标记会顶穿阶段页的字符预算。
      md.use(pausableHandrawImages())
      md.use(proseFigures())
      md.use(ignoreManualOutline())
      reducedMotionImageRenderer(md, BASE)
      // 排最后：这条 core 规则要在 VitePress 与上面几条之后跑，那时 inline token
      // 已经切好，- [ ] 才会以「一个 text token 打头」的形状出现。
      md.use(checklistTaskItems())
    },
  },

  vite: {
    plugins: [reducedMotionAssetsPlugin(DOCS_DIR), compactSearchIndexPlugin()],
    build: {
      // 默认 4KB 以下的 SVG 会被内联成 base64 data URL。关掉内联，让 183 张动画
      // 始终以真实 .svg 文件出站点，SMIL 行为与在 GitHub 上打开时一致。
      assetsInlineLimit: 0,
      // 本站的中文本地搜索索引经无损编码后按需加载；Vite 的统一 500 kB 提示
      // 无法区分它和首屏脚本。这里关闭那条泛化提示，实际预算由
      // tools/check_site_bundle.mjs 约束原始体积，check_search.mjs 另守 1200 KiB gzip 预算。
      chunkSizeWarningLimit: 5000,
    },
  },

  lastUpdated: true,

  themeConfig: {
    siteTitle: 'BMS-Z',
    nav: [
      { text: '首页', link: '/' },
      { text: '卷一 · 模拟电路', link: '/volume-1/' },
      { text: '卷二 · BMS 实战', link: '/book/00-前言' },
      { text: '课程', link: '/course/' },
      {
        text: '资源',
        items: [
          { text: '查资料与书单', link: '/bms-resources' },
          { text: '共享术语表', link: '/glossary-merged' },
          { text: '电路详解', link: '/circuits/README' },
          { text: '工程深研', link: '/engineering/engineering-book.html', target: '_self' },
          { text: '一起学', link: '/擂台' },
        ],
      },
    ],
    sidebar: multiSidebar(DOCS_DIR),
    search: {
      provider: 'local',
      options: {
        // 渲染期从 alt 生成的插图图注（bms-figure-caption）不进检索正文：
        // 检索口径本来就不收图片替代文字，且 464 处图注全量收录会把移动端
        // 搜索索引顶过 1200 KiB 预算。书稿里手写的 figcaption 照旧收录。
        // 下划线键由 VitePress 的 serializeFunctions 跳过，只留在构建端。
        _render(src, env, md) {
          const html = md.render(src, env)
          if (env.frontmatter?.search === false) return ''
          return html.replace(/<figcaption class="bms-figure-caption">[\s\S]*?<\/figcaption>/g, '')
        },
        miniSearch: {
          // 索引端（CI 的 Node）与查询端（访客浏览器）必须用同一个分词函数，
          // 否则词条和查询词对不上，搜索会整体失灵。VitePress 会把 themeConfig
          // 里的函数序列化进站点数据带到客户端（构建产物里能看到这段函数体），
          // 两端各传一次是为了不依赖那个默认继承关系。
          options: { tokenize: tokenizeCjk },
          searchOptions: { tokenize: tokenizeCjk },
        },
        translations: {
          button: { buttonText: '搜索', buttonAriaLabel: '搜索' },
          modal: {
            noResultsText: '没有匹配的段落',
            resetButtonTitle: '清空关键词',
            displayDetails: '展开命中位置',
          },
        },
      },
    },
    outline: { level: [2, 3], label: '本页目录' },
    darkModeSwitchLabel: '外观',
    lightModeSwitchTitle: '切换到浅色模式',
    darkModeSwitchTitle: '切换到深色模式',
    sidebarMenuLabel: '目录',
    returnToTopLabel: '回到顶部',
    docFooter: { prev: '上一篇', next: '下一篇' },
    lastUpdatedText: '最后更新',
    // 404 页的文案在组件默认值里是英文，不覆盖就是整站唯一的英文页面。
    notFound: {
      title: '这一页不在站点上',
      quote: '可能文件改名了，也可能链接写错了。回首页从侧栏重新找。',
      linkText: '回首页',
      linkLabel: '回首页',
    },
    editLink: {
      pattern: 'https://github.com/zhuguang-ZFG/BMS-Z/edit/main/docs/:path',
      text: '在 GitHub 上改这一页',
    },
    footer: {
      message: '文档 CC BY-SA 4.0 · 代码 MIT',
      copyright: 'BMS-Z 中文 BMS 自学路线',
    },
  },
})
