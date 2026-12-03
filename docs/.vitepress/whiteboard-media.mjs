/** Publish only approved whiteboard delivery assets; never load render skills. */
import { createHash } from 'node:crypto'
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const source = path.join(root, 'assets/whiteboard/reference-labs')
const output = path.join(root, 'docs/public/whiteboard-media')
const firstScenes = ['scene-01-probe', 'scene-02-sop', 'scene-03-precharge']
const secondScenes = ['scene-01-identifiability', 'scene-02-opamp-limits']
export const whiteboardScenes = [...firstScenes, ...secondScenes]
const titles = ['探头加载与显示', 'SOP 联合约束', '预充命令与反馈', '参数可辨识性', '运放带宽与压摆率']
const hash = (bytes) => createHash('sha256').update(bytes).digest('hex')
const read = (relative) => readFileSync(path.join(source, relative))
const json = (relative) => JSON.parse(read(relative).toString('utf8'))

export function prepareWhiteboardMedia({ check = false } = {}) {
  const merged = json('review/merged/merge-validation.json')
  const narrated = json('review/voice/render.json')
  if (hash(read('parsed-scenes.json')) !== narrated.source_cues_sha256 ||
      hash(read('reference-labs-whiteboard.srt')) !== narrated.source_srt_sha256) {
    throw new Error('配音与字幕源已变更，需要重新生成配音')
  }
  const files = new Map()
  const add = (filename, expectedHash) => {
    const bytes = read(filename)
    if (expectedHash && hash(bytes) !== expectedHash) throw new Error(`白板资产未验收或已变更：${filename}`)
    files.set(path.join(output, filename), bytes)
    return bytes
  }
  for (const [index, name] of firstScenes.entries()) {
    const record = json(`review/video/${name}-render.json`)
    const png = add(`${name}.png`, record.source_sha256)
    if (hash(read(`${name}.annotation.json`)) !== record.annotation_sha256) throw new Error(`标注已过期：${name}`)
    add(`${name}-whiteboard.mp4`, record.video_sha256)
    if (narrated.source_videos[`${name}-whiteboard.mp4`] !== record.video_sha256) {
      throw new Error(`配音与已验收画面不一致：${name}`)
    }
    if (merged.inputs[index].sha256 !== record.video_sha256) throw new Error(`合集与单幕不一致：${name}`)
    for (const ext of ['srt', 'vtt']) add(`${name}-whiteboard.${ext}`)
    const still = index === 0
      ? 'analog/assets/figures/whiteboard-probe.png'
      : `bms-book/assets/whiteboard-${index === 1 ? 'sop' : 'precharge'}.png`
    files.set(path.join(root, still), png)
  }
  add('reference-labs-whiteboard.mp4', merged.sha256)
  if (narrated.source_videos['reference-labs-whiteboard.mp4'] !== merged.sha256) {
    throw new Error('配音合集与已验收画面不一致')
  }
  const voiceFiles = [...firstScenes.map(name => `${name}-narrated.mp4`),
    'reference-labs-narrated.mp4', 'reference-labs-narrated-captioned.mp4', 'reference-labs-narration.m4a']
  for (const filename of voiceFiles) {
    const approvedHash = narrated.outputs[filename]?.sha256
    if (!approvedHash) throw new Error(`缺少配音交付记录：${filename}`)
    add(filename, approvedHash)
  }
  for (const ext of ['srt', 'vtt']) add(`reference-labs-whiteboard.${ext}`, merged.subtitles_sha256[ext])
  const page = read('review/voice/index.html').toString('utf8')
    .replaceAll('../../', '')
    .replace(/<a href="\.\.\/video\/index.html">查看单幕<\/a>/, '')
  files.set(path.join(output, 'index.html'), Buffer.from(page))
  files.set(path.join(output, 'LICENSE-upstream.txt'), read('review/upstream-LICENSE.txt'))
  prepareSecondBatch(files)
  for (const [destination, bytes] of files) {
    if (check) {
      if (!existsSync(destination) || !readFileSync(destination).equals(bytes)) {
        throw new Error(`白板出版副本过期：${path.relative(root, destination)}`)
      }
    } else if (!existsSync(destination) || !readFileSync(destination).equals(bytes)) {
      mkdirSync(path.dirname(destination), { recursive: true })
      writeFileSync(destination, bytes)
    }
  }
  return files.size
}

