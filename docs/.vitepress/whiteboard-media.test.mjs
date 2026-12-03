import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { prepareWhiteboardMedia, withWhiteboardVideo } from './whiteboard-media.mjs'

test('approved delivery copies match the source videos and static figures', () => {
  assert.equal(prepareWhiteboardMedia({ check: true }), 51)
})

test('second batch chapters link their own collection and keep accessible static content', () => {
  for (const name of ['scene-01-identifiability', 'scene-02-opamp-limits']) {
    const figure = `<figure data-whiteboard="${name}"><img src="still.png" alt="实验对照"><figcaption>模型边界与读图尺度</figcaption></figure>`
    const result = withWhiteboardVideo(figure)
    assert.ok(result.endsWith(figure))
    assert.match(result, /preload="none"/)
    assert.match(result, /whiteboard-media\/batch-02.html/)
    assert.ok(result.includes(`${name}-narrated-captioned.mp4`))
    assert.doesNotMatch(result, /autoplay|<script|<iframe/)
  }
})

test('second batch publication pages have complete local media and collection routes', () => {
  const merged = readFileSync(new URL('../public/whiteboard-media/batch-02.html', import.meta.url), 'utf8')
  const scenes = readFileSync(new URL('../public/whiteboard-media/batch-02-scenes.html', import.meta.url), 'utf8')
  for (const page of [merged, scenes]) assert.doesNotMatch(page, /\.\.\/|review\/|tmp\//)
  assert.match(merged, /reference-labs-02-narrated.mp4/)
  assert.match(merged, /href="batch-02-scenes.html"/)
  assert.match(scenes, /href="batch-02.html"/)
  assert.match(merged, /00:00:29.999 --&gt;|00:00:24.000 --&gt; 00:00:29.999/)
  assert.match(scenes, /幅度分别归一化/)
})

test('chapter enhancement keeps static content, native captions and user initiated playback', () => {
  const staticFigure = '<figure data-whiteboard="scene-02-sop"><img src="still.png" alt="联合约束"><figcaption>定量结果看正文。</figcaption></figure>'
  const result = withWhiteboardVideo(staticFigure)
  assert.ok(result.endsWith(staticFigure))
  assert.match(result, /<details[^>]*><summary>/)
  assert.match(result, /<video controls playsinline preload="none"/)
  assert.match(result, /<track kind="subtitles"[^>]*\.vtt"[^>]*default>/)
  assert.doesNotMatch(result, /autoplay|<script|<iframe/)
  assert.match(result, /href="\.\.\/whiteboard-media\/index.html"/)
  assert.match(result, /scene-02-sop-narrated.mp4/)
  assert.match(result, /普通话女声配音/)
  assert.throws(() => withWhiteboardVideo('<figure data-whiteboard="missing">'), /未知/)
  assert.equal(withWhiteboardVideo('<figure>ordinary</figure>'), '<figure>ordinary</figure>')
})

test('publication player references only published local assets', () => {
  const page = readFileSync(new URL('../public/whiteboard-media/index.html', import.meta.url), 'utf8')
  assert.doesNotMatch(page, /\.\.\/|review\/|tmp\//)
  assert.match(page, /src="reference-labs-narrated.mp4"/)
  assert.match(page, /reference-labs-narrated-captioned.mp4/)
  assert.match(page, /poster="scene-01-probe.png"/)
})
