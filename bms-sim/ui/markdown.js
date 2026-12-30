(() => {
  'use strict';

  const CJK = /[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef]/;

  function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;',
    })[ch]);
  }

  function renderEmphasis(escaped) {
    return escaped
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/__(.+?)__/g, '<strong>$1</strong>')
      .replace(/~~(.+?)~~/g, '<del>$1</del>')
      .replace(/(^|[^*])\*([^*\s][^*\n]*?)\*(?!\*)/g, '$1<em>$2</em>');
  }

  function inlineMarkdown(input) {
    const tokens = [];
    const stash = (html) => {
      const id = `\u0000${tokens.length}\u0001`;
      tokens.push(html);
      return id;
    };
    let text = String(input ?? '');
    text = text.replace(/`([^`]+)`/g, (_, code) => stash(`<code>${escapeHtml(code)}</code>`));
    text = text.replace(/\\\((.+?)\\\)/g, (_, math) => stash(`<span class="math-inline">${escapeHtml(math)}</span>`));
    text = text.replace(/\$([^$\n]+)\$/g, (_, math) => stash(`<span class="math-inline">${escapeHtml(math)}</span>`));
    text = text.replace(/\[([^\]]+)\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g, (_, label, target) => {
      const labelHtml = renderEmphasis(escapeHtml(label));
      if (target.startsWith('chapter:')) {
        const id = target.slice('chapter:'.length);
        return stash(`<a href="#" class="book-link" data-chapter="${escapeHtml(id)}">${labelHtml}</a>`);
      }
      if (/^(https?:|mailto:)/i.test(target)) {
        return stash(`<a href="#" class="book-link book-ext" data-ext="${escapeHtml(target)}">${labelHtml}<span class="ext-arrow"> ↗</span></a>`);
      }
      return stash(labelHtml);
    });
    text = renderEmphasis(escapeHtml(text));
    for (let pass = 0; pass < 4 && text.includes('\u0000'); pass += 1) {
      text = text.replace(/\u0000(\d+)\u0001/g, (_, idx) => tokens[Number(idx)] ?? '');
    }
    return text;
  }

  function joinParagraphLines(lines) {
    let out = lines[0] || '';
    for (let i = 1; i < lines.length; i += 1) {
      const prevChar = out.slice(-1);
      const next = lines[i];
      const nextChar = next.charAt(0);
      out += (CJK.test(prevChar) || CJK.test(nextChar)) ? next : ` ${next}`;
    }
    return out;
  }

  function isFence(line) {
    return /^```/.test(line.trim());
  }

  function isListLine(line) {
    return /^\s*(?:[-*+]|\d+[.)])\s+/.test(line);
  }

  function isTableSeparator(line) {
    const s = line.trim();
    return s.includes('|') && s.includes('-') && /^[\s|:\-]+$/.test(s);
  }

  function splitTableRow(line) {
    let s = line.trim();
    if (s.startsWith('|')) s = s.slice(1);
    if (s.endsWith('|')) s = s.slice(0, -1);
    return s.split('|').map((cell) => cell.trim());
  }

  function isDirectiveOpen(line) {
    return /^:::\s*[A-Za-z][\w-]*(?:\s+.*)?$/.test(line.trim());
  }

  function isBlockStart(lines, index) {
    const line = lines[index];
    const trimmed = line.trim();
    if (!trimmed) return true;
    if (isFence(line)) return true;
    if (isDirectiveOpen(line) || trimmed === ':::') return true;
    if (trimmed.startsWith('[[IMG:')) return true;
    if (trimmed.startsWith('\\[') || trimmed.startsWith('$$')) return true;
    if (/^#{1,4}\s+/.test(trimmed)) return true;
    if (/^\s*>/.test(line)) return true;
    if (isListLine(line)) return true;
    if (/^(\s*[-*_]\s*){3,}$/.test(trimmed)) return true;
    if (trimmed.includes('|') && index + 1 < lines.length && isTableSeparator(lines[index + 1])) return true;
    return false;
  }

  function renderList(lines, start) {
    const items = [];
    let index = start;
    while (index < lines.length) {
      const line = lines[index];
      if (!line.trim()) {
        let probe = index + 1;
        while (probe < lines.length && !lines[probe].trim()) probe += 1;
        if (probe < lines.length && (isListLine(lines[probe]) || /^\s{2,}\S/.test(lines[probe]))) {
          index = probe;
          continue;
        }
        break;
      }
      const match = line.match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/);
      if (match) {
        items.push({
          indent: match[1].replace(/\t/g, '    ').length,
          ordered: /\d/.test(match[2]),
          text: match[3],
        });
        index += 1;
        continue;
      }
      if (/^\s{2,}\S/.test(line) && items.length) {
        items[items.length - 1].text += `\n${line.trim()}`;
        index += 1;
        continue;
      }
      break;
    }

    let html = '';
    const stack = [];
    items.forEach((item) => {
      const tag = item.ordered ? 'ol' : 'ul';
      const text = inlineMarkdown(item.text.replace(/\s*\n\s*/g, ' '));
      if (!stack.length) {
        html += `<${tag}><li>${text}`;
        stack.push({ indent: item.indent, tag });
        return;
      }
      const top = stack[stack.length - 1];
      if (item.indent > top.indent) {
        html += `<${tag}><li>${text}`;
        stack.push({ indent: item.indent, tag });
        return;
      }
      while (stack.length && item.indent < stack[stack.length - 1].indent) {
        const closed = stack.pop();
        html += `</li></${closed.tag}>`;
      }
      if (stack.length) {
        const current = stack[stack.length - 1];
        html += '</li>';
        if (current.tag !== tag) {
          html += `</${current.tag}><${tag}>`;
          current.tag = tag;
        }
        html += `<li>${text}`;
      } else {
        html += `<${tag}><li>${text}`;
        stack.push({ indent: item.indent, tag });
      }
    });
    while (stack.length) {
      const closed = stack.pop();
      html += `</li></${closed.tag}>`;
    }
    return { html, next: index };
  }

  function renderBlocks(lines) {
    const out = [];
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      const trimmed = line.trim();
      if (!trimmed) {
        i += 1;
        continue;
      }

      if (isFence(line)) {
        const fence = trimmed.slice(0, 3);
        const lang = trimmed.slice(3).trim().split(/\s+/)[0];
        i += 1;
        const code = [];
        while (i < lines.length && !lines[i].trim().startsWith(fence)) {
          code.push(lines[i]);
          i += 1;
        }
        if (i < lines.length) i += 1;
        out.push(`<pre><code${lang ? ` class="lang-${escapeHtml(lang)}"` : ''}>${escapeHtml(code.join('\n'))}</code></pre>`);
        continue;
      }

      const directive = trimmed.match(/^:::\s*([A-Za-z][\w-]*)(?:\s+(.*))?$/);
      if (directive) {
        const type = directive[1].toLowerCase();
        const title = (directive[2] || '').trim();
        i += 1;
        const inner = [];
        let depth = 1;
        while (i < lines.length) {
          const innerTrimmed = lines[i].trim();
          if (isDirectiveOpen(lines[i])) {
            depth += 1;
            inner.push(lines[i]);
            i += 1;
            continue;
          }
          if (innerTrimmed === ':::') {
            depth -= 1;
            if (depth === 0) {
              i += 1;
              break;
            }
            inner.push(lines[i]);
            i += 1;
            continue;
          }
          inner.push(lines[i]);
          i += 1;
        }
        const innerHtml = renderBlocks(inner);
        if (type === 'details') {
          out.push(`<details class="callout callout-details"><summary>${inlineMarkdown(title || '展开查看')}</summary>${innerHtml}</details>`);
        } else if (type === 'figure') {
          out.push(`<div class="callout callout-figure"><div class="callout-title">插图 · 书中图注</div><p>${inlineMarkdown(title)}</p>${innerHtml}</div>`);
        } else {
          const label = title ? `<div class="callout-title">${inlineMarkdown(title)}</div>` : '';
          out.push(`<div class="callout callout-${escapeHtml(type)}">${label}${innerHtml}</div>`);
        }
        continue;
      }
      if (trimmed === ':::') {
        i += 1;
        continue;
      }

      const imageMatch = trimmed.match(/^\[\[IMG:(.*)\]\]$/);
      if (imageMatch) {
        try {
          const info = JSON.parse(imageMatch[1]);
          out.push(`<figure class="book-figure"><img src="${escapeHtml(info.src)}" alt="${escapeHtml(info.alt || '')}" loading="lazy"><figcaption>${escapeHtml(info.alt || '')}</figcaption></figure>`);
        } catch (error) {
          // Ignore malformed generated markers rather than breaking the reader.
        }
        i += 1;
        continue;
      }

      if (trimmed.startsWith('\\[') || trimmed.startsWith('$$')) {
        const opener = trimmed.startsWith('\\[') ? '\\[' : '$$';
        const closer = opener === '\\[' ? '\\]' : '$$';
        let rest = trimmed.slice(opener.length);
        let body = [];
        const closeAt = rest.indexOf(closer);
        if (closeAt >= 0) {
          body.push(rest.slice(0, closeAt));
          i += 1;
        } else {
          body.push(rest);
          i += 1;
          while (i < lines.length) {
            const candidate = lines[i];
            const endAt = candidate.indexOf(closer);
            if (endAt >= 0) {
              body.push(candidate.slice(0, endAt));
              i += 1;
              break;
            }
            body.push(candidate);
            i += 1;
          }
        }
        out.push(`<div class="math-block">${escapeHtml(body.join('\n').trim())}</div>`);
        continue;
      }

      const heading = trimmed.match(/^(#{1,4})\s+(.*)$/);
      if (heading) {
        const level = heading[1].length;
        out.push(`<h${level}>${inlineMarkdown(heading[2].trim())}</h${level}>`);
        i += 1;
        continue;
      }

      if (/^(\s*[-*_]\s*){3,}$/.test(trimmed)) {
        out.push('<hr>');
        i += 1;
        continue;
      }

      if (trimmed.includes('|') && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
        const header = splitTableRow(trimmed);
        const aligns = splitTableRow(lines[i + 1]).map((cell) => {
          const left = cell.startsWith(':');
          const right = cell.endsWith(':');
          return left && right ? 'center' : right ? 'right' : left ? 'left' : '';
        });
        i += 2;
        const rows = [];
        while (i < lines.length && lines[i].trim() && lines[i].includes('|')) {
          rows.push(splitTableRow(lines[i]));
          i += 1;
        }
        const alignAttr = (value) => (value ? ` style="text-align:${value}"` : '');
        let table = '<div class="table-wrap"><table><thead><tr>';
        header.forEach((cell, cellIndex) => {
          table += `<th${alignAttr(aligns[cellIndex])}>${inlineMarkdown(cell)}</th>`;
        });
        table += '</tr></thead><tbody>';
        rows.forEach((row) => {
          table += '<tr>';
          header.forEach((_, cellIndex) => {
            table += `<td${alignAttr(aligns[cellIndex])}>${inlineMarkdown(row[cellIndex] || '')}</td>`;
          });
          table += '</tr>';
        });
        table += '</tbody></table></div>';
        out.push(table);
        continue;
      }

      if (/^\s*>/.test(line)) {
        const quoteLines = [];
        while (i < lines.length && /^\s*>/.test(lines[i])) {
          quoteLines.push(lines[i].replace(/^\s*>\s?/, ''));
          i += 1;
        }
        out.push(`<blockquote>${renderBlocks(quoteLines)}</blockquote>`);
        continue;
      }

      if (isListLine(line)) {
        const result = renderList(lines, i);
        out.push(result.html);
        i = result.next;
        continue;
      }

      const paragraph = [trimmed];
      i += 1;
      while (i < lines.length && lines[i].trim() && !isBlockStart(lines, i)) {
        paragraph.push(lines[i].trim());
        i += 1;
      }
      out.push(`<p>${inlineMarkdown(joinParagraphLines(paragraph))}</p>`);
    }
    return out.join('\n');
  }

  function render(markdown) {
    const lines = String(markdown ?? '').replace(/\r\n/g, '\n').replace(/\r/g, '\n').split('\n');
    return renderBlocks(lines);
  }

  const api = { render, escapeHtml, inlineMarkdown };
  if (typeof window !== 'undefined') {
    window.BMSMarkdown = api;
  }
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
})();
