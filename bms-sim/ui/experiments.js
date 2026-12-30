'use strict';
// Additional standalone experiments. Units in the controls are also used in the equations.
window.registerAnalogExperiments = function ({ LEVELS, LABS, CALC, SCHEM, CHART, chartSvg,
  wire, comp, zigV, zigH, capV, gnd, txt, badge, arrow, fmt, clamp }) {
  LEVELS.push({ id: 'passive', label: '暂态与选频' }, { id: 'power', label: '二极管与电源' },
    { id: 'switch', label: '晶体管与开关' }, { id: 'signal', label: '运算与振荡' });
  const pi = Math.PI;
  const ctrl = (key, label, unit, min, max, step, initial) => ({ key, label, unit, min, max, step,
    default: initial, digits: (String(step).split('.')[1] || '').length });
  const resistor = (initial = 10) => ctrl('r', '电阻 R', 'kΩ', 1, 50, 1, initial);
  const capacitor = (initial = 100) => ctrl('c', '电容 C', 'nF', 10, 500, 10, initial);
  const volts = (initial = 5) => ctrl('v', '电源电压', 'V', 1, 15, 0.5, initial);
  const frequency = () => ctrl('f', '输入频率', 'Hz', 100, 3000, 100, 1000);
  const metric = (label, n, unit, digits = 2) => ({ label, value: fmt(n, digits) + ' ' + unit });
  const task = (label, ok) => ({ label, ok });
  const trace = (name, fn) => ({ name, fn });
  function plot(xMax, xLabel, yLabel, ...lines) {
    const series = lines.map(({ name, fn }, i) => ({ name, cls: i ? 'ac-line-1' : 'ac-line-2',
      points: Array.from({ length: 401 }, (_, j) => {
        const x = xMax * j / 400;
        return [x, fn(x)];
      }) }));
    const values = series.flatMap(s => s.points.map(p => p[1]));
    const lo = Math.min(0, ...values), hi = Math.max(0, ...values);
    const pad = (hi - lo || 1) * 0.08;
    return { series, xMin: 0, xMax, xLabel, yLabel, yMin: lo - pad, yMax: hi + pad,
      xFmt: v => Number(v.toPrecision(3)).toString(), yFmt: v => Number(v.toPrecision(3)).toString() };
  }
  function lab(id, level, title, tagline, chapterId, controls, goal, tip, chartTitle, solve, draw) {
    LABS.push({ id, level, title, tagline, chapterId, controls, goal, tip, chartTitle, circuitNote: tagline });
    CALC[id] = solve;
    CHART[id] = (_, m) => chartSvg({ title: tagline, ...m.plot });
    SCHEM[id] = (c, m) => '<svg class="ac-schematic-svg" viewBox="0 0 600 250" role="img" aria-label="' + title + '">' +
      draw(c) + badge(470, 218, m.metrics[0].value) + '</svg>';
  }
  const label = (x, y, s) => txt(x, y, s, 'ac-label', 'middle');
  const node = (x, y) => '<circle class="ac-node" cx="' + x + '" cy="' + y + '" r="4"/>';
  const source = s => wire('M65 60 V108 M65 156 V210 H355') + gnd(200, 210) +
    '<circle class="ac-src" cx="65" cy="132" r="24"/>' + label(65, 137, s);
  const capH = (x, y) => '<g transform="translate(' + x + ' ' + y + ') rotate(90)">' + capV(0, 0) + '</g>';
  const coil = x => comp('M' + x + ' 60 ' + 'a9 12 0 0 1 18 0 '.repeat(4));
  const diode = (x, y, zener = false) => '<g transform="translate(' + x + ' ' + y + ')">' +
    comp('M-13 -13 V13 L13 0 Z ' + (zener ? 'M7 -18 L13 -12 V12 L19 18' : 'M13 -14 V14')) + '</g>';
  function network(input, top, topLabel, branch, sideLabel, output = 'Vout') {
    return source(input) + wire('M65 60 H160 M232 60 H465 M355 60 V100 M355 166 V210') +
      top + label(196, 32, topLabel) + branch + label(448, 139, sideLabel) + node(355, 60) + label(495, 65, output);
  }
  const topR = () => zigH(160, 60, 72);
  const sideR = () => zigV(355, 100, 66);
  const sideC = () => wire('M355 100 V119 M355 147 V166') + capV(355, 133);
  const rcDraw = c => network('脉冲', topR(), c.r + ' kΩ', sideC(), c.c + ' nF');
  const passive = 'analog-p1-02-ch1', diodes = 'analog-p1-03-ch2', amps = 'analog-p2-02-ch12';

  lab('pulse', 'passive', 'RC 充放电', '矩形脉冲与电容记忆', passive,
    [resistor(), capacitor(), ctrl('width', '高电平时长', 'ms', 0.5, 10, 0.5, 1)],
    '向初始电压为零的电容送入一次 5 V 脉冲。让它充到 4.5 V，并在下降沿后 2 ms 内放到 0.5 V 以下。',
    '增大脉宽会提高充电峰值。减小时间常数可以加快充电和放电。', '单次脉冲响应', c => {
      const tau = c.r * c.c / 1000, peak = 5 * (1 - Math.exp(-c.width / tau));
      const tail = peak * Math.exp(-2 / tau);
      return { metrics: [metric('充电峰值', peak, 'V'), metric('2 ms 后残压', tail, 'V'), metric('τ', tau, 'ms')],
        formula: ['充电 Vc = 5(1 − e^(−t/τ))', '放电 Vc = V峰 × e^(−Δt/τ)，τ = RC'],
        tasks: [task('峰值 ≥ 4.5 V', peak >= 4.5), task('残压 ≤ 0.5 V', tail <= 0.5)],
        plot: plot(c.width + 4, '时间 / ms', '电压 / V', trace('输入', t => t < c.width ? 5 : 0),
          trace('电容', t => t < c.width ? 5 * (1 - Math.exp(-t / tau)) : peak * Math.exp((c.width - t) / tau))) };
    }, rcDraw);

  lab('rl', 'passive', 'RL 电流建立', '电感储能与电流爬升', passive,
    [volts(), ctrl('r', '串联电阻', 'Ω', 10, 200, 5, 100), ctrl('l', '电感', 'mH', 1, 100, 1, 50)],
    '给串联 RL 加直流阶跃。选择电阻和电感，使稳态电流达到 80–120 mA，且 1 ms 内达到稳态的 90%。',
    '假设电感初始电流为零，忽略绕组电阻。电感决定爬升速度，稳态电流由电压和电阻决定。', '电流阶跃响应', c => {
      const tau = c.l / c.r, current = 1000 * c.v / c.r, rise = tau * Math.log(10);
      return { metrics: [metric('稳态电流', current, 'mA'), metric('达到 90%', rise, 'ms'), metric('稳态储能', c.l * current ** 2 / 2000, 'µJ')],
        formula: ['τ = L/R，I(t) = (V/R)(1 − e^(−t/τ))', 'E = LI²/2'],
        tasks: [task('稳态 80–120 mA', current >= 80 && current <= 120), task('t90 ≤ 1 ms', rise <= 1)],
        plot: plot(5 * tau, '时间 / ms', '电流 / mA', trace('电感电流', t => current * (1 - Math.exp(-t / tau)))) };
    }, c => network(c.v + ' V', coil(160), c.l + ' mH', sideR(), c.r + ' Ω', 'VR'));

  lab('highpass', 'passive', 'RC 高通耦合', '低频抑制与相位超前', passive, [resistor(), capacitor(), frequency()],
    '让正弦信号通过串联电容。保留至少 90% 的信号幅度，同时把 50 Hz 干扰压到 20% 以下。',
    '图中为稳态波形。提高截止频率能减弱低频干扰，也会让通带信号损失更多。', '输入与输出的相位差', c => {
      const fc = 1e6 / (2 * pi * c.r * c.c), gain = f => f / Math.hypot(f, fc);
      const a = gain(c.f), phase = Math.atan(fc / c.f), w = 2 * pi * c.f / 1000;
      return { metrics: [metric('截止频率', fc, 'Hz'), metric('信号保留', a * 100, '%'), metric('50 Hz 保留', gain(50) * 100, '%'), metric('超前', phase * 180 / pi, '°')],
        formula: ['fc = 1/(2πRC)，|H| = f/√(f² + fc²)'],
        tasks: [task('信号 ≥ 90%', a >= 0.9), task('50 Hz ≤ 20%', gain(50) <= 0.2)],
        plot: plot(2000 / c.f, '时间 / ms', '电压 / V', trace('输入', t => Math.sin(w*t)), trace('输出', t => a * Math.sin(w*t + phase))) };
    }, c => network('正弦', capH(196, 60) + wire('M160 60 H182 M210 60 H232'), c.c + ' nF', sideR(), c.r + ' kΩ'));

  lab('resonance', 'passive', '串联 RLC 谐振', '扫频寻找电流峰值', passive,
    [ctrl('r', '电阻', 'Ω', 10, 200, 5, 100), ctrl('l', '电感', 'mH', 1, 50, 1, 10),
      ctrl('c', '电容', 'nF', 10, 2000, 10, 500)],
    '用 1 V 峰值正弦源扫频。把共振点调到 1 kHz 附近，同时控制半功率带宽。',
    '理想串联电路中，谐振时感抗与容抗抵消。减小电阻会抬高峰值并缩窄带宽。', '扫频曲线 · 电流峰值', c => {
      const f0 = 1e6 / (2*pi*Math.sqrt(c.l*c.c)), bw = 1000*c.r/(2*pi*c.l);
      const current = f => f ? 1000 / Math.hypot(c.r, 2*pi*f*c.l/1000 - 1e9/(2*pi*f*c.c)) : 0;
      const curve = plot(2*f0, '频率 / Hz', '电流 / mA', trace('电流幅度', current));
      curve.marker = { x: f0, y: current(f0), label: fmt(f0, 1) + ' Hz' };
      return { metrics: [metric('谐振频率', f0, 'Hz'), metric('带宽', bw, 'Hz'), metric('品质因数 Q', f0/bw, ''), metric('峰值电流', current(f0), 'mA')],
        formula: ['f₀ = 1/(2π√(LC))，带宽 = R/(2πL)，Q = f₀/带宽'],
        tasks: [task('950–1050 Hz 谐振', Math.abs(f0-1000) <= 50), task('带宽 150–350 Hz', bw >= 150 && bw <= 350)], plot: curve };
    }, c => source('1 V') + wire('M65 60 H102 M174 60 H240 M312 60 H355 V100 M355 166 V210') + zigH(102,60,72) + coil(240) + sideC() +
      label(138,32,c.r+' Ω') + label(276,32,c.l+' mH') + label(430,139,c.c+' nF') + arrow(190,60,220,60));

  const verticalDiode = (zener = false) => wire('M355 100 V120 M355 146 V166') +
    '<g transform="translate(355 133) rotate(' + (zener ? -90 : 90) + ')">' + diode(0, 0, zener) + '</g>';
  lab('led', 'power', 'LED 限流', '正向压降与电阻功耗', diodes,
    [volts(), ctrl('vf', '正向压降', 'V', 1.5, 3.5, 0.1, 2), ctrl('r', '限流电阻', 'Ω', 50, 2000, 10, 100)],
    '让 LED 工作在 8–12 mA，检查串联电阻的耗散功率。', '采用恒压降近似，忽略温度与器件离散性。试着把电源降到正向压降以下。', '电源电压扫描', c => {
      const current = v => Math.max(v-c.vf, 0)*1000/c.r, i = current(c.v), power = i*i*c.r/1000;
      const curve = plot(15, '电源 / V', '电流 / mA', trace('LED 电流', current));
      curve.marker = { x: c.v, y: i, label: fmt(i, 1)+' mA' };
      return { metrics: [metric('LED 电流', i, 'mA'), metric('电阻功耗', power, 'mW'), metric('LED 功耗', i*c.vf, 'mW')],
        formula: ['I = max(Vs − Vf, 0)/R，PR = I²R'], tasks: [task('8–12 mA', i >= 8 && i <= 12), task('电阻功耗 ≤ 60 mW', power <= 60)], plot: curve };
    }, c => network(c.v+' V', topR(), c.r+' Ω', verticalDiode()+arrow(372,122,390,106)+arrow(382,128,400,112), 'Vf '+c.vf+' V', 'VLED'));

  lab('zener', 'power', '齐纳并联稳压', '负载电流与稳压余量', 'analog-p1-10-ch9',
    [volts(9), ctrl('r', '串联电阻', 'Ω', 50, 1500, 10, 1000), ctrl('load', '负载电阻', 'kΩ', 0.5, 5, 0.1, 1)],
    '让 5.1 V 稳压管进入反向击穿区，留出至少 3 mA 稳压电流，并限制管耗。', '稳压管使用理想硬钳位。电源过低或负载过重时，输出退化为电阻分压。', '带负载的稳压特性', c => {
      const output = v => Math.min(5.1, v/(1+c.r/(1000*c.load))), v = output(c.v);
      const iz = Math.max(0, (c.v-v)*1000/c.r - v/c.load), p = iz*v;
      const curve = plot(15, '输入 / V', '输出 / V', trace('输出电压', output));
      curve.marker = { x: c.v, y: v, label: fmt(v)+' V' };
      return { metrics: [metric('输出', v, 'V'), metric('稳压管电流', iz, 'mA'), metric('负载电流', v/c.load, 'mA'), metric('管耗', p, 'mW')],
        formula: ['Vo = min(5.1 V, Vs × RL/(R + RL))', 'Iz = (Vs − Vo)/R − Vo/RL'], tasks: [task('Iz ≥ 3 mA', iz >= 3), task('管耗 ≤ 80 mW', p <= 80)], plot: curve };
    }, c => network(c.v+' V', topR(), c.r+' Ω', verticalDiode(true), '5.1 V', 'Vo') +
      wire('M290 60 V100 M290 166 V210') + zigV(290,100,66) + label(205,139,c.load+' kΩ') + node(290,60));

  const acPeak = () => ctrl('v', '交流峰值', 'V', 2, 18, 0.5, 6);
  lab('half', 'power', '半波整流', '导通角与直流分量', diodes,
    [acPeak(), ctrl('vf', '二极管压降', 'V', 0.2, 1, 0.1, 0.7), resistor()],
    '用一个二极管截去负半周。让输出平均值达到 2.5–3 V，把峰值电流限制在 2 mA 内。', '50 Hz 正弦源，纯电阻负载。平均电压按整个周期计算，包含截止的半周。', '半波整流 · 两个周期', c => {
      const input = t => c.v*Math.sin(pi*t/10), angle = Math.asin(c.vf/c.v);
      const avg = (2*c.v*Math.cos(angle) - (pi-2*angle)*c.vf)/(2*pi), peak = (c.v-c.vf)/c.r;
      return { metrics: [metric('平均输出', avg, 'V'), metric('峰值电流', peak, 'mA'), metric('导通角', 180-360*angle/pi, '°')],
        formula: ['Vo = max(Vin − Vf, 0)，导通角 = π − 2 asin(Vf/V峰)'],
        tasks: [task('平均 2.5–3 V', avg >= 2.5 && avg <= 3), task('峰值电流 ≤ 2 mA', peak <= 2)],
        plot: plot(40, '时间 / ms', '电压 / V', trace('交流', input), trace('负载', t => Math.max(0,input(t)-c.vf))) };
    }, c => network('50 Hz', diode(196,60)+wire('M160 60 H183 M209 60 H232'), 'Vf '+c.vf+' V', sideR(), c.r+' kΩ'));

  lab('bridge', 'power', '全桥整流与滤波', '储能电容与负载纹波', 'analog-p2-03-ch13',
    [acPeak(), ctrl('load', '负载', 'Ω', 100, 2000, 50, 500), ctrl('c', '滤波电容', 'µF', 10, 1000, 10, 20)],
    '用全桥和储能电容把 50 Hz 交流变成直流。让谷值达到 5 V，峰峰纹波不超过 0.5 V。',
    '每次两管导通，各降 0.7 V。假设理想电源，忽略浪涌、源阻抗与电容 ESR。观察稳态的四个充放电周期。', '全波整流与电容保持', c => {
      const raw = t => Math.max(0, c.v*Math.abs(Math.cos(pi*t/10))-1.4);
      const decay = Math.exp(-0.1*1000/(c.load*c.c));
      let v = raw(0);
      const samples = Array.from({ length: 401 }, (_, i) => (v = Math.max(raw(i/10), v*decay)));
      const low = Math.min(...samples), ripple = Math.max(...samples)-low;
      return { metrics: [metric('谷值', low, 'V'), metric('纹波', ripple, 'Vpp', 3), metric('纹波频率', 100, 'Hz', 0)],
        formula: ['每 0.1 ms 更新：Vc = max(|Vin| − 1.4 V, V上次 × e^(−Δt/RC))'],
        tasks: [task('谷值 ≥ 5 V', low >= 5), task('纹波 ≤ 0.5 Vpp', ripple <= 0.5)],
        plot: plot(40, '时间 / ms', '电压 / V', trace('桥后未滤波', raw), trace('电容', t => samples[Math.round(t*10)])) };
    }, c => '<rect class="ac-block" x="150" y="66" width="110" height="114" rx="9"/>' + label(205,118,'全桥 D1–D4') + label(205,145,'2 × 0.7 V') +
      wire('M65 102 V85 H150 M65 150 V162 H150 M260 85 H490 V105 M490 155 V190 H260 V162 M355 85 V123 M355 151 V190') +
      '<circle class="ac-src" cx="65" cy="126" r="24"/>' + label(65,131,'50 Hz') + label(65,60,c.v+' Vpk') + capV(355,137) +
      zigV(490,105,50) + label(405,113,c.c+' µF') + label(542,135,c.load+' Ω') + label(355,60,'+ Vout') + gnd(355,190));

  function switchDraw(c, mos) {
    const device = mos ? comp('M275 111 V169 M289 111 V169 M289 116 H320 V99 M289 164 H320 V186') + wire('M90 140 H275') :
      comp('M275 111 V169 M275 129 L320 99 M275 151 L320 186') + arrow(286,160,309,178) +
      wire('M90 140 H144 M212 140 H275') + zigH(144,140,68) + label(178,114,c.rb+' kΩ');
    return device + label(60,145,c.drive+' V') + wire('M320 22 V35 M320 85 V99 H465 M320 186 V202') + node(320,99) +
      zigV(320,35,50) + label(320,16,'+5 V') + label(389,65,c.r+' Ω') + label(500,104,'Vout') + gnd(320,202) + label(385,156,mos ? 'NMOS' : 'NPN');
  }
  const drive = () => ctrl('drive', '驱动电压', 'V', 0, 5, 0.1, 1);
  const loadR = () => ctrl('r', '负载电阻', 'Ω', 50, 500, 10, 100);
  lab('bjt', 'switch', 'BJT 低端开关', '基极驱动与饱和', 'analog-p1-04-ch3',
    [drive(), ctrl('rb', '基极电阻', 'kΩ', 0.5, 10, 0.5, 5), loadR()],
    '用 NPN 管拉低输出。让晶体管饱和并驱动至少 30 mA 的负载，同时限制基极电流。',
    '分段模型取 β = 100，VBE = 0.7 V，饱和压降 0.2 V。观察继续增加基极驱动时输出的变化。', '输入电压扫描', c => {
      const ib = v => Math.max(0,v-0.7)/c.rb, out = v => Math.max(0.2,5-100*ib(v)*c.r/1000);
      const v = out(c.drive), i = (5-v)*1000/c.r;
      const curve = plot(5, '基极驱动 / V', '集电极 / V', trace('VCE', out));
      curve.marker = { x: c.drive, y: v, label: fmt(v)+' V' };
      return { metrics: [metric('VCE', v, 'V'), metric('基极电流', ib(c.drive), 'mA', 3), metric('集电极电流', i, 'mA')],
        formula: ['IB = max(V驱 − 0.7 V, 0)/RB', 'IC = min(100 IB, 4.8 V/RL)'],
        tasks: [task('饱和且 IC ≥ 30 mA', v <= 0.200001 && i >= 30), task('IB ≤ 1 mA', ib(c.drive) <= 1)], plot: curve };
    }, c => switchDraw(c, false));

  lab('mos', 'switch', 'MOSFET 负载线', '栅压与导通损耗', 'analog-p1-05-ch4',
    [drive(), ctrl('vt', '开启阈值', 'V', 1, 3, 0.1, 2), loadR()],
    '调节栅压，让 5 V 电源向负载送出至少 40 mA，同时把 MOS 管的耗散功率降到 10 mW 以内。',
    '长沟道平方律教学模型，k = 0.1 A/V²。阈值只表示沟道开始导电。图中工作点由器件电流与负载电流相等确定。', '栅压扫描 · 漏极电压', c => {
      function out(gate) {
        const u = Math.max(0, gate-c.vt);
        let low = 0, high = 5;
        for (let i = 0; i < 30; i++) {
          const v = (low+high)/2, d = Math.min(u,v);
          if (0.1*(u*d-d*d/2) > (5-v)/c.r) high = v;
          else low = v;
        }
        return high;
      }
      const v = out(c.drive), i = (5-v)*1000/c.r, p = v*i;
      const curve = plot(5, '栅压 / V', '漏极 / V', trace('VDS', out));
      curve.marker = { x: c.drive, y: v, label: fmt(v)+' V' };
      return { metrics: [metric('VDS', v, 'V'), metric('漏极电流', i, 'mA'), metric('导通损耗', p, 'mW')],
        formula: ['u = max(VGS − Vth, 0)，d = min(u, VDS)', 'ID = k(ud − d²/2) = (5 V − VDS)/RL'],
        tasks: [task('ID ≥ 40 mA', i >= 40), task('损耗 ≤ 10 mW', p <= 10)], plot: curve };
    }, c => switchDraw(c, true));

  lab('pwm', 'switch', 'PWM 转模拟电压', '占空比与纹波', passive,
    [ctrl('d', '占空比', '%', 5, 95, 5, 25), frequency(), resistor(), capacitor()],
    '把 0–5 V 的 PWM 变成约 2.5 V 直流，同时让输出纹波低于 0.15 V。', '假设负载阻抗无限大。增大 RC 或提高开关频率可以减小纹波，增大 RC 也会延长建立时间。', 'PWM 稳态波形', c => {
      const T = 1000/c.f, on = T*c.d/100, tau = c.r*c.c/1000;
      const high = 5*(1-Math.exp(-on/tau))/(1-Math.exp(-T/tau)), low = high*Math.exp((on-T)/tau);
      const phase = t => T*((t/T+1e-10)%1);
      const output = t => phase(t) < on ? 5+(low-5)*Math.exp(-phase(t)/tau) : high*Math.exp((on-phase(t))/tau);
      return { metrics: [metric('输出均值', c.d/20, 'V'), metric('纹波', high-low, 'Vpp', 3), metric('τ', tau, 'ms')],
        formula: ['均值 = 5 V × D，V谷 = V峰 × e^(−(1−D)T/RC)'],
        tasks: [task('均值 2.4–2.6 V', c.d === 50), task('纹波 < 0.15 Vpp', high-low < 0.15)],
        plot: plot(4*T, '时间 / ms', '电压 / V', trace('PWM', t => phase(t)<on ? 5 : 0), trace('输出', output)) };
    }, rcDraw);

  function opDraw(c) {
    const feedback = c.rf ? zigH(252,45,76) : capH(290,45) + wire('M252 45 H276 M304 45 H328');
    return label(56,124,'Vin') + wire('M85 120 H115 M185 120 H255 M220 120 V45 H252 M328 45 H410 V140 M365 140 H470 M255 160 H220 V188') +
      zigH(115,120,70) + label(150,96,c.r+' kΩ') + comp('M255 87 L365 140 L255 193 Z') + label(270,125,'−') + label(270,165,'+') +
      node(220,120) + node(410,140) + feedback + label(290,22,c.rf ? c.rf+' kΩ' : c.c+' nF') + label(505,145,'Vout') + gnd(220,188) + label(315,210,'±5 V');
  }
  lab('invert', 'signal', '反相放大器', '负反馈与削顶失真', amps,
    [resistor(), ctrl('rf', '反馈电阻', 'kΩ', 1, 100, 1, 80), ctrl('v', '输入峰值', 'V', 0.1, 3, 0.1, 1)],
    '把 1 kHz 正弦波反相放大 3 倍，使输出峰值落在 3–4.5 V。', '理想运放仅限制输出摆幅为 ±5 V。出现平顶后，线性增益公式只能预测削顶前的电压。', '反相与限幅', c => {
      const gain = -c.rf/c.r, input = t => c.v*Math.sin(2*pi*t), peak = -gain*c.v;
      return { metrics: [metric('实际峰值', Math.min(5,peak), 'V'), metric('线性增益', gain, '倍'), metric('理想峰值', peak, 'V')],
        formula: ['Vo = 限幅(−Vin × Rf/Rin, ±5 V)'], tasks: [task('增益 −3 ± 0.1', Math.abs(gain+3) <= 0.100001), task('峰值 3–4.5 V', peak >= 3 && peak <= 4.5)],
        plot: plot(2, '时间 / ms', '电压 / V', trace('输入', input), trace('输出', t => clamp(input(t)*gain,-5,5))) };
    }, opDraw);

  lab('integrate', 'signal', '运放积分器', '方波转换成三角波', amps, [resistor(), capacitor(), frequency()],
    '输入 ±1 V 对称方波，调节积分速度，使三角波达到 3–4 Vpp，输入频率保持在 500 Hz 以上。',
    '假设初始输出居中，忽略失调和漂移。输出达到 ±5 V 时停止继续积分，输入反向后离开饱和。', '积分斜率与输出摆幅', c => {
      const T = 1000/c.f, tau = c.r*c.c/1000, peak = Math.min(5,T/(4*tau));
      const phase = t => T*((t/T+1e-10)%1);
      const output = t => phase(t)<T/2 ? Math.max(-5,peak-phase(t)/tau) : Math.min(5,-peak+(phase(t)-T/2)/tau);
      return { metrics: [metric('输出峰峰值', 2*peak, 'Vpp'), metric('斜率绝对值', 1/tau, 'V/ms'), metric('周期', T, 'ms')],
        formula: ['dVo/dt = −Vin/(RC)，未饱和时 Vpp = 1 V × T/(2RC)'],
        tasks: [task('输出 3–4 Vpp', 2*peak >= 3 && 2*peak <= 4), task('频率 ≥ 500 Hz', c.f >= 500)],
        plot: plot(2*T, '时间 / ms', '电压 / V', trace('方波', t => phase(t)<T/2 ? 1 : -1), trace('积分输出', output)) };
    }, opDraw);

  lab('timer', 'signal', '555 无稳态振荡器', '充放电阈值与占空比', 'analog-p1-11-ch10',
    [ctrl('a', '电阻 RA', 'kΩ', 1, 50, 1, 20), ctrl('b', '电阻 RB', 'kΩ', 1, 100, 1, 10), capacitor()],
    '让 5 V 供电的 555 输出约 1 kHz 的时钟，并让高电平占比接近 60%。', '电容在电源的 1/3 与 2/3 之间摆动。高电平通过 RA 和 RB 充电，低电平仅经 RB 放电。', '定时电容与方波输出', c => {
      const charge = (c.a+c.b)*c.c/1000, discharge = c.b*c.c/1000;
      const on = Math.LN2*charge, T = Math.LN2*(charge+discharge), f = 1000/T, duty = 100*on/T;
      const phase = t => T*((t/T+1e-10)%1);
      const v = t => phase(t)<on ? 5-10/3*Math.exp(-phase(t)/charge) : 10/3*Math.exp((on-phase(t))/discharge);
      return { metrics: [metric('频率', f, 'Hz'), metric('占空比', duty, '%'), metric('高电平', on, 'ms', 3), metric('低电平', T-on, 'ms', 3)],
        formula: ['T = ln(2) × (RA + 2RB)C，D = (RA + RB)/(RA + 2RB)'],
        tasks: [task('950–1050 Hz', Math.abs(f-1000)<=50), task('占空比 58–62%', duty>=58 && duty<=62)],
        plot: plot(3*T, '时间 / ms', '电压 / V', trace('输出', t => phase(t)<on ? 5 : 0), trace('电容', v)) };
    }, c => '<rect class="ac-block" x="270" y="58" width="160" height="130" rx="9"/>' + label(350,105,'555') + label(350,130,'无稳态') +
      wire('M135 26 H350 V58 M135 26 V36 M135 82 V98 M135 90 H270 M135 144 V166 H270 M135 166 V176 M135 204 V214 H350 V188 M430 120 H490') +
      zigV(135,36) + zigV(135,98) + capV(135,190) + node(135,90) + node(135,166) + gnd(220,214) + label(242,18,'+5 V') +
      label(70,62,'RA '+c.a+' kΩ') + label(70,126,'RB '+c.b+' kΩ') + label(70,194,c.c+' nF') + label(215,78,'7 放电') + label(215,155,'2 / 6') + label(520,125,'3 OUT'));
};