/** Second batch has independent narration and merge receipts. */
function prepareSecondBatch(files) {
  const folder = path.join(root, 'assets/whiteboard/reference-labs-02')
  const read = name => readFileSync(path.join(folder, name))
  const json = name => JSON.parse(read(name).toString('utf8'))
  const narrated = json('review/voice/render.json')
  const merged = json('review/merged/merge-validation.json')
  const cues = json('parsed-scenes.json').cues
  if (hash(read('parsed-scenes.json')) !== narrated.source_cues_sha256 ||
      hash(read('narration.srt')) !== narrated.source_srt_sha256 ||
      JSON.stringify(merged.scene_order) !== JSON.stringify(secondScenes)) {
    throw new Error('第二批配音、字幕源或合并顺序已变更')
  }
  const add = (name, checksum) => {
    const bytes = read(name)
    if (!checksum || hash(bytes) !== checksum) throw new Error(`第二批白板资产未验收或已变更：${name}`)
    files.set(path.join(output, name), bytes)
    return bytes
  }
  const stamp = (ms, comma = false) => new Date(ms).toISOString().slice(11, 23).replace('.', comma ? ',' : '.')
  for (const [index, name] of secondScenes.entries()) {
    const record = json(`review/video/${name}-render.json`)
    const png = add(`${name}.png`, record.source_sha256)
    if (hash(read(`${name}.annotation.json`)) !== record.annotation_sha256) throw new Error(`标注已过期：${name}`)
    if (narrated.source_videos[`${name}-whiteboard.mp4`] !== record.video_sha256 ||
        merged.input_sha256[`${name}-whiteboard.mp4`] !== record.video_sha256) {
      throw new Error(`第二批配音或合并与单幕不一致：${name}`)
    }
    add(`${name}-whiteboard.mp4`, record.video_sha256)
    for (const suffix of ['narrated.mp4', 'narrated-captioned.mp4', 'narration.m4a']) {
      const filename = `${name}-${suffix}`
      const checksum = narrated.outputs[filename]?.sha256
      if (merged.input_sha256[filename] !== checksum) throw new Error(`第二批合并输入已过期：${filename}`)
      add(filename, checksum)
    }
    // Derive subtitles from the approved cues, so unrecorded subtitle edits fail.
    const sceneCues = cues.slice(index * 5, index * 5 + 5)
    for (const ext of ['srt', 'vtt']) {
      const text = (ext === 'vtt' ? 'WEBVTT\n\n' : '') + sceneCues.map((cue, i) =>
        `${ext === 'srt' ? `${i + 1}\n` : ''}${stamp(cue.startMs - index * 30000, ext === 'srt')} --> ${stamp(cue.endMs - index * 30000, ext === 'srt')}\n${cue.text}`
      ).join('\n\n') + '\n'
      const bytes = read(`${name}-whiteboard.${ext}`)
      if (bytes.toString('utf8').replaceAll('\r\n', '\n') !== text) throw new Error(`第二批字幕已变更：${name}.${ext}`)
      files.set(path.join(output, `${name}-whiteboard.${ext}`), bytes)
    }
    files.set(path.join(root, index === 0 ? 'bms-book/assets/whiteboard-identifiability.png'
      : 'analog/assets/figures/whiteboard-opamp-limits.png'), png)
  }
  const base = 'reference-labs-02'
  for (const suffix of ['whiteboard.mp4', 'narrated.mp4', 'narrated-captioned.mp4', 'narration.m4a', 'whiteboard.srt', 'whiteboard.vtt']) {
    const name = `${base}-${suffix}`
    add(name, merged.outputs[name]?.sha256)
  }
  const page = read('review/merged/index.html')
  if (hash(page) !== merged.page_sha256) throw new Error('第二批合并审阅页已变更')
  files.set(path.join(output, 'batch-02.html'), Buffer.from(page.toString('utf8')
    .replaceAll('../../', '').replaceAll('../voice/index.html', 'batch-02-scenes.html')))
  files.set(path.join(output, 'batch-02-scenes.html'), Buffer.from(read('review/voice/index.html').toString('utf8')
    .replaceAll('../../', '').replace('请核对概念表达、绘制节奏与字幕；两幕通过后再合并。', '<a href="batch-02.html">观看 60 秒完整版</a>')))
  files.set(path.join(output, 'LICENSE-batch-02-upstream.txt'), read('review/regions/upstream-LICENSE.txt'))
}

/** Progressive enhancement at build time: static figure survives without JS. */
export function withWhiteboardVideo(markdown) {
  return markdown.replace(/<figure data-whiteboard="([^"]+)">/g, (figure, name) => {
    const index = whiteboardScenes.indexOf(name)
    if (index < 0) throw new Error(`未知白板场景：${name}`)
    const second = secondScenes.includes(name)
    return `<details class="book-whiteboard-video"><summary>播放 30 秒图解：${titles[index]}（普通话女声配音、中文字幕）</summary>
<video controls playsinline preload="none" width="1920" height="1080" style="width:100%;height:auto" poster="/whiteboard-media/${name}.png" aria-label="${titles[index]}">
<source src="/whiteboard-media/${name}-narrated.mp4" type="video/mp4">
<track kind="subtitles" src="../whiteboard-media/${name}-whiteboard.vtt" srclang="zh" label="中文字幕" default>
<a href="../whiteboard-media/${name}-narrated.mp4">下载视频</a>
</video><p><a href="../whiteboard-media/${name}-whiteboard.srt" download>下载字幕</a>${second ? ` · <a href="../whiteboard-media/${name}-narrated-captioned.mp4" download>下载固定字幕版</a>` : ''} · <a href="../whiteboard-media/${second ? 'batch-02.html' : 'index.html'}">观看${second ? '两幕 60 秒' : '三幕'}完整版</a></p></details>
${figure}`
  })
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  console.log(`Whiteboard publication assets: ${prepareWhiteboardMedia({ check: process.argv.includes('--check') })} files verified.`)
}
