/* BMS-Sim · Analog circuit lab (6 interactive labs, beginner -> mastery) */
(function () {
  'use strict';

  const STORAGE_KEY = 'bms-sim-analog-progress-v1';
  const $ = (id) => document.getElementById(id);
  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[ch]));
  const fmt = (value, digits = 2) => Number(value).toFixed(digits);
  const clamp = (value, lo, hi) => Math.max(lo, Math.min(hi, value));

  const wire = (d) => `<path class="ac-wire" d="${d}"/>`;
  const comp = (d) => `<path class="ac-comp" d="${d}"/>`;

  function zigV(x, y, h = 46) {
    const amp = 9;
    const step = (h - 8) / 6;
    let d = `M ${x} ${y} L ${x} ${y + 4}`;
    for (let i = 0; i < 6; i += 1) {
      d += ` L ${x + (i % 2 === 0 ? amp : -amp)} ${(y + 4 + step * (i + 0.5)).toFixed(1)}`;
    }
    d += ` L ${x} ${y + h - 4} L ${x} ${y + h}`;
    return comp(d);
  }

  function zigH(x, y, w = 50) {
    const amp = 8;
    const step = (w - 8) / 6;
    let d = `M ${x} ${y} L ${x + 4} ${y}`;
    for (let i = 0; i < 6; i += 1) {
      d += ` L ${(x + 4 + step * (i + 0.5)).toFixed(1)} ${y + (i % 2 === 0 ? -amp : amp)}`;
    }
    d += ` L ${x + w - 4} ${y} L ${x + w} ${y}`;
    return comp(d);
  }

  function capV(x, y) {
    return `${wire(`M ${x} ${y - 14} V ${y - 5} M ${x} ${y + 5} V ${y + 14}`)}${comp(`M ${x - 16} ${y - 5} H ${x + 16} M ${x - 16} ${y + 5} H ${x + 16}`)}`;
  }

  function gnd(x, y) {
    return `${wire(`M ${x} ${y} V ${y + 7}`)}${comp(`M ${x - 10} ${y + 7} H ${x + 10} M ${x - 6} ${y + 12} H ${x + 6} M ${x - 2} ${y + 17} H ${x + 2}`)}`;
  }

  function badge(x, y, text, cls = '') {
    const w = Math.max(52, String(text).length * 6.8 + 14);
    return `<g class="ac-badge ${cls}"><rect x="${(x - w / 2).toFixed(1)}" y="${y - 14}" width="${w.toFixed(1)}" height="20" rx="6"/><text x="${x}" y="${y}">${esc(text)}</text></g>`;
  }

  function txt(x, y, text, cls = 'ac-label', anchor = 'start') {
    return `<text class="${cls}" x="${x}" y="${y}" text-anchor="${anchor}">${esc(text)}</text>`;
  }

  function arrow(x1, y1, x2, y2, cls = 'ac-arrow') {
    const ang = Math.atan2(y2 - y1, x2 - x1);
    const a = 7;
    const p1 = `${(x2 - a * Math.cos(ang - 0.45)).toFixed(1)},${(y2 - a * Math.sin(ang - 0.45)).toFixed(1)}`;
    const p2 = `${(x2 - a * Math.cos(ang + 0.45)).toFixed(1)},${(y2 - a * Math.sin(ang + 0.45)).toFixed(1)}`;
    return `<path class="${cls}" d="M ${x1} ${y1} L ${x2} ${y2}"/><path class="ac-arrow-head" d="M ${x2} ${y2} L ${p1} L ${p2} Z"/>`;
  }

  let probeChart;
  const probeHint = '在曲线上移动鼠标查看读数';
  function chartSvg(opts) {
    const W = 560;
    const H = 216;
    const L = 46;
    const R = 16;
    const T = 48;
    const B = 40;
    const xMin = opts.xMin;
    const xMax = opts.xMax;
    const yMin = opts.yMin;
    const yMax = opts.yMax;
    const yTicks = opts.yTicks ?? 4;
    const xTicks = opts.xTicks ?? 4;
    const xFmt = opts.xFmt || ((v) => fmt(v, 2));
    const yFmt = opts.yFmt || ((v) => fmt(v, 2));
    const px = (x) => L + ((clamp(x, xMin, xMax) - xMin) / (xMax - xMin)) * (W - L - R);
    const py = (y) => T + (1 - (clamp(y, yMin, yMax) - yMin) / (yMax - yMin)) * (H - T - B);
    let g = '';
    if (opts.band) {
      const y1 = py(opts.band.y1);
      const y2 = py(opts.band.y0);
      const top = Math.min(y1, y2);
      const height = Math.abs(y2 - y1);
      g += `<rect class="ac-band" x="${L}" y="${top.toFixed(1)}" width="${W - L - R}" height="${height.toFixed(1)}"/>`;
      if (opts.band.label) g += txt(L + 7, top + 13, opts.band.label, 'ac-band-label');
    }
    for (let i = 0; i <= yTicks; i += 1) {
      const v = yMin + ((yMax - yMin) * i) / yTicks;
      const y = py(v);
      g += `<line class="ac-grid" x1="${L}" y1="${y.toFixed(1)}" x2="${W - R}" y2="${y.toFixed(1)}"/>`;
      g += txt(L - 6, y + 3, yFmt(v), 'ac-tick', 'end');
    }
    for (let i = 0; i <= xTicks; i += 1) {
      const v = xMin + ((xMax - xMin) * i) / xTicks;
      const x = px(v);
      g += `<line class="ac-grid" x1="${x.toFixed(1)}" y1="${T}" x2="${x.toFixed(1)}" y2="${H - B}"/>`;
      g += txt(x, H - B + 15, xFmt(v), 'ac-tick', 'middle');
    }
    g += `<line class="ac-axis" x1="${L}" y1="${H - B}" x2="${W - R}" y2="${H - B}"/>`;
    g += `<line class="ac-axis" x1="${L}" y1="${T}" x2="${L}" y2="${H - B}"/>`;
    (opts.series || []).forEach((s) => {
      const pts = s.points.map(([x, y]) => `${px(x).toFixed(1)},${py(y).toFixed(1)}`).join(' ');
      g += `<polyline class="ac-series ${s.cls || ''}" points="${pts}"/>`;
    });
    if (opts.marker) {
      const mx = px(opts.marker.x);
      const my = py(opts.marker.y);
      g += `<line class="ac-marker-line" x1="${mx.toFixed(1)}" y1="${my.toFixed(1)}" x2="${mx.toFixed(1)}" y2="${H - B}"/>`;
      g += `<circle class="ac-marker" cx="${mx.toFixed(1)}" cy="${my.toFixed(1)}" r="5"/>`;
      if (opts.marker.label) {
        g += txt(mx > W - 150 ? mx - 9 : mx + 9, Math.max(T + 12, my - 9), opts.marker.label, 'ac-marker-label', mx > W - 150 ? 'end' : 'start');
      }
    }
    g += txt(L, 15, opts.title, 'ac-chart-title');
    let lx = L;
    (opts.series || []).filter((s) => s.name).forEach((s) => {
      g += `<line class="ac-series ${s.cls || ''}" x1="${lx}" y1="30" x2="${lx + 14}" y2="30"/>`;
      g += txt(lx + 18, 33, s.name, 'ac-legend');
      lx += 34 + s.name.length * 9.2;
    });
    g += txt(L, H - 4, opts.yLabel, 'ac-axis-label');
    g += txt(W - R, H - 4, opts.xLabel, 'ac-axis-label', 'end');
    // Snap to a plotted sample so a switching edge never reports an invented midpoint.
    probeChart = (svg, event) => {
      const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
      const target = xMin + clamp((point.x-L)/(W-L-R), 0, 1)*(xMax-xMin);
      const values = opts.series.map(s => {
        if (opts.stepResponse) {
          const edge = s.points[1][0];
          const rising = s.points[0][0] < s.points[3][0];
          return [target, Number(rising ? target > edge : target >= edge)];
        }
        return s.points.reduce((best, p) => Math.abs(p[0]-target) < Math.abs(best[0]-target) ? p : best);
      });
      const x = values[0][0];
      const cursor = svg.querySelector('.ac-probe');
      cursor.setAttribute('transform', 'translate(' + px(x) + ' 0)');
      cursor.setAttribute('visibility', 'visible');
      const pretty = v => Number(v.toPrecision(5)).toString();
      $('analog-probe').textContent = opts.xLabel + ' ' + pretty(x*(opts.probeScale || 1)) + '  ·  ' +
        opts.yLabel + '  ' + values.map((p,i) => opts.series[i].name + ' ' + pretty(p[1])).join('  /  ');
    };
    g += '<line class="ac-probe" visibility="hidden" y1="' + T + '" y2="' + (H-B) + '" stroke="currentColor" stroke-dasharray="3 2"/>';
    return `<svg class="ac-chart-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(opts.title)}">${g}</svg>`;
  }

  const LEVELS = [
    { id: 'basics', label: '入门', title: '先把电压和噪声驯服' },
    { id: 'advanced', label: '进阶', title: '让信号又稳又准' },
    { id: 'mastery', label: '精通', title: '把保护与精度串成链' },
  ];

  const LABS = [
    {
      id: 'divider', level: 'basics', title: '电阻分压：把 4.2 V 降到 ADC 量程', tagline: 'R1 / R2 决定分压比',
      goal: '电芯最高 4.2 V，而 MCU 的 ADC 只能读 0–3.3 V。用 R1、R2 组成分压器，把电芯电压缩放到 1.5–2.5 V 的“甜区”，同时别让分压电阻太费电。',
      chapterId: 'analog-p1-02-ch1', circuitNote: '电芯 → R1 / R2 分压 → ADC',
      chartTitle: '分压传递特性：Vout 随 Vcell 线性变化', tip: '工程上分压电阻通常取 10 kΩ–200 kΩ：太小费电、太大又容易被 ADC 采样电容和噪声影响。',
      controls: [
        { key: 'vcell', label: '电芯电压 Vcell', min: 2.5, max: 4.5, step: 0.05, default: 4.2, digits: 2, unit: 'V' },
        { key: 'r1', label: '上臂电阻 R1', min: 10, max: 200, step: 10, default: 30, digits: 0, unit: 'kΩ' },
        { key: 'r2', label: '下臂电阻 R2', min: 10, max: 200, step: 10, default: 10, digits: 0, unit: 'kΩ' },
      ],
    },
    {
      id: 'rc', level: 'basics', title: 'RC 低通滤波：把采样噪声滤掉', tagline: 'τ = R·C 与截止频率',
      goal: '采样线上会混进高频噪声。用一阶 RC 低通把 1 kHz 噪声衰减 6 dB 以上，同时让阶跃响应在 10 ms 内稳定，理解“滤得干净”和“反应快”的取舍。',
      chapterId: 'analog-p1-02-ch1', circuitNote: '含噪声输入 → R → C 到地 → ADC',
      chartTitle: '示波器：1 kHz 噪声输入 vs 滤波后输出', tip: '一阶 RC 的截止频率 fc = 1/(2πRC)，阶跃到 99% 约需 4.6τ；噪声频率越高越容易被衰减。',
      controls: [
        { key: 'r', label: '滤波电阻 R', min: 1, max: 100, step: 1, default: 100, digits: 0, unit: 'kΩ' },
        { key: 'c', label: '滤波电容 C', min: 10, max: 1000, step: 10, default: 1000, digits: 0, unit: 'nF' },
      ],
    },
    {
      id: 'opamp', level: 'advanced', title: '运放同相放大：虚短、虚断与轨到轨', tagline: 'G = 1 + Rf / Rg',
      goal: '运放输入几乎不吃电流（虚断），负反馈让两个输入端电压相等（虚短）。用同相放大把信号放大 1.5–3 倍，同时注意输出不能撞到电源轨而饱和。',
      chapterId: 'analog-p1-07-ch6', circuitNote: 'Vin → 运放同相端，Rf / Rg 设定增益',
      chartTitle: '运放传递特性：线性放大与输出饱和', tip: '同相放大增益 G = 1 + Rf/Rg；输出只能在 0 到 Vcc 之间摆动，超过就被“削顶”饱和。',
      controls: [
        { key: 'vin', label: '输入电压 Vin', min: 0.5, max: 3.0, step: 0.05, default: 2.5, digits: 2, unit: 'V' },
        { key: 'rf', label: '反馈电阻 Rf', min: 1, max: 100, step: 1, default: 20, digits: 0, unit: 'kΩ' },
        { key: 'rg', label: '接地电阻 Rg', min: 1, max: 100, step: 1, default: 10, digits: 0, unit: 'kΩ' },
      ],
      options: [{ key: 'rail', label: '运放供电 Vcc', default: 3.3, values: [{ value: 3.3, label: '3.3 V' }, { value: 5, label: '5 V' }] }],
    },
    {
      id: 'diffamp', level: 'advanced', title: '分流电阻 + 差分放大：把电流变成电压', tagline: '毫欧采样 + 差分增益',
      goal: '大电流不能直接进 ADC：先让电流流过毫欧级分流电阻产生小电压，再用差分运放放大并抬到 1.65 V 偏置附近。在 ±10 A 满量程不饱和的前提下，让输出摆幅至少 1 V。',
      chapterId: 'analog-p2-02-ch12', circuitNote: '电流 I → 分流电阻 Rshunt → 差分运放 → ADC',
      chartTitle: '电流采样传递特性：Vout 随电流变化', tip: '分流电阻越小发热越小，但信号也更微弱、更难抗噪；差分放大还能抑制母线上的共模电压。',
      controls: [
        { key: 'current', label: '母线电流 I', min: -10, max: 10, step: 0.5, default: 5, digits: 1, unit: 'A' },
        { key: 'rshunt', label: '分流电阻 Rshunt', min: 1, max: 20, step: 1, default: 5, digits: 0, unit: 'mΩ' },
        { key: 'gain', label: '差分增益 G', min: 10, max: 100, step: 5, default: 50, digits: 0, unit: '×' },
      ],
    },
    {
      id: 'comparator', level: 'mastery', title: '比较器 + 迟滞：硬件过压/欠压保护', tagline: '阈值、迟滞与防抖',
      goal: '软件还没醒来时，硬件比较器要能在电芯低于 3.0 V 附近时立刻拉低 FAULT。给比较器加正反馈迟滞（≥50 mV），避免电压在阈值附近抖动时输出反复翻转。',
      chapterId: 'analog-p1-08-ch7', circuitNote: 'Vcell 与阈值 Vth 比较，正反馈 Rh 形成迟滞',
      chartTitle: '比较器迟滞回线：上升阈值与下降阈值', tip: '迟滞把“触发阈值”和“恢复阈值”分开：下降沿在 Vlow 触发，必须回升到 Vhigh 才恢复，噪声就不会让输出抖动。',
      controls: [
        { key: 'vth', label: '欠压阈值 Vth', min: 2.6, max: 3.4, step: 0.01, default: 3.0, digits: 2, unit: 'V' },
        { key: 'vhys', label: '迟滞宽度 Vhys', min: 0, max: 200, step: 10, default: 0, digits: 0, unit: 'mV' },
        { key: 'vcell', label: '当前电芯电压 Vcell', min: 2.5, max: 3.5, step: 0.01, default: 3.0, digits: 2, unit: 'V' },
      ],
    },
    {
      id: 'chain', level: 'mastery', title: '完整采样链：分压 → RC → 运放 → ADC', tagline: '把误差和噪声串起来',
      goal: '把前面几关串成一条 BMS 电压采样链：分压把 4.2 V 映射到 ADC 量程内，RC 滤掉高频噪声，运放缓冲后送进 ADC。调整分压比和 ADC 位数，让电芯端等效分辨率 ≤ 2 mV，且 4.2 V 时输出在 1.5–3.0 V。',
      chapterId: 'analog-p2-02-ch12', circuitNote: '电芯 → 分压 → RC 滤波 → 运放缓冲 → ADC',
      chartTitle: 'ADC 量化误差：ADC 反算 − 真实 (mV)', tip: '12-bit ADC 在 3.3 V 参考下 LSB = 0.806 mV；再除以分压比才是电芯端分辨率。分压比太小会浪费 ADC 量程，太大又容易饱和。',
      controls: [
        { key: 'vcell', label: '电芯电压 Vcell', min: 2.5, max: 4.5, step: 0.05, default: 4.2, digits: 2, unit: 'V' },
        { key: 'r1', label: '上臂电阻 R1', min: 10, max: 100, step: 1, default: 30, digits: 0, unit: 'kΩ' },
        { key: 'r2', label: '下臂电阻 R2', min: 10, max: 100, step: 1, default: 20, digits: 0, unit: 'kΩ' },
      ],
      options: [{ key: 'bits', label: 'ADC 分辨率', default: 10, values: [{ value: 10, label: '10 bit' }, { value: 12, label: '12 bit' }, { value: 16, label: '16 bit' }] }],
    },
  ];

  const CALC = {
    divider(c) {
      const r1 = c.r1 * 1000;
      const r2 = c.r2 * 1000;
      const ratio = r2 / (r1 + r2);
      const vout = c.vcell * ratio;
      const iUa = (c.vcell / (r1 + r2)) * 1e6;
      const pUw = (c.vcell * c.vcell / (r1 + r2)) * 1e6;
      return {
        ratio, vout, r1, r2,
        metrics: [
          { label: '分压比 R2/(R1+R2)', value: fmt(ratio, 3) },
          { label: '分压输出 Vout', value: `${fmt(vout, 3)} V`, cls: vout > 3.3 ? 'bad' : '' },
          { label: '电芯漏电流', value: `${fmt(iUa, 1)} µA` },
          { label: '分压电阻功耗', value: `${fmt(pUw, 1)} µW` },
        ],
        formula: [`Vout = Vcell × R2 / (R1 + R2) = ${fmt(c.vcell, 2)} × ${fmt(c.r2, 0)} / (${fmt(c.r1, 0)} + ${fmt(c.r2, 0)}) = ${fmt(vout, 3)} V`],
        tasks: [
          { ok: vout >= 1.5 && vout <= 2.5, label: `Vout 落在 1.5–2.5 V（当前 ${fmt(vout, 3)} V）` },
          { ok: r1 + r2 >= 40000, label: `分压总电阻 ≥ 40 kΩ（当前 ${fmt((r1 + r2) / 1000, 0)} kΩ，漏电流 ${fmt(iUa, 1)} µA）` },
        ],
      };
    },
    rc(c) {
      const R = c.r * 1000;
      const C = c.c * 1e-9;
      const tau = R * C;
      const fc = 1 / (2 * Math.PI * tau);
      const gain1k = 1 / Math.sqrt(1 + Math.pow(1000 / fc, 2));
      const attDb = 20 * Math.log10(gain1k);
      const settle = 4.6 * tau;
      return {
        tau, fc, gain1k, attDb,
        metrics: [
          { label: '时间常数 τ = R·C', value: `${fmt(tau * 1000, 2)} ms` },
          { label: '截止频率 fc', value: `${fmt(fc, 1)} Hz` },
          { label: '1 kHz 处衰减', value: `${fmt(attDb, 1)} dB` },
          { label: '阶跃 99% 稳定时间', value: `${fmt(settle * 1000, 1)} ms`, cls: settle > 0.01 ? 'bad' : '' },
        ],
        formula: [`τ = R·C = ${fmt(c.r, 0)} kΩ × ${fmt(c.c, 0)} nF = ${fmt(tau * 1000, 2)} ms`, `fc = 1 / (2πτ) = ${fmt(fc, 1)} Hz；1 kHz 衰减 = 20·log10(${fmt(gain1k, 3)}) = ${fmt(attDb, 1)} dB`],
        tasks: [
          { ok: fc >= 100 && fc <= 2000, label: `截止频率 fc 在 100 Hz–2 kHz（当前 ${fmt(fc, 1)} Hz）` },
          { ok: attDb <= -6, label: `1 kHz 噪声衰减 ≥ 6 dB（当前 ${fmt(attDb, 1)} dB）` },
          { ok: settle <= 0.01, label: `阶跃 99% 稳定时间 ≤ 10 ms（当前 ${fmt(settle * 1000, 1)} ms）` },
        ],
      };
    },
    opamp(c) {
      const rail = Number(c.rail) || 3.3;
      const gain = 1 + c.rf / c.rg;
      const ideal = c.vin * gain;
      const sat = ideal > rail - 0.05;
      const vout = Math.min(ideal, rail - 0.05);
      return {
        gain, ideal, vout, rail, sat,
        metrics: [
          { label: '同相增益 G', value: `${fmt(gain, 2)} ×` },
          { label: '理想输出 Vin×G', value: `${fmt(ideal, 2)} V` },
          { label: '实际输出（受 Vcc 限制）', value: `${fmt(vout, 2)} V`, cls: sat ? 'bad' : '' },
          { label: '工作状态', value: sat ? '饱和（削顶）' : '线性放大', cls: sat ? 'bad' : 'ok' },
        ],
        formula: [`G = 1 + Rf/Rg = 1 + ${fmt(c.rf, 0)}/${fmt(c.rg, 0)} = ${fmt(gain, 2)}`, `Vout_ideal = Vin × G = ${fmt(c.vin, 2)} × ${fmt(gain, 2)} = ${fmt(ideal, 2)} V；输出上限 ≈ Vcc − 0.05 = ${fmt(rail - 0.05, 2)} V`],
        tasks: [
          { ok: gain >= 1.5 && gain <= 3, label: `增益 G 在 1.5–3 倍之间（当前 ${fmt(gain, 2)}）` },
          { ok: !sat && vout >= 1.5, label: `输出不饱和且 ≥ 1.5 V（当前 ${fmt(vout, 2)} V）` },
        ],
      };
    },
    diffamp(c) {
      const swing10 = 10 * c.rshunt * 1e-3 * c.gain;
      const vshuntMv = c.current * c.rshunt;
      const ideal = 1.65 + c.current * c.rshunt * 1e-3 * c.gain;
      const sat = ideal > 3.25 || ideal < 0.05;
      const vout = clamp(ideal, 0, 3.3);
      return {
        swing10, vshuntMv, ideal, vout, sat,
        metrics: [
          { label: '分流电压 Vshunt', value: `${fmt(vshuntMv, 2)} mV` },
          { label: '理想输出（1.65 V 偏置）', value: `${fmt(ideal, 3)} V` },
          { label: '实际输出', value: `${fmt(vout, 3)} V`, cls: sat ? 'bad' : '' },
          { label: '±10 A 满量程摆幅', value: `${fmt(swing10, 2)} V` },
        ],
        formula: [`Vshunt = I × Rshunt = ${fmt(c.current, 1)} A × ${fmt(c.rshunt, 0)} mΩ = ${fmt(vshuntMv, 2)} mV`, `Vout = 1.65 V + Vshunt × G = ${fmt(ideal, 3)} V；±10 A 时摆幅 = 10 × Rshunt × G = ${fmt(swing10, 2)} V`],
        tasks: [
          { ok: swing10 <= 1.6, label: `±10 A 满量程不饱和（摆幅 ≤ 1.6 V，当前 ${fmt(swing10, 2)} V）` },
          { ok: swing10 >= 1.0, label: `±10 A 满量程输出摆幅 ≥ 1.0 V（当前 ${fmt(swing10, 2)} V）` },
        ],
      };
    },
    comparator(c, state) {
      const vlow = c.vth - c.vhys / 2000;
      const vhigh = c.vth + c.vhys / 2000;
      const below = c.vcell < vlow;
      const above = c.vcell > vhigh;
      if (below) state.hyst = true;
      else if (above) state.hyst = false;
      const fault = !!state.hyst;
      const inBand = c.vhys > 0 && !below && !above;
      return {
        vlow, vhigh, fault, inBand,
        metrics: [
          { label: '欠压触发阈值 Vlow', value: `${fmt(vlow, 3)} V` },
          { label: '恢复阈值 Vhigh', value: `${fmt(vhigh, 3)} V` },
          { label: '比较器输出', value: fault ? '低电平 · 触发 FAULT' : '高电平 · 正常', cls: fault ? 'bad' : 'ok' },
          { label: '当前状态', value: inBand ? '迟滞保持区（保持上一状态）' : below ? '欠压触发区' : above ? '正常区' : '阈值边界（输出保持）' },
        ],
        formula: [`Vlow = Vth − Vhys/2 = ${fmt(vlow, 3)} V；Vhigh = Vth + Vhys/2 = ${fmt(vhigh, 3)} V`, `当前 Vcell = ${fmt(c.vcell, 2)} V → ${inBand ? '处于迟滞带内，输出保持上一状态' : below ? '低于触发线，FAULT 拉低' : above ? '高于恢复线，FAULT 释放' : '刚好位于阈值边界，输出保持上一状态'}`],
        tasks: [
          { ok: c.vth >= 2.9 && c.vth <= 3.1, label: `欠压阈值 Vth 对准 3.00 V 附近（2.90–3.10 V，当前 ${fmt(c.vth, 2)} V）` },
          { ok: c.vhys >= 50, label: `迟滞宽度 ≥ 50 mV，抑制阈值抖动（当前 ${fmt(c.vhys, 0)} mV）` },
        ],
      };
    },
    chain(c) {
      const ratio = c.r2 / (c.r1 + c.r2);
      const vdiv = c.vcell * ratio;
      const maxMap = 4.2 * ratio;
      const bits = Number(c.bits) || 10;
      const levels = Math.pow(2, bits) - 1;
      const lsbAdc = 3.3 / levels;
      const lsbCell = lsbAdc / ratio;
      const code = Math.round(clamp(vdiv / 3.3, 0, 1) * levels);
      const vquant = (code / levels) * 3.3;
      const est = vquant / ratio;
      const errMv = (est - c.vcell) * 1000;
      const sat = vdiv > 3.3;
      return {
        ratio, vdiv, maxMap, bits, levels, lsbAdc, lsbCell, code, vquant, est, errMv, sat,
        metrics: [
          { label: '分压比 R2/(R1+R2)', value: fmt(ratio, 4) },
          { label: '分压输出 Vdiv', value: `${fmt(vdiv, 3)} V`, cls: sat ? 'bad' : '' },
          { label: 'ADC 码值 / 满码', value: `${code} / ${levels}` },
          { label: '电芯端等效 LSB', value: `${fmt(lsbCell * 1000, 2)} mV`, cls: lsbCell > 0.002 ? 'bad' : 'ok' },
          { label: '当前量化误差', value: `${errMv >= 0 ? '+' : ''}${fmt(errMv, 2)} mV` },
        ],
        formula: [`Vdiv = Vcell × R2/(R1+R2) = ${fmt(c.vcell, 2)} × ${fmt(ratio, 4)} = ${fmt(vdiv, 3)} V`, `LSB_电芯 = (Vref / (2^${bits} − 1)) / 分压比 = ${fmt(lsbAdc * 1000, 3)} mV / ${fmt(ratio, 4)} = ${fmt(lsbCell * 1000, 2)} mV`],
        tasks: [
          { ok: vdiv <= 3.2, label: `分压输出不超过 ADC 量程（Vdiv ≤ 3.20 V，当前 ${fmt(vdiv, 3)} V）` },
          { ok: maxMap >= 1.5 && maxMap <= 3.0, label: `4.2 V 映射到 1.5–3.0 V（当前 ${fmt(maxMap, 3)} V）` },
          { ok: lsbCell <= 0.002, label: `电芯端等效分辨率 ≤ 2 mV（当前 ${fmt(lsbCell * 1000, 2)} mV）` },
        ],
      };
    },
  };

  let state = { activeId: LABS[0].id, progress: {}, ctrl: {}, hyst: false };
  let openBook = null;
  let applyAfe = null;

  function loadProgress() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const data = JSON.parse(raw);
        if (data && typeof data === 'object') state.progress = data;
      }
    } catch (err) {
      state.progress = {};
    }
  }

  function saveProgress() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state.progress));
    } catch (err) {
      /* localStorage may be unavailable; progress remains in memory */
    }
  }

  function isDone(id) {
    return !!state.progress[id];
  }

  function getCtrl(lab) {
    if (!state.ctrl[lab.id]) {
      const c = {};
      (lab.controls || []).forEach((item) => { c[item.key] = item.default; });
      (lab.options || []).forEach((item) => { c[item.key] = item.default; });
      state.ctrl[lab.id] = c;
    }
    return state.ctrl[lab.id];
  }

  function calcLab(lab, c) {
    return CALC[lab.id](c, state);
  }

  function labAfeConfig(lab, c) {
    if (lab.id === 'divider') {
      return { r1Kohm: c.r1, r2Kohm: c.r2, rcRKohm: 10, rcCNf: 100, adcBits: 16 };
    }
    if (lab.id === 'rc') {
      return { r1Kohm: 30, r2Kohm: 20, rcRKohm: c.r, rcCNf: c.c, adcBits: 16 };
    }
    if (lab.id === 'chain') {
      return { r1Kohm: c.r1, r2Kohm: c.r2, rcRKohm: 10, rcCNf: 100, adcBits: Number(c.bits) || 16 };
    }
    return null;
  }

  const SCHEM = {
    divider(c, m) {
      let g = '';
      g += wire('M 80 50 H 300 M 80 210 H 300 M 300 50 V 68 M 300 124 V 136 M 300 194 V 210 M 300 130 H 430 M 80 50 V 106 M 80 154 V 210');
      g += `<circle class="ac-src" cx="80" cy="130" r="24"/>` + txt(80, 135, 'Vcell', 'ac-src-label', 'middle');
      g += zigV(300, 68, 56);
      g += zigV(300, 136, 58);
      g += `<circle class="ac-node" cx="300" cy="130" r="3.5"/>`;
      g += arrow(210, 50, 240, 50);
      g += gnd(190, 210);
      g += `<rect class="ac-block" x="430" y="100" width="140" height="62" rx="8"/>`;
      g += txt(500, 124, 'ADC', 'ac-block-title', 'middle');
      g += txt(500, 144, '0–3.3 V', 'ac-block-sub', 'middle');
      g += badge(170, 34, `Vcell ${fmt(c.vcell, 2)} V`);
      g += badge(368, 110, `Vout ${fmt(m.vout, 3)} V`, m.vout > 3.3 ? 'bad' : '');
      g += txt(318, 86, `R1 ${fmt(c.r1, 0)} kΩ`);
      g += txt(318, 172, `R2 ${fmt(c.r2, 0)} kΩ`);
      g += txt(230, 68, `I ${fmt((c.vcell / ((c.r1 + c.r2) * 1000)) * 1e6, 1)} µA`, 'ac-label', 'middle');
      return `<svg class="ac-schematic-svg" viewBox="0 0 600 250" role="img" aria-label="电阻分压电路">${g}</svg>`;
    },
    rc(c, m) {
      let g = '';
      g += wire('M 70 70 H 190 M 250 70 H 340 M 70 210 H 340 M 70 70 V 116 M 70 164 V 210 M 340 70 V 124 M 340 152 V 210 M 340 70 H 430');
      g += `<circle class="ac-src" cx="70" cy="140" r="24"/>` + txt(70, 145, 'Vin', 'ac-src-label', 'middle');
      g += zigH(190, 70, 60);
      g += capV(340, 138);
      g += gnd(220, 210);
      g += `<circle class="ac-node" cx="340" cy="70" r="3.5"/>`;
      g += `<rect class="ac-block" x="430" y="42" width="140" height="56" rx="8"/>`;
      g += txt(500, 66, 'ADC', 'ac-block-title', 'middle');
      g += txt(500, 86, '采样输入', 'ac-block-sub', 'middle');
      g += badge(150, 46, 'Vin 2.00 V + 1 kHz 噪声');
      const phase = Math.atan(1000 / m.fc);
      const outNow = 2.0 + 0.4 * m.gain1k * Math.sin(2 * Math.PI * 1000 * 0.0015 - phase);
      g += badge(382, 100, `Vout ${fmt(outNow, 3)} V`);
      g += txt(220, 94, `R ${fmt(c.r, 0)} kΩ`, 'ac-label', 'middle');
      g += txt(365, 178, `C ${fmt(c.c, 0)} nF`);
      g += badge(185, 150, `τ ${fmt(m.tau * 1000, 2)} ms`);
      g += badge(185, 180, `fc ${fmt(m.fc, 1)} Hz`);
      return `<svg class="ac-schematic-svg" viewBox="0 0 600 250" role="img" aria-label="RC 低通滤波电路">${g}</svg>`;
    },
    opamp(c, m) {
      const rail = Number(c.rail) || 3.3;
      let g = '';
      g += wire('M 92 160 H 200 M 292 145 H 440 M 325 145 V 78 H 250 M 190 78 H 160 V 125 H 200 M 160 125 V 140 M 160 190 V 205 M 70 182 V 205');
      g += `<circle class="ac-src" cx="70" cy="160" r="22"/>` + txt(70, 165, 'Vin', 'ac-src-label', 'middle');
      g += `<path class="ac-comp ac-tri" d="M 200 92 L 200 198 L 292 145 Z"/>`;
      g += txt(214, 166, '+', 'ac-pin');
      g += txt(214, 126, '−', 'ac-pin');
      g += zigH(190, 78, 60);
      g += zigV(160, 140, 50);
      g += gnd(160, 205);
      g += gnd(70, 205);
      g += `<circle class="ac-node" cx="325" cy="145" r="3.5"/><circle class="ac-node" cx="160" cy="125" r="3.5"/>`;
      g += `<rect class="ac-block" x="440" y="115" width="130" height="60" rx="8"/>`;
      g += txt(505, 139, 'ADC', 'ac-block-title', 'middle');
      g += txt(505, 157, '0–Vref', 'ac-block-sub', 'middle');
      g += badge(120, 128, `Vin ${fmt(c.vin, 2)} V`);
      g += badge(386, 125, `Vout ${fmt(m.vout, 2)} V`, m.sat ? 'bad' : '');
      g += txt(220, 58, `Rf ${fmt(c.rf, 0)} kΩ`, 'ac-label', 'middle');
      g += txt(177, 170, `Rg ${fmt(c.rg, 0)} kΩ`);
      g += txt(248, 216, `G = ${fmt(m.gain, 2)} · Vcc = ${fmt(rail, 1)} V`, 'ac-val', 'middle');
      return `<svg class="ac-schematic-svg" viewBox="0 0 600 250" role="img" aria-label="运放同相放大电路">${g}</svg>`;
    },
    diffamp(c, m) {
      let g = '';
      g += wire('M 40 85 H 160 M 220 85 H 280 M 140 85 V 185 H 270 M 240 85 V 120 H 270 M 360 150 H 470');
      g += zigH(160, 85, 60);
      g += arrow(70, 85, 110, 85);
      g += `<circle class="ac-node" cx="140" cy="85" r="3.5"/><circle class="ac-node" cx="240" cy="85" r="3.5"/><circle class="ac-node" cx="360" cy="150" r="3.5"/>`;
      g += `<path class="ac-comp ac-tri" d="M 270 95 L 270 205 L 360 150 Z"/>`;
      g += txt(284, 126, '−', 'ac-pin');
      g += txt(284, 190, '+', 'ac-pin');
      g += `<rect class="ac-block" x="470" y="120" width="110" height="60" rx="8"/>`;
      g += txt(525, 144, 'ADC', 'ac-block-title', 'middle');
      g += txt(525, 162, '0–3.3 V', 'ac-block-sub', 'middle');
      g += badge(190, 125, `Vshunt ${fmt(m.vshuntMv, 2)} mV`);
      g += badge(415, 130, `Vout ${fmt(m.vout, 2)} V`, m.sat ? 'bad' : '');
      g += txt(200, 58, `I = ${c.current >= 0 ? '+' : ''}${fmt(c.current, 1)} A`, 'ac-val', 'middle');
      g += txt(190, 170, `Rshunt ${fmt(c.rshunt, 0)} mΩ`, 'ac-label', 'middle');
      g += txt(315, 228, `G = ${fmt(c.gain, 0)} · 偏置 1.65 V`, 'ac-val', 'middle');
      g += txt(315, 88, '差分放大', 'ac-label', 'middle');
      return `<svg class="ac-schematic-svg" viewBox="0 0 600 250" role="img" aria-label="分流电阻差分放大电路">${g}</svg>`;
    },
    comparator(c, m) {
      let g = '';
      g += wire('M 114 95 H 180 V 120 H 230 M 92 185 H 230 M 320 155 H 450 M 345 155 V 50 H 310 M 250 50 H 190 V 185 M 70 207 V 218');
      g += `<rect class="ac-block" x="28" y="66" width="86" height="48" rx="8"/>`;
      g += txt(71, 84, '阈值 Vth', 'ac-block-sub', 'middle');
      g += txt(71, 102, `${fmt(c.vth, 2)} V`, 'ac-block-title', 'middle');
      g += `<circle class="ac-src" cx="70" cy="185" r="22"/>` + txt(70, 190, 'Vcell', 'ac-src-label', 'middle');
      g += gnd(70, 218);
      g += `<path class="ac-comp ac-tri" d="M 230 95 L 230 215 L 320 155 Z"/>`;
      g += txt(244, 128, '−', 'ac-pin');
      g += txt(244, 190, '+', 'ac-pin');
      g += zigH(250, 50, 60);
      g += `<circle class="ac-node" cx="345" cy="155" r="3.5"/><circle class="ac-node" cx="190" cy="185" r="3.5"/>`;
      g += `<rect class="ac-block" x="450" y="125" width="120" height="60" rx="8"/>`;
      g += txt(510, 149, 'MCU / FAULT', 'ac-block-title', 'middle');
      g += txt(510, 167, '硬件保护输入', 'ac-block-sub', 'middle');
      g += badge(88, 134, `Vcell ${fmt(c.vcell, 2)} V`);
      g += badge(510, 208, m.fault ? 'FAULT 低电平' : '正常 高电平', m.fault ? 'bad' : 'ok');
      g += txt(250, 30, 'Rh 正反馈', 'ac-label', 'middle');
      g += txt(300, 242, `Vlow = ${fmt(m.vlow, 3)} V · Vhigh = ${fmt(m.vhigh, 3)} V`, 'ac-val', 'middle');
      return `<svg class="ac-schematic-svg" viewBox="0 0 600 250" role="img" aria-label="比较器迟滞电路">${g}</svg>`;
    },
    chain(c, m) {
      let g = '';
      g += wire('M 86 130 H 115 M 225 130 H 245 M 355 130 H 370 M 445 135 H 465');
      g += `<rect class="ac-src" x="18" y="100" width="68" height="60" rx="10"/>`;
      g += txt(52, 126, '电芯', 'ac-block-title', 'middle');
      g += txt(52, 144, 'Vcell', 'ac-block-sub', 'middle');
      g += `<rect class="ac-block" x="115" y="88" width="110" height="84" rx="10"/>`;
      g += txt(170, 112, '分压 R1/R2', 'ac-block-title', 'middle');
      g += txt(170, 132, `${fmt(c.r1, 0)}k / ${fmt(c.r2, 0)}k`, 'ac-block-sub', 'middle');
      g += txt(170, 150, `比值 ${fmt(m.ratio, 3)}`, 'ac-block-sub', 'middle');
      g += `<rect class="ac-block" x="245" y="88" width="110" height="84" rx="10"/>`;
      g += txt(300, 112, 'RC 滤波', 'ac-block-title', 'middle');
      g += txt(300, 132, '10k / 100nF', 'ac-block-sub', 'middle');
      g += txt(300, 150, 'fc 159 Hz', 'ac-block-sub', 'middle');
      g += `<path class="ac-comp ac-tri" d="M 370 92 L 370 178 L 445 135 Z"/>`;
      g += txt(398, 141, '×1', 'ac-pin', 'middle');
      g += `<rect class="ac-block" x="465" y="90" width="115" height="80" rx="10"/>`;
      g += txt(522, 114, 'ADC', 'ac-block-title', 'middle');
      g += txt(522, 134, `${m.bits} bit`, 'ac-block-sub', 'middle');
      g += txt(522, 152, 'Vref 3.3 V', 'ac-block-sub', 'middle');
      g += badge(52, 200, `Vcell ${fmt(c.vcell, 2)} V`);
      g += badge(170, 200, `Vdiv ${fmt(m.vdiv, 3)} V`, m.sat ? 'bad' : '');
      g += badge(300, 200, `Vf ${fmt(m.vdiv, 3)} V`);
      g += badge(408, 200, `Vbuf ${fmt(m.vdiv, 3)} V`);
      g += badge(522, 200, `code ${m.code}`, m.sat ? 'bad' : '');
      g += txt(300, 232, `误差 ${m.errMv >= 0 ? '+' : ''}${fmt(m.errMv, 2)} mV · LSB ${fmt(m.lsbCell * 1000, 2)} mV`, 'ac-val', 'middle');
      return `<svg class="ac-schematic-svg" viewBox="0 0 600 250" role="img" aria-label="完整 BMS 电压采样链">${g}</svg>`;
    },
  };

  const CHART = {
    divider(c, m) {
      const pts = [];
      for (let v = 2.5; v <= 4.5 + 1e-9; v += 0.1) pts.push([v, v * m.ratio]);
      return chartSvg({
        title: '分压传递特性 Vout–Vcell', xLabel: 'Vcell (V)', yLabel: 'Vout (V)', xMin: 2.5, xMax: 4.5, yMin: 0, yMax: 4.5,
        band: { y0: 1.5, y1: 2.5, label: 'ADC 合适区间 1.5–2.5 V' },
        series: [{ points: pts, cls: 'ac-line-1', name: 'Vout' }],
        marker: { x: c.vcell, y: m.vout, label: `${fmt(m.vout, 3)} V` },
        xFmt: (v) => fmt(v, 1), yFmt: (v) => fmt(v, 1),
      });
    },
    rc(c, m) {
      const ptsIn = [];
      const ptsOut = [];
      const phase = Math.atan(1000 / m.fc);
      for (let i = 0; i <= 60; i += 1) {
        const t = (0.003 * i) / 60;
        ptsIn.push([t, 2.0 + 0.4 * Math.sin(2 * Math.PI * 1000 * t)]);
        ptsOut.push([t, 2.0 + 0.4 * m.gain1k * Math.sin(2 * Math.PI * 1000 * t - phase)]);
      }
      const tm = 0.0015;
      const ym = 2.0 + 0.4 * m.gain1k * Math.sin(2 * Math.PI * 1000 * tm - phase);
      return chartSvg({
        title: 'RC 低通：1 kHz 噪声输入 vs 输出', xLabel: '时间 (ms)', yLabel: '电压 (V)', xMin: 0, xMax: 0.003, yMin: 1.4, yMax: 2.6,
        probeScale: 1000,
        series: [{ points: ptsIn, cls: 'ac-line-2', name: '输入噪声' }, { points: ptsOut, cls: 'ac-line-1', name: '滤波输出' }],
        marker: { x: tm, y: ym, label: `输出 ${fmt(ym, 2)} V` },
        xFmt: (v) => fmt(v * 1000, 1), yFmt: (v) => fmt(v, 2),
      });
    },
    opamp(c, m) {
      const ideal = [];
      const actual = [];
      for (let i = 0; i <= 64; i += 1) {
        const vin = (3.2 * i) / 64;
        const v = vin * m.gain;
        ideal.push([vin, v]);
        actual.push([vin, Math.min(v, m.rail - 0.05)]);
      }
      return chartSvg({
        title: '运放传递特性：线性放大与削顶饱和', xLabel: 'Vin (V)', yLabel: 'Vout (V)', xMin: 0, xMax: 3.2, yMin: 0, yMax: m.rail,
        series: [{ points: ideal, cls: 'ac-line-2 ac-dash', name: '理想 Vin×G' }, { points: actual, cls: 'ac-line-1', name: '实际输出' }],
        marker: { x: c.vin, y: m.vout, label: `${fmt(m.vout, 2)} V${m.sat ? ' 饱和' : ''}` },
        xFmt: (v) => fmt(v, 1), yFmt: (v) => fmt(v, 1),
      });
    },
    diffamp(c, m) {
      const pts = [];
      for (let i = -10; i <= 10 + 1e-9; i += 0.5) {
        pts.push([i, clamp(1.65 + i * c.rshunt * 1e-3 * c.gain, 0, 3.3)]);
      }
      return chartSvg({
        title: '电流采样传递特性 Vout–I', xLabel: '电流 (A)', yLabel: 'Vout (V)', xMin: -10, xMax: 10, yMin: 0, yMax: 3.3,
        series: [{ points: pts, cls: 'ac-line-1', name: 'Vout' }],
        marker: { x: c.current, y: m.vout, label: `${fmt(m.vout, 2)} V${m.sat ? ' 饱和' : ''}` },
        xFmt: (v) => fmt(v, 0), yFmt: (v) => fmt(v, 1),
      });
    },
    comparator(c, m) {
      // FAULT is active-low: 1 = high level (normal), 0 = low level (fault).
      const up = [[2.5, 0], [m.vhigh, 0], [m.vhigh, 1], [3.5, 1]];
      const down = [[3.5, 1], [m.vlow, 1], [m.vlow, 0], [2.5, 0]];
      return chartSvg({
        title: '比较器迟滞回线（FAULT 低有效）', xLabel: 'Vcell (V)', yLabel: 'FAULT 电平', xMin: 2.5, xMax: 3.5, yMin: 0, yMax: 1, yTicks: 1,
        stepResponse: true,
        series: [{ points: up, cls: 'ac-line-1', name: '电压上升' }, { points: down, cls: 'ac-line-2 ac-dash', name: '电压下降' }],
        marker: { x: c.vcell, y: m.fault ? 0 : 1, label: m.fault ? 'FAULT 低' : '正常 高' },
        xFmt: (v) => fmt(v, 2), yFmt: (v) => (v ? '1 高' : '0 低'),
      });
    },
    chain(c, m) {
      const errPts = [];
      for (let i = 0; i <= 200; i += 1) {
        const v = 2.5 + (2.0 * i) / 200;
        const code = Math.round(clamp((v * m.ratio) / 3.3, 0, 1) * m.levels);
        const est = (code / m.levels) * 3.3 / m.ratio;
        errPts.push([v, (est - v) * 1000]);
      }
      const amp = Math.max(0.05, m.lsbCell * 1000 * 0.7);
      return chartSvg({
        title: `ADC 量化误差（${m.bits} bit，±½ LSB 内锯齿）`, xLabel: '真实 Vcell (V)', yLabel: '误差 (mV)', xMin: 2.5, xMax: 4.5, yMin: -amp, yMax: amp,
        series: [{ points: errPts, cls: 'ac-line-1', name: 'ADC 反算 − 真实' }],
        marker: { x: c.vcell, y: m.errMv, label: `误差 ${m.errMv >= 0 ? '+' : ''}${fmt(m.errMv, 2)} mV` },
        xFmt: (v) => fmt(v, 1), yFmt: (v) => fmt(v, 2),
      });
    },
  };

  window.registerAnalogExperiments({ LEVELS, LABS, CALC, SCHEM, CHART, chartSvg,
    wire, comp, zigV, zigH, capV, gnd, txt, badge, arrow, fmt, clamp });

  function fmtCtrl(ctrl, value) {
    if (ctrl.display) return ctrl.display(value);
    const digits = ctrl.digits ?? 2;
    return `${Number(value).toFixed(digits)}${ctrl.unit ? ` ${ctrl.unit}` : ''}`;
  }

  function controlsHtml(lab, c) {
    const parts = [];
    (lab.controls || []).forEach((ctrl) => {
      parts.push(`<label class="analog-slider">
        <span class="analog-ctrl-label"><span>${esc(ctrl.label)}</span><b data-analog-val="${ctrl.key}">${esc(fmtCtrl(ctrl, c[ctrl.key]))}</b></span>
        <input type="range" data-analog-ctrl="${ctrl.key}" min="${ctrl.min}" max="${ctrl.max}" step="${ctrl.step}" value="${c[ctrl.key]}"/>
      </label>`);
    });
    (lab.options || []).forEach((opt) => {
      parts.push(`<div class="analog-option-row">
        <span class="analog-ctrl-label"><span>${esc(opt.label)}</span></span>
        <div class="analog-option-group">${opt.values.map((v) => `<button type="button" class="analog-opt-btn${Number(v.value) === Number(c[opt.key]) ? ' active' : ''}" data-analog-opt="${opt.key}:${v.value}">${esc(v.label)}</button>`).join('')}</div>
      </div>`);
    });
    return parts.join('');
  }

  function metricsHtml(m) {
    return m.metrics.map((item) => `<div class="analog-metric${item.cls ? ` ${item.cls}` : ''}"><span>${esc(item.label)}</span><b>${esc(item.value)}</b></div>`).join('');
  }

  function tasksHtml(tasks) {
    return tasks.map((t) => `<li class="${t.ok ? 'ok' : ''}"><b>${t.ok ? '✓' : '○'}</b><span>${esc(t.label)}</span></li>`).join('');
  }

  function updateAnalogProgressUI() {
    const done = LABS.filter((lab) => isDone(lab.id)).length;
    const text = $('analog-progress-text');
    if (text) text.textContent = `${done} / ${LABS.length} 关`;
    const fill = $('analog-progress-fill');
    if (fill) fill.style.width = `${(done / LABS.length) * 100}%`;
    const side = $('analog-side-progress');
    if (side) side.textContent = `${done} / ${LABS.length}`;
  }

  function renderAnalogList() {
    $('analog-jump').value = state.activeId;
    const list = $('analog-lab-list');
    if (!list) return;
    let index = 0;
    list.innerHTML = LEVELS.map((level) => {
      const labs = LABS.filter((lab) => lab.level === level.id);
      return `<div class="analog-level">
        <div class="analog-level-head"><span>${esc(level.label)}</span><b>${labs.length} 关</b></div>
        ${labs.map((lab) => {
          index += 1;
          const done = isDone(lab.id);
          const active = lab.id === state.activeId;
          return `<button type="button" class="analog-lab-item${active ? ' active' : ''}${done ? ' done' : ''}" data-analog-lab="${lab.id}">
            <span class="analog-num">${done ? '✓' : String(index).padStart(2, '0')}</span>
            <span class="analog-item-body">
              <span class="analog-item-title">${esc(lab.title.split('：')[0])}</span>
              <span class="analog-item-tag">${esc(lab.tagline)}</span>
            </span>
            <span class="analog-item-state">${done ? '已过' : active ? '进行中' : ''}</span>
          </button>`;
        }).join('')}
      </div>`;
    }).join('');
    updateAnalogProgressUI();
  }

  function activeLab() {
    return LABS.find((lab) => lab.id === state.activeId) || LABS[0];
  }

  function renderAnalogStage() {
    const stage = $('analog-lab-stage');
    if (!stage) return;
    const lab = activeLab();
    const c = getCtrl(lab);
    const m = calcLab(lab, c);
    if (m.tasks.every((t) => t.ok) && !isDone(lab.id)) {
      state.progress[lab.id] = true;
      saveProgress();
      renderAnalogList();
    } else {
      updateAnalogProgressUI();
    }
    const idx = LABS.indexOf(lab);
    const done = isDone(lab.id);
    const allOk = m.tasks.every((t) => t.ok);
    const badgeText = allOk ? '本关已通过' : done ? '已通过 · 当前参数待调整' : '待过关';
    const level = LEVELS.find((item) => item.id === lab.level) || LEVELS[0];
    const prev = idx > 0 ? `<button type="button" class="btn btn-soft" data-analog-nav="${idx - 1}">← 上一关</button>` : '';
    const next = idx < LABS.length - 1 ? `<button type="button" class="btn btn-primary" data-analog-nav="${idx + 1}">下一关 →</button>` : '';
    stage.innerHTML = `<section class="panel analog-stage-panel" data-analog-stage="${lab.id}">
      <div class="analog-stage-head">
        <div>
          <div class="eyebrow">${esc(level.label)} · 第 ${idx + 1} / ${LABS.length} 关</div>
          <h2>${esc(lab.title)}</h2>
          <p class="analog-goal">${esc(lab.goal)}</p>
        </div>
        <div class="analog-stage-actions">
          <button type="button" class="btn btn-soft" data-analog-reset>恢复默认参数</button>
          <span id="analog-badge" class="analog-badge${done ? ' ok' : ''}">${badgeText}</span>
          ${labAfeConfig(lab, c) ? '<button type="button" class="btn btn-primary" data-analog-apply>应用到真实仿真 →</button>' : ''}
          <button type="button" class="btn btn-soft" data-analog-book="${esc(lab.chapterId)}">去书里看相关章节 →</button>
        </div>
      </div>
      <div class="analog-grid">
        <div class="analog-left">
          <div class="analog-card">
            <div class="analog-card-head"><span>实时电路</span><span class="analog-note">${esc(lab.circuitNote)}</span></div>
            <div id="analog-schematic" class="analog-schematic">${SCHEM[lab.id](c, m)}</div>
          </div>
          <div class="analog-card">
            <div class="analog-card-head"><span>${esc(lab.chartTitle)}</span></div>
            <div id="analog-chart" class="analog-chart">${CHART[lab.id](c, m)}</div>
            <div id="analog-probe">${probeHint}</div>
          </div>
        </div>
        <div class="analog-right">
          <div class="analog-card">
            <div class="analog-card-head"><span>调参数</span><span class="analog-note">拖动滑块，电路实时响应</span></div>
            <div class="analog-controls">${controlsHtml(lab, c)}</div>
          </div>
          <div class="analog-card">
            <div class="analog-card-head"><span>实时读数</span></div>
            <div id="analog-metrics" class="analog-metrics">${metricsHtml(m)}</div>
            <div id="analog-formula" class="analog-formula">${m.formula.map((line) => `<div class="analog-formula-line">${esc(line)}</div>`).join('')}</div>
          </div>
          <div class="analog-card analog-tasks-card">
            <div class="analog-card-head"><span>过关任务</span><span class="analog-note">全部满足即通过</span></div>
            <ul id="analog-tasks" class="analog-tasks">${tasksHtml(m.tasks)}</ul>
            <div class="analog-tip">${esc(lab.tip)}</div>
            <div class="analog-nav">${prev}${next}</div>
          </div>
        </div>
      </div>
    </section>`;
  }

  function updateAnalogDynamic(lab, c, m) {
    if (m.tasks.every((t) => t.ok) && !isDone(lab.id)) {
      state.progress[lab.id] = true;
      saveProgress();
      renderAnalogList();
    } else {
      updateAnalogProgressUI();
    }
    const done = isDone(lab.id);
    const allOk = m.tasks.every((t) => t.ok);
    const badgeEl = $('analog-badge');
    if (badgeEl) {
      badgeEl.textContent = allOk ? '本关已通过' : done ? '已通过 · 当前参数待调整' : '待过关';
      badgeEl.className = `analog-badge${done ? ' ok' : ''}`;
    }
    const schem = $('analog-schematic');
    if (schem) schem.innerHTML = SCHEM[lab.id](c, m);
    const chart = $('analog-chart');
    $('analog-probe').textContent = probeHint;
    if (chart) chart.innerHTML = CHART[lab.id](c, m);
    const metrics = $('analog-metrics');
    if (metrics) metrics.innerHTML = metricsHtml(m);
    const formula = $('analog-formula');
    if (formula) formula.innerHTML = m.formula.map((line) => `<div class="analog-formula-line">${esc(line)}</div>`).join('');
    const tasks = $('analog-tasks');
    if (tasks) tasks.innerHTML = tasksHtml(m.tasks);
    (lab.controls || []).forEach((ctrl) => {
      const el = document.querySelector(`#analog-lab-stage [data-analog-val="${ctrl.key}"]`);
      if (el) el.textContent = fmtCtrl(ctrl, c[ctrl.key]);
    });
    (lab.options || []).forEach((opt) => {
      document.querySelectorAll(`#analog-lab-stage [data-analog-opt^="${opt.key}:"]`).forEach((btn) => {
        const raw = btn.dataset.analogOpt.split(':').slice(1).join(':');
        btn.classList.toggle('active', Number(raw) === Number(c[opt.key]));
      });
    });
    const applyBtn = document.querySelector('#analog-lab-stage [data-analog-apply]');
    if (applyBtn && applyBtn.dataset.applied === '1') {
      applyBtn.disabled = false;
      applyBtn.textContent = '应用到真实仿真 →';
      applyBtn.dataset.applied = '';
    }
  }

  function selectExperiment(id) {
    state.activeId = id;
    renderAnalogList();
    renderAnalogStage();
    $('analog-lab-list').querySelector('.active')?.scrollIntoView({ block: 'nearest' });
    $('analog-lab-stage').scrollIntoView({ block: 'start' });
  }

  function init(options = {}) {
    openBook = typeof options.openBook === 'function' ? options.openBook : null;
    applyAfe = typeof options.applyAfe === 'function' ? options.applyAfe : null;
    loadProgress();
    const jump = $('analog-jump');
    jump.innerHTML = LEVELS.map(level => '<optgroup label="' + esc(level.label) + '">' +
      LABS.filter(lab => lab.level === level.id).map(lab =>
        '<option value="' + lab.id + '">' + esc(lab.title.split('：')[0]) + '</option>').join('') + '</optgroup>').join('');
    jump.addEventListener('change', () => selectExperiment(jump.value));
    const list = $('analog-lab-list');
    const stage = $('analog-lab-stage');
    if (list) {
      list.addEventListener('click', (event) => {
        const btn = event.target.closest('[data-analog-lab]');
        if (!btn) return;
        selectExperiment(btn.dataset.analogLab);
      });
    }
    if (stage) {
      stage.addEventListener('pointermove', event => {
        const svg = event.target.closest('.ac-chart-svg');
        if (svg) probeChart(svg, event);
      });
      stage.addEventListener('input', (event) => {
        const input = event.target.closest('[data-analog-ctrl]');
        if (!input) return;
        const lab = activeLab();
        const c = getCtrl(lab);
        c[input.dataset.analogCtrl] = Number(input.value);
        const m = calcLab(lab, c);
        updateAnalogDynamic(lab, c, m);
      });
      stage.addEventListener('click', (event) => {
        if (event.target.closest('[data-analog-reset]')) {
          delete state.ctrl[state.activeId];
          if (state.activeId === 'comparator') state.hyst = false;
          renderAnalogStage();
          return;
        }
        const opt = event.target.closest('[data-analog-opt]');
        if (opt) {
          const parts = opt.dataset.analogOpt.split(':');
          const key = parts[0];
          const raw = parts.slice(1).join(':');
          const lab = activeLab();
          const c = getCtrl(lab);
          const def = (lab.options || []).find((item) => item.key === key);
          const numeric = def && def.values.every((v) => typeof v.value === 'number');
          c[key] = numeric ? Number(raw) : raw;
          const m = calcLab(lab, c);
          updateAnalogDynamic(lab, c, m);
          return;
        }
        const nav = event.target.closest('[data-analog-nav]');
        if (nav) {
          const idx = Number(nav.dataset.analogNav);
          if (idx >= 0 && idx < LABS.length) {
            selectExperiment(LABS[idx].id);
          }
          return;
        }
        const apply = event.target.closest('[data-analog-apply]');
        if (apply && applyAfe) {
          const lab = activeLab();
          const cfg = labAfeConfig(lab, getCtrl(lab));
          if (!cfg) return;
          apply.disabled = true;
          apply.textContent = '正在应用…';
          Promise.resolve(applyAfe(cfg, { title: lab.title })).then((ok) => {
            if (!apply.isConnected) return;
            if (ok) {
              apply.textContent = '已应用到真实仿真 ✓';
              apply.disabled = true;
              apply.dataset.applied = '1';
            } else {
              apply.textContent = '应用到真实仿真 →';
              apply.disabled = false;
            }
          });
          return;
        }
        const book = event.target.closest('[data-analog-book]');
        if (book && openBook) openBook(book.dataset.analogBook);
      });
    }
    const openBookBtn = $('analog-open-book');
    if (openBookBtn) {
      openBookBtn.addEventListener('click', () => {
        if (openBook) openBook('analog-p0-06-roadmap');
      });
    }
  }

  function render() {
    renderAnalogList();
    renderAnalogStage();
  }

  window.BMSAnalog = { init, render };
})();
