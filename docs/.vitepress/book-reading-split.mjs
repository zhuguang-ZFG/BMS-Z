export const splitChapterFiles = [
  '01-电池里在发生什么.md', '02-BMS的六件事.md', '03-电芯化学家族.md',
  '04-保护板解剖.md', '05-测量链.md', '06-AFE.md', '07-保护tick48.md',
  '08-硬件失效与二次保护.md', '09-均衡.md', '10-模型OCV四项.md',
  '12-SOC三条路.md', '14-SOP与热.md', '24-BMS与AI.md', '27-EKF的六个矩阵.md',
  '11-CC-CV.md', '13-HPPC参数辨识.md', '15-SOH的两张脸.md',
  '16-老化物理.md', '17-无真值诊断.md', '18-通信帧状态机.md',
  '19-总线全景.md', '20-上位机与数据链.md', '21-数据准备.md',
  '22-开源架构.md', '23-PyBaMM.md', '25-功能安全与量产.md',
  '26-从原型到产品.md', '28-HPPC曲线解剖.md', '29-帧状态机边界.md',
  '30-热的一阶账本.md', '31-UDS诊断与刷写.md', '32-高压安全与绝缘检测.md',
]

// Chapter 12 uses “读到” rather than an explicit range in its route card.
const MAIN_OVERRIDES = { '12-SOC三条路.md': ['12.1', '12.2', '12.3', '12.4'] }

function sectionIds(line) {
  const ids = new Set()
  for (const match of line.matchAll(/§(\d+\.\d+)(?:[–-]§?(\d+\.\d+))?/g)) {
    const [chapter, start] = match[1].split('.').map(Number)
    const end = match[2] ? Number(match[2].split('.')[1]) : start
    if (match[2] && (Number(match[2].split('.')[0]) !== chapter || end < start)) {
      throw new Error(`无效阅读范围：${match[0]}`)
    }
    for (let number = start; number <= end; number += 1) ids.add(`${chapter}.${number}`)
  }
  return ids
}

export function splitBookReading(file, source) {
  if (!splitChapterFiles.includes(file)) return { main: source, deep: '' }
  const route = source.split(/\r?\n/).find((line) => line.includes('**第一次主线**'))
  const mainSections = MAIN_OVERRIDES[file]
    ? new Set(MAIN_OVERRIDES[file]) : sectionIds(route ?? '')
  if (!mainSections.size) throw new Error(`章节缺少明确的首次阅读范围：${file}`)
  const main = []
  const deep = []
  const deepParents = new Set()
  let parent = ''
  let parentDeep = false
  let destination = main
  let fence = ''

  for (const line of source.split(/\r?\n/)) {
    const delimiter = line.match(/^ {0,3}(`{3,}|~{3,})(.*)$/)
    if (delimiter) {
      if (!fence) fence = delimiter[1]
      else if (delimiter[1][0] === fence[0] && delimiter[1].length >= fence.length && !delimiter[2].trim()) fence = ''
    } else if (!fence) {
      const h2 = line.match(/^## (.+)$/)
      const h3 = line.match(/^### (.+)$/)
      if (h2) {
        parent = h2[1]
        parentDeep = !mainSections.has(parent.match(/^(\d+\.\d+)\s/)?.[1])
        destination = parentDeep ? deep : main
      } else if (h3) {
        const labelledDeep = /^第二遍[：:]/.test(h3[1])
        destination = parentDeep || labelledDeep ? deep : main
        if (labelledDeep && !parentDeep && !deepParents.has(parent)) {
          deep.push(`## ${parent}（选读）`, '')
          deepParents.add(parent)
        }
      }
    }
    destination.push(line)
  }
  if (!deep.some((line) => line.startsWith('## ')) || !main[0].startsWith('# ')) {
    throw new Error(`章节拆分缺少正文或进阶内容：${file}`)
  }
  return { main: `${main.join('\n').trim()}\n`, deep: `${deep.join('\n').trim()}\n` }
}
