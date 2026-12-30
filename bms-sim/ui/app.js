(() => {
  'use strict';

  const tauri = window.__TAURI__;
  const invoke = tauri?.core?.invoke ? tauri.core.invoke.bind(tauri.core) : null;

  const BASE_TICK_MS = 420;
  const CHART = { W: 680, H: 246, L: 54, R: 16, T: 18, B: 38 };
  const SCENARIO_LABELS = {
    nominal: '正常放电',
    spike: '电压闪降一下',
    undervoltage: '电芯持续欠压',
    stale: '读数不更新',
    feedback: '开关粘住了',
    timeout: '远程指令掉线',
    transfer: '换档：更短周期、更小电池',
  };
  const SCENARIO_PRIMARY_BOOK = {
    nominal: 'course-10',
    spike: 'course-08',
    undervoltage: 'course-08',
    stale: 'course-06',
    feedback: 'course-09',
    timeout: 'course-18',
    transfer: 'course-21',
  };
  const PHYS_MODE_NAMES = { discharge: '放电', charge: '充电', rest: '静置' };
  const PHYS_PRESET_TONE = {
    discharge: 'ok',
    high_rate: 'warn',
    charge: 'ok',
    weak_cell: 'warn',
    cold: 'ok',
    short: 'danger',
  };
  const PHYS_FAULT_META = {
    SCD: {
      name: '短路保护 SCD',
      title: '短路保护（SCD）立即锁存',
      detail: '外部短路让放电电流超过 25 A，短路保护立即动作并锁存。',
    },
    OCP: {
      name: '过流保护 OCP',
      title: '放电过流保护（OCP）锁存',
      detail: '放电电流超过 10 A 并持续 0.2 秒，过流保护动作并锁存。',
    },
    OVP: {
      name: '过压保护 OVP',
      title: '过压保护（OVP）锁存',
      detail: '最高电芯达到 4.20 V 并持续 0.2 秒，过压保护动作并锁存。',
    },
    UVP: {
      name: '欠压保护 UVP',
      title: '欠压保护（UVP）锁存',
      detail: '最低电芯降到 3.00 V 及以下并持续 0.2 秒，欠压保护动作并锁存。',
    },
    OT: {
      name: '温度保护 OT',
      title: '温度保护（OT）锁存',
      detail: '电芯温度超出 0–45 °C 并持续 0.2 秒，温度保护动作并锁存。',
    },
  };
  const PHYS_MAX_HISTORY = 720;
  const PHYS_SPEEDS = [1, 10, 60, 240];
  const PHYS_CHART_IDS = ['phys-voltage-chart', 'phys-soc-chart', 'phys-current-chart', 'phys-temp-chart'];
  const AFE_DEFAULTS = { r1Kohm: 30, r2Kohm: 20, rcRKohm: 10, rcCNf: 100, adcBits: 16 };
  const AFE_PRESETS = {
    standard: { ...AFE_DEFAULTS },
    '12bit': { ...AFE_DEFAULTS, adcBits: 12 },
    '10bit': { ...AFE_DEFAULTS, adcBits: 10 },
    slow: { ...AFE_DEFAULTS, rcRKohm: 100, rcCNf: 1000 },
    saturate: { ...AFE_DEFAULTS, r1Kohm: 10, r2Kohm: 100, adcBits: 12 },
  };
  const LESSON_LEVELS = [
    {
      id: 'basics',
      label: '入门',
      title: '入门 · 建立直觉',
      desc: '先看懂电压、内阻、发热、保护和充电的基本因果。',
    },
    {
      id: 'advanced',
      label: '进阶',
      title: '进阶 · 看见模型',
      desc: '观察 EKF 失配、热平衡与锁存时序，理解模型和真实电芯的差异。',
    },
    {
      id: 'challenge',
      label: '精通挑战',
      title: '精通 · 综合控制',
      desc: '在温度、电流和保护边界之间做权衡，把电池安全运行到目标。',
    },
  ];

  const FAULT_META = {
    UV: {
      name: '欠压',
      title: '欠压保护动作，开关断开',
      detail: '某节电芯连续 0.2 秒低于 3.00 V 安全线，触发欠压保护并锁存。',
      kind: 'fault',
    },
    OV: {
      name: '过压',
      title: '过压保护触发，禁止充电',
      detail: '某节电芯达到 4.20 V 过压线，触发过压保护并锁存。',
      kind: 'fault',
    },
    TEMP: {
      name: '温度越界',
      title: '温度越界保护触发',
      detail: '电芯温度超出 0–45 °C 的允许范围。',
      kind: 'fault',
    },
    SAMPLE_INVALID: {
      name: '读数无效',
      title: '读数被判无效，开关断开',
      detail: '读数太旧、时间戳没有更新，或电芯数量/数值不对，不能当作新数据；电量停止更新。',
      kind: 'warn',
    },
    SAMPLE_GAP: {
      name: '采样断档',
      title: '两拍之间缺少数据，电量停止更新',
      detail: '相邻两拍间隔超过采样周期的 1.5 倍，不知道中间流了多少电。',
      kind: 'warn',
    },
    COMM_TIMEOUT: {
      name: '通信超时',
      title: '远程指令过期，开关断开',
      detail: '最近一次远程指令超过 0.30 秒没有更新，控制器不再接受远程操作。',
      kind: 'warn',
    },
    ACTUATOR_STUCK: {
      name: '开关粘连',
      title: '判定开关粘连，故障锁存',
      detail: '开关已经下令断开满 0.2 秒，但反馈仍显示接通，判断开关卡住了。',
      kind: 'fault',
    },
  };

  const state = {
    scenarios: [],
    physPresets: [],
    phys: {
      presetId: null,
      presetInfo: null,
      frame: null,
      prevFrame: null,
      history: [],
      events: [],
      eventSeq: 0,
      eventsDirty: false,
      hover: null,
      diagSignature: '',
      injectionSeq: 0,
      analogSeq: 0,
      afePending: null,
      afeSig: '',
      speed: 60,
      playing: false,
      resumeOnReturn: false,
      raf: 0,
      lastTs: 0,
      lastRenderAt: 0,
      inFlight: false,
      reqSeq: 0,
      resetSeq: 0,
      faultPaused: false,
      cvAnnounced: false,
      doneAnnounced: false,
    },
    learn: {
      lessons: [],
      progress: {},
      activeId: null,
      stepIndex: 0,
      stepPassed: false,
      lastMessage: '',
      lastCheckAt: 0,
      checking: false,
      checkSeq: 0,
      quizFeedback: null,
      quizPending: false,
      pendingCheck: false,
      suspended: false,
    },
    testbench: {
      plans: [],
      runningId: null,
      report: null,
    },
    scenarioId: null,
    customName: null,
    run: null,
    events: [],
    index: 0,
    playing: false,
    speed: 1,
    raf: 0,
    lastFrame: 0,
    acc: 0,
    toastTimer: 0,
    loading: false,
    view: 'physics',
    libraryReturnView: 'physics',
    library: null,
    libraryById: null,
    libraryCategory: 'all',
    librarySearchQuery: '',
    librarySearchHits: null,
    librarySearchSeq: 0,
    librarySearchTimer: 0,
    currentChapter: null,
    currentChapterId: null,
    chapterSeq: 0,
  };

  const $ = (id) => document.getElementById(id);

  function esc(value) {
    return String(value ?? '').replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;',
    })[ch]);
  }

  function clamp(value, lo, hi) {
    if (!Number.isFinite(value)) return lo;
    return Math.min(hi, Math.max(lo, value));
  }

  function faultList(faults) {
    return faults ? String(faults).split('|').filter(Boolean) : [];
  }

  function faultMeta(code) {
    return FAULT_META[code] || {
      name: '未知故障',
      title: '触发未知保护',
      detail: '未识别的故障位。',
      kind: 'fault',
    };
  }

  function scenarioDisplayName(id) {
    const scenario = state.scenarios.find((item) => item.id === id);
    return scenario?.name || SCENARIO_LABELS[id] || id || '仿真';
  }

  function currentScenarioForBook() {
    if (state.run && state.run.scenario !== 'custom') return state.run.scenario;
    if (state.scenarioId) return state.scenarioId;
    return 'nominal';
  }

  // ---------- run state / playback ----------

  function setRunState(kind, text) {
    const el = $('run-state');
    el.className = `run-state is-${kind}`;
    $('run-state-text').textContent = text;
  }

  function updateRunState() {
    if (state.view === 'physics') {
      const phys = state.phys;
      if (!phys.frame) {
        setRunState('idle', '准备仿真');
        return;
      }
      const faults = phys.frame.faults || [];
      if (phys.playing) {
        setRunState('running', faults.length ? '保护动作' : '仿真运行中');
        return;
      }
      if (faults.length) {
        setRunState('error', `保护锁存 · ${phys.frame.bmsStateName || '故障保护'}`);
        return;
      }
      if (phys.frame.timeS > 0.001) {
        setRunState('paused', '已暂停');
        return;
      }
      setRunState('idle', '已就绪');
      return;
    }
    if (state.view === 'library') {
      setRunState('idle', '书本阅读');
      return;
    }
    if (state.view === 'learn') {
      setRunState('idle', '学习地图');
      return;
    }
    if (state.view === 'analog') {
      setRunState('idle', '模拟电路实验室');
      return;
    }
    if (state.loading) {
      setRunState('idle', '正在计算…');
      return;
    }
    if (!state.run) {
      setRunState('idle', '待运行');
      return;
    }
    if (state.playing) {
      setRunState('running', '回放中');
      return;
    }
    if (state.index >= state.run.steps.length - 1) {
      setRunState('done', '回放完成');
      return;
    }
    if (state.index > 0) {
      setRunState('paused', '已暂停');
      return;
    }
    setRunState('idle', '已就绪');
  }

  function updateTransport() {
    const hasRun = !!state.run && !state.loading;
    const steps = state.run?.steps || [];
    const last = Math.max(0, steps.length - 1);

    $('play-btn').disabled = !hasRun;
    $('reset-btn').disabled = !hasRun || state.index === 0;
    $('prev-btn').disabled = !hasRun || state.index === 0;
    $('next-btn').disabled = !hasRun || state.index >= last;
    $('timeline').disabled = !hasRun;
    $('timeline').max = String(last);
    $('timeline').value = String(clamp(state.index, 0, last));

    document.querySelectorAll('[data-export]').forEach((btn) => {
      btn.disabled = !hasRun;
    });

    if (!hasRun) {
      $('play-icon').textContent = '▶';
      $('play-label').textContent = '运行仿真';
      if (!state.run) {
        $('tick-label').textContent = '第 0 / 0 拍';
        $('time-label').textContent = 't = 0.00 s';
      }
      return;
    }

    if (state.playing) {
      $('play-icon').textContent = '⏸';
      $('play-label').textContent = '暂停回放';
    } else if (state.index >= last && last > 0) {
      $('play-icon').textContent = '↻';
      $('play-label').textContent = '重新运行';
    } else if (state.index > 0) {
      $('play-icon').textContent = '▶';
      $('play-label').textContent = '继续回放';
    } else {
      $('play-icon').textContent = '▶';
      $('play-label').textContent = '运行仿真';
    }
  }

  function stopClock() {
    cancelAnimationFrame(state.raf);
    state.raf = 0;
    state.playing = false;
    state.lastFrame = 0;
    state.acc = 0;
  }

  function pause() {
    stopClock();
    updateTransport();
    updateRunState();
  }

  function seek(index) {
    if (!state.run) return;
    const last = state.run.steps.length - 1;
    state.index = clamp(Math.round(index), 0, last);
    renderCurrent();
  }

  function startPlaying() {
    if (!state.run || state.loading) return;
    const last = state.run.steps.length - 1;
    if (state.index >= last && last > 0) {
      state.index = 0;
      renderCurrent();
    }
    stopClock();
    state.playing = true;
    updateTransport();
    updateRunState();
    state.raf = requestAnimationFrame(playFrame);
  }

  function togglePlay() {
    if (state.playing) pause();
    else startPlaying();
  }

  function playFrame(now) {
    if (!state.playing || !state.run) return;
    if (!state.lastFrame) state.lastFrame = now;
    const delta = Math.min(140, Math.max(0, now - state.lastFrame));
    state.lastFrame = now;
    state.acc += delta;

    const delay = BASE_TICK_MS / state.speed;
    const last = state.run.steps.length - 1;
    let changed = false;
    while (state.acc >= delay) {
      state.acc -= delay;
      if (state.index < last) {
        state.index += 1;
        changed = true;
      } else {
        break;
      }
    }
    if (changed) renderCurrent();
    if (state.index >= last) {
      pause();
      return;
    }
    state.raf = requestAnimationFrame(playFrame);
  }

  function setLoading(value) {
    state.loading = value;
    if (value) {
      stopClock();
    }
    updateTransport();
    updateRunState();
  }

  // ---------- data loading ----------

  async function loadScenario(id, autoplay = true) {
    if (!invoke || state.loading) return;
    setLoading(true);
    try {
      const run = await invoke('run_scenario', { scenario: id });
      state.loading = false;
      state.scenarioId = id;
      state.customName = null;
      hideFatal();
      updateOpenCard();
      markActiveScenario();
      setRun(run, autoplay);
    } catch (error) {
      setLoading(false);
      showFatal('无法运行仿真', String(error));
      showToast(`运行仿真失败：${error}`, 'error', 5200);
    }
  }

  async function openFile(file) {
    if (!invoke || !file || state.loading) return;
    setLoading(true);
    try {
      const raw = await file.text();
      const run = await invoke('replay_input', { raw_json: raw, file_name: file.name });
      state.loading = false;
      state.scenarioId = null;
      state.customName = run.inputSource?.name || file.name;
      hideFatal();
      updateOpenCard();
      markActiveScenario();
      setRun(run, true);
      showToast(`已载入 ${state.customName}，开始回放。`);
    } catch (error) {
      setLoading(false);
      showFatal(`无法载入 ${file.name}`, String(error));
      showToast(`输入文件被拒绝：${error}`, 'error', 5600);
    }
  }

  function setRun(run, autoplay) {
    stopClock();
    state.run = run;
    state.scenarioId = run.scenario === 'custom' ? null : run.scenario;
    if (run.scenario === 'custom') {
      state.customName = run.inputSource?.name || state.customName || 'input.json';
    }
    state.index = 0;
    state.events = buildEvents(run);
    renderRunStatic();
    renderCurrent();
    if (autoplay) startPlaying();
    else {
      updateTransport();
      updateRunState();
    }
  }

  // ---------- sidebar / static run rendering ----------

  function renderScenarioList() {
    const list = $('scenario-list');
    if (!state.scenarios.length) {
      list.innerHTML = '<div class="scenario-placeholder">没有可用场景</div>';
      return;
    }
    list.innerHTML = state.scenarios.map((scenario, i) => {
      const active = scenario.id === state.scenarioId && !state.customName;
      return `
        <button type="button" class="scenario-item${active ? ' active' : ''}" data-id="${esc(scenario.id)}" role="listitem" title="${esc(scenario.description)} 预期：${esc(scenario.expectation)}">
          <span class="scenario-num">${String(i + 1).padStart(2, '0')}</span>
          <span class="scenario-body">
            <span class="scenario-top">
              <span class="scenario-name">${esc(scenario.name)}</span>
              <span class="scenario-badge tone-${esc(scenario.tone)}">${esc(scenario.tag)}</span>
            </span>
            <span class="scenario-desc">${esc(scenario.description)}</span>
            <span class="scenario-meta">${scenario.tickCount} 拍 · ${Number(scenario.durationS).toFixed(2)} s · ${scenario.config.capacity_ah} Ah / ${scenario.config.period_s} s</span>
          </span>
        </button>`;
    }).join('');
  }

  function markActiveScenario() {
    document.querySelectorAll('#scenario-list .scenario-item').forEach((btn) => {
      const active = !state.customName && btn.dataset.id === state.scenarioId;
      btn.classList.toggle('active', active);
    });
  }

  function updateOpenCard() {
    const card = $('open-side-btn');
    const loaded = !!state.customName;
    card.classList.toggle('is-loaded', loaded);
    $('open-card-title').textContent = loaded ? `已载入：${state.customName}` : '打开 input.json';
    $('open-card-sub').textContent = loaded ? '点击可载入另一份输入文件' : '载入并回放自定义输入文件';
  }

  function renderRunStatic() {
    const run = state.run;
    if (!run) return;
    const scenarioIndex = state.scenarios.findIndex((item) => item.id === run.scenario);
    const num = scenarioIndex >= 0 ? String(scenarioIndex + 1).padStart(2, '0') : 'CUSTOM';
    $('hero-eyebrow').textContent = run.scenario === 'custom'
      ? `自己打开的文件 · ${run.inputSource?.name || 'input.json'}`
      : `场景 ${num} / ${state.scenarios.length || 7} · ${run.scenarioName}`;
    $('hero-title').textContent = run.scenarioName;
    $('hero-desc').textContent = run.scenarioSummary;

    const tagClass = run.tone === 'ok' ? 'accent' : run.tone === 'danger' ? 'danger' : run.tone === 'warn' ? 'warn' : '';
    $('hero-tags').innerHTML = `
      <span class="tag"><b>${run.config.capacity_ah} Ah</b> 容量</span>
      <span class="tag">每 <b>${run.config.period_s} s</b> 测一次</span>
      <span class="tag"><b>${run.summary.tickCount}</b> 拍 · 共 ${run.summary.durationS.toFixed(2)} s</span>
      <span class="tag ${tagClass}" title="${esc(run.scenarioExpectation)}">接下来：${esc(run.scenarioExpectation)}</span>
    `;

    const maxCells = Math.max(1, ...run.steps.map((step) => step.input.cells_v.length));
    const legendCount = Math.min(maxCells, 6);
    let legend = '';
    for (let i = 0; i < legendCount; i += 1) {
      legend += `<span><i style="--dot: var(--c${i + 1})"></i>电芯 ${i + 1}</span>`;
    }
    if (maxCells > 6) legend += `<span>+${maxCells - 6} 节</span>`;
    $('voltage-legend').innerHTML = legend;

    renderReport(run);
  }

  function renderReport(run) {
    const s = run.summary;
    const source = run.inputSource?.kind === 'builtin'
      ? `内置场景 · ${run.scenarioName}`
      : `打开的文件 · ${run.inputSource?.name || 'input.json'}`;
    const firstOff = s.firstOffS != null
      ? `${s.firstOffS.toFixed(2)} 秒（第 ${s.firstOffTick} 拍）`
      : '全程没有断开';
    const firstFault = s.firstFaultS != null
      ? `${s.firstFaultS.toFixed(2)} 秒（第 ${s.firstFaultTick} 拍）`
      : '全程没有触发';
    const faultKinds = s.faultKinds.length ? s.faultKinds.join(' / ') : '无';
    const soc = `${(s.finalSoc * 100).toFixed(4)}%${s.finalSocValid ? '' : '（已暂停更新）'}`;
    const items = [
      { label: '场景来源', value: source, cls: '' },
      { label: '计算方式', value: 'Rust 引擎 · virtual-4S-v1', cls: 'mono' },
      { label: '参数', value: `${run.config.capacity_ah} Ah · 每 ${run.config.period_s} 秒一拍`, cls: 'mono' },
      { label: '时长', value: `${s.tickCount} 拍 · 共 ${s.durationS.toFixed(2)} 秒`, cls: '' },
      { label: '第一次断开开关', value: firstOff, cls: s.firstOffS != null ? 'danger' : 'ok' },
      { label: '第一次触发保护', value: firstFault, cls: s.firstFaultS != null ? 'danger' : 'ok' },
      { label: '有保护动作的拍数', value: `${s.faultTicks} 拍 · ${faultKinds}`, cls: '' },
      { label: '最后剩余电量', value: soc, cls: s.finalSocValid ? '' : 'danger' },
      { label: '电芯电压范围', value: s.minCellV != null ? `${s.minCellV.toFixed(3)} – ${s.maxCellV.toFixed(3)} V` : '没有有效读数', cls: 'mono' },
      { label: '总电压范围', value: s.minPackV != null ? `${s.minPackV.toFixed(2)} – ${s.maxPackV.toFixed(2)} V` : '没有有效总压', cls: 'mono' },
      { label: '输入文件指纹 SHA-256', value: `${run.inputSha256.slice(0, 16)}…`, cls: 'mono', title: run.inputSha256 },
      { label: '真实电池验证', value: '没有 · 只在电脑里算', cls: 'danger' },
    ];
    $('report-grid').innerHTML = items.map((item) => `
      <div class="report-item"${item.title ? ` title="${esc(item.title)}"` : ''}>
        <div class="report-label">${esc(item.label)}</div>
        <div class="report-value ${item.cls}">${esc(item.value)}</div>
      </div>`).join('');
  }

  // ---------- current tick rendering ----------

  function lowStreakStart(steps, index) {
    let start = index;
    while (start > 0) {
      const cells = steps[start - 1].input.cells_v;
      if (!cells.some((value) => Number.isFinite(value) && value <= 3.0)) break;
      start -= 1;
    }
    return start;
  }

  function nextStoryEvent(index) {
    const next = state.events.find((ev) => ev.index > index);
    if (next) return `${next.time.toFixed(2)} 秒：${next.title}`;
    if (state.run?.scenario === 'nominal') return '后面没有安排故障，会一直保持正常到结束。';
    if (state.run?.steps[index]?.output.command_on) return '后面没有更多事件；继续播放看结果。';
    return '后面不会自动恢复；重新运行可以再看一遍。';
  }

  function renderStory(step) {
    const card = $('story-card');
    const run = state.run;
    if (!card || !run) return;
    const steps = run.steps;
    const idx = state.index;
    const out = step.output;
    const inp = step.input;
    const prevStep = idx > 0 ? steps[idx - 1] : null;
    const faults = faultList(out.faults);
    const prevFaults = prevStep ? faultList(prevStep.output.faults) : [];
    const newFaults = faults.filter((code) => !prevFaults.includes(code));
    const has = (code) => faults.includes(code);
    const isNew = (code) => newFaults.includes(code);

    const cells = inp.cells_v;
    let minIdx = -1;
    let minVal = Infinity;
    let maxVal = -Infinity;
    cells.forEach((value, cellIndex) => {
      if (Number.isFinite(value) && value < minVal) {
        minVal = value;
        minIdx = cellIndex;
      }
      if (Number.isFinite(value) && value > maxVal) maxVal = value;
    });
    const countOk = cells.length === 4;
    const finiteCells = Number.isFinite(minVal) && Number.isFinite(maxVal);
    const lowCell = finiteCells && minVal <= 3.0;
    const highCell = finiteCells && maxVal >= 4.2;
    const cellName = minIdx >= 0 ? `${minIdx + 1} 号电芯` : '电芯';
    const now = inp.now_s;
    const current = inp.current_a;
    const socPct = clamp(out.soc * 100, 0, 100);
    const prevMin = prevStep?.output.min_v;
    const recoveredFromLow = !!prevStep
      && prevMin != null
      && prevMin <= 3.0
      && finiteCells
      && minVal > 3.0
      && !has('UV')
      && out.command_on;

    let tone = 'ok';
    let badge = '运行正常';
    let headline = '';
    let reason = '';

    if (has('ACTUATOR_STUCK')) {
      tone = 'danger';
      if (isNew('ACTUATOR_STUCK')) {
        badge = '开关粘住了';
        headline = '开关已经下令断开，但反馈还显示接通，判定开关粘住了。';
        reason = '规则：开关命令断开满 0.20 秒后，反馈仍闭合就判为开关粘连；故障会锁存，不会自动恢复。';
      } else {
        badge = '粘连未解除';
        headline = '开关粘连故障还在：命令要求断开，但反馈仍显示接通。';
        reason = '保护一旦锁存就不会自动恢复；重新运行这次仿真可以重来。';
      }
    } else if (has('UV')) {
      tone = 'danger';
      if (isNew('UV')) {
        badge = '欠压保护动作';
        headline = `${cellName}只有 ${minVal.toFixed(3)} V，连续 0.20 秒低于 3.00 V 安全线 → 触发欠压保护，开关断开。`;
        reason = '规则：最低电芯不高于 3.00 V，并且连续保持 0.20 秒才动作；动作后故障锁存，不会自动恢复。';
      } else {
        badge = '欠压保护已锁存';
        headline = `保护还在：${cellName} ${minVal.toFixed(3)} V 仍低于 3.00 V 安全线，开关保持断开。`;
        reason = '故障已经锁存，即使电压回升也不会自动接通；重新运行可以再看一遍完整过程。';
      }
    } else if (has('OV')) {
      tone = 'danger';
      badge = isNew('OV') ? '过压保护动作' : '过压保护已锁存';
      headline = `${cellName}电压达到 ${maxVal.toFixed(3)} V，超过 4.20 V 过压线，保护已动作。`;
      reason = '规则：任一电芯达到 4.20 V 就触发过压保护并锁存。';
    } else if (has('TEMP')) {
      tone = 'danger';
      badge = isNew('TEMP') ? '温度保护动作' : '温度保护已锁存';
      headline = `电芯温度 ${inp.temp_c.toFixed(1)} °C，超出 0–45 °C 允许范围，保护已动作。`;
      reason = '规则：温度低于 0 °C 或高于 45 °C 时触发温度保护。';
    } else if (has('SAMPLE_GAP')) {
      tone = 'warn';
      badge = '采样断档';
      headline = '相邻两拍间隔太长，中间流了多少电算不出来，电量暂停更新。';
      reason = '规则：两拍时间差超过采样周期的 1.5 倍，就不再硬算电量。';
    } else if (has('COMM_TIMEOUT')) {
      tone = 'warn';
      if (isNew('COMM_TIMEOUT')) {
        badge = '远程指令过期';
        const age = now - inp.remote_received_s;
        headline = `远程指令已经 ${age.toFixed(2)} 秒没更新（最多允许 0.30 秒）→ 控制器不再接受远程操作，开关断开。`;
        reason = '规则：最近一次远程指令超过 0.30 秒没更新，就判为通信超时；为了安全，开关必须断开。';
      } else {
        badge = '通信超时未解除';
        headline = '远程指令还是过期的，控制器保持断开，不接受远程接通。';
        reason = '故障已经锁存；即使远程指令恢复新鲜，也不会自动接通。';
      }
    } else if (has('SAMPLE_INVALID')) {
      tone = 'warn';
      badge = '读数无效';
      const staleTimestamp = !!prevStep && inp.sampled_s <= prevStep.input.sampled_s;
      const tooOld = !Number.isFinite(inp.sampled_s) || now - inp.sampled_s > 0.5 + 1e-9 || inp.sampled_s > now;
      if (isNew('SAMPLE_INVALID')) {
        if (!countOk) {
          headline = `读到 ${cells.length} 节电芯（应该是 4 节）→ 读数不完整，判为无效；开关断开，电量停止更新。`;
          reason = '规则：必须完整读到 4 节电芯、每节都在 0–5 V 之间，才算有效读数。';
        } else if (staleTimestamp) {
          headline = `读数时间戳没有向前走（停在 ${inp.sampled_s.toFixed(2)} 秒）→ 这是旧读数，不算新数据；开关断开，电量停止更新。`;
          reason = '规则：每拍读数的时间戳都必须比上一拍更大；即使数值看起来正常，重复的旧读数也不能用。';
        } else if (tooOld) {
          headline = `读数已经 ${(now - inp.sampled_s).toFixed(2)} 秒没更新（最多允许 0.50 秒）→ 判为过期读数，开关断开。`;
          reason = '规则：读数距离当前时间不能超过 0.50 秒；过期数据不能证明电池现在安全。';
        } else {
          headline = '读数不完整或数值超出允许范围 → 判为无效，开关断开，电量停止更新。';
          reason = '规则：必须完整读到 4 节电芯，且每节在 0–5 V 之间。';
        }
      } else {
        badge = '读数无效未解除';
        headline = '读数无效故障还在：控制器不再相信新读数，开关保持断开。';
        reason = '故障已经锁存，不会自动恢复；重新运行可以重来。';
      }
    } else if (!out.command_on) {
      tone = 'warn';
      badge = '开关断开';
      headline = inp.remote_requested
        ? '当前条件不满足接通要求，开关保持断开。'
        : '远程没有发出接通请求，开关保持断开。';
      reason = '要接通，需要读数新鲜、电压合格、远程指令新鲜、没有保护动作，并且远程明确请求接通。';
    } else if (recoveredFromLow) {
      tone = 'ok';
      badge = '恢复正常';
      headline = `${cellName}电压回到 ${minVal.toFixed(3)} V，刚才的低压只持续了一小会儿，计时清零，开关没有断开。`;
      reason = '规则：还没触发保护时，只要电压回到 3.00 V 以上，连续低压计时就清零；不足 0.20 秒不会动作。';
    } else if (lowCell) {
      tone = 'warn';
      badge = '正在观察';
      const startTime = steps[lowStreakStart(steps, idx)].input.now_s;
      const elapsed = Math.max(0, now - startTime);
      headline = `${cellName}只有 ${minVal.toFixed(3)} V，低于 3.00 V 安全线；已经连续低了 ${elapsed.toFixed(2)} 秒，还没到 0.20 秒动作时间。`;
      reason = '规则：电压要连续 0.20 秒低于 3.00 V 才会触发欠压保护；如果下一拍回升，计时会清零。';
    } else if (highCell) {
      tone = 'danger';
      badge = '过压预警';
      headline = `${cellName}电压达到 ${maxVal.toFixed(3)} V，碰到 4.20 V 过压线，保护即将动作。`;
      reason = '规则：任一电芯达到 4.20 V 立即触发过压保护。';
    } else {
      tone = 'ok';
      badge = '运行正常';
      if (current > 0) {
        headline = '电池组正在稳定放电：开关接通，4 节电芯都在安全范围，电量慢慢下降。';
      } else if (current < 0) {
        headline = '电池组正在充电：开关接通，4 节电芯都在安全范围，电量慢慢上升。';
      } else {
        headline = '电池组现在静置：开关接通，没有电流，电量保持不变。';
      }
      reason = '控制器的自动检查全部通过：读数新鲜、电压在 3.00–4.20 V 之间、远程指令新鲜、没有保护动作，所以开关保持接通。';
    }

    if (!faults.length && out.command_on && !lowCell && !highCell && !recoveredFromLow) {
      // Keep a compact reminder of the safety line in the normal state.
      reason = '控制器的自动检查全部通过：读数新鲜、电压在 3.00–4.20 V 之间、远程指令新鲜、没有保护动作，所以开关保持接通。';
    }

    const voltageOk = countOk && finiteCells && !lowCell && !highCell && !has('UV') && !has('OV');
    const checks = [
      { ok: out.sample_valid, text: out.sample_valid ? '读数新鲜' : '读数无效' },
      { ok: voltageOk, text: voltageOk ? '电压合格' : '电压越线' },
      { ok: out.remote_fresh, text: out.remote_fresh ? '远程指令新鲜' : '远程指令过期' },
      { ok: faults.length === 0, text: faults.length === 0 ? '没有保护动作' : '保护已触发' },
    ];

    let chargeText;
    if (!out.soc_valid) chargeText = `电量 ${socPct.toFixed(3)}% · 暂停更新`;
    else if (current > 0) chargeText = `电量 ${socPct.toFixed(3)}% · 慢慢下降`;
    else if (current < 0) chargeText = `电量 ${socPct.toFixed(3)}% · 慢慢上升`;
    else chargeText = `电量 ${socPct.toFixed(3)}% · 保持不变`;

    const bookScenario = run.scenario === 'custom' ? currentScenarioForBook() : run.scenario;
    card.className = `panel story-panel tone-${tone}`;
    card.innerHTML = `
      <div class="story-top">
        <span class="story-badge">${esc(badge)}</span>
        <span class="story-time">第 ${idx + 1} / ${steps.length} 拍 · t = ${now.toFixed(2)} s</span>
      </div>
      <h2 class="story-headline">${esc(headline)}</h2>
      <p class="story-reason">${esc(reason)}</p>
      <div class="story-checks">
        ${checks.map((item) => `<span class="check ${item.ok ? 'ok' : 'bad'}"><b>${item.ok ? '✓' : '✗'}</b>${esc(item.text)}</span>`).join('')}
        <span class="check decision ${out.command_on ? 'ok' : 'bad'}">→ 开关${out.command_on ? '接通' : '断开'}</span>
      </div>
      <div class="story-foot">
        <div class="story-next">
          <div class="story-next-label">接下来</div>
          <div class="story-next-text">${esc(nextStoryEvent(idx))}</div>
        </div>
        <div class="story-side">
          <div class="story-charge">${esc(chargeText)}</div>
          <button class="story-book-btn" type="button" data-open-book="${esc(bookScenario)}">去书里看相关章节 →</button>
        </div>
      </div>`;
  }

  function renderCurrent() {
    const run = state.run;
    if (!run) return;
    const steps = run.steps;
    const idx = clamp(state.index, 0, steps.length - 1);
    state.index = idx;
    const step = steps[idx];

    $('tick-label').textContent = `第 ${idx + 1} / ${steps.length} 拍`;
    $('time-label').textContent = `t = ${step.input.now_s.toFixed(2)} s`;
    $('tick-chip').textContent = `#${String(idx + 1).padStart(2, '0')} · ${step.input.now_s.toFixed(2)} s`;

    renderStory(step);
    renderKpis(step);
    renderCells(step);
    renderVoltageChart();
    renderSocChart();
    renderInspector(step);
    renderEvents();
    updateTransport();
    updateRunState();
  }

  function renderKpis(step) {
    const out = step.output;
    const inp = step.input;
    const cells = inp.cells_v;
    const socPct = clamp(out.soc * 100, 0, 100);
    const pack = out.pack_v;
    const minV = out.min_v;
    const uv = minV != null && minV <= 3.0;
    const tempBad = inp.temp_c < 0 || inp.temp_c > 45;
    const current = inp.current_a;

    const cards = [
      {
        label: '开关状态',
        code: 'command_on',
        value: out.command_on ? '已接通' : '已断开',
        tone: out.command_on ? 'ok' : 'danger',
        sub: out.command_on
          ? `反馈已闭合 · 远程指令${out.remote_fresh ? '新鲜' : '过期'}`
          : `反馈${out.feedback_closed ? '还闭合' : '已断开'} · 远程指令${out.remote_fresh ? '新鲜' : '过期'}`,
      },
      {
        label: '剩余电量 SOC',
        code: 'soc',
        value: `${socPct.toFixed(3)}<small>%</small>`,
        tone: out.soc_valid ? 'neutral' : 'warn',
        sub: out.soc_valid
          ? current > 0
            ? '正在放电，电量慢慢下降'
            : current < 0
              ? '正在充电，电量慢慢上升'
              : '没有电流，电量不变'
          : '读数无效，电量暂停更新',
        bar: socPct,
      },
      {
        label: '电池组总电压',
        code: 'pack_v',
        value: pack != null ? `${pack.toFixed(2)}<small>V</small>` : '—',
        tone: pack == null ? 'danger' : 'neutral',
        sub: pack != null && minV != null ? `${cells.length} 节电压加起来 · 最低 ${minV.toFixed(3)} V` : '电芯读数不完整，无法加总',
      },
      {
        label: '最低一节电芯',
        code: 'min_v',
        value: minV != null ? `${minV.toFixed(3)}<small>V</small>` : '—',
        tone: minV == null ? 'danger' : uv ? 'danger' : 'neutral',
        sub: uv ? '已经低于 3.000 V 安全线' : '安全线：不能低于 3.000 V',
      },
      {
        label: '放电电流（正为放）',
        code: 'current_a',
        value: `${current > 0 ? '+' : ''}${current.toFixed(2)}<small>A</small>`,
        tone: 'neutral',
        sub: current > 0 ? '正在放电' : current < 0 ? '正在充电' : '静置 · 没有电流',
      },
      {
        label: '电芯温度',
        code: 'temp_c',
        value: `${inp.temp_c.toFixed(1)}<small>°C</small>`,
        tone: tempBad ? 'danger' : 'neutral',
        sub: tempBad ? '超出 0–45 °C 安全范围' : '安全范围 0–45 °C',
      },
    ];

    $('kpi-grid').innerHTML = cards.map((card) => `
      <div class="kpi ${card.tone}">
        <div class="kpi-top">
          <span class="kpi-label">${card.label}</span>
          <span class="kpi-code">${card.code}</span>
        </div>
        <div class="kpi-value">${card.value}</div>
        <div class="kpi-sub">${card.sub}</div>
        ${card.bar != null ? `<div class="kpi-bar"><span style="width:${card.bar.toFixed(2)}%"></span></div>` : ''}
      </div>`).join('');
  }

  function renderCells(step) {
    const out = step.output;
    const cells = step.input.cells_v;
    const grid = $('cells-grid');
    $('cell-count-label').textContent = `当前 ${cells.length} 节${cells.length === 4 ? '' : ' · 应该是 4 节'}`;
    if (!cells.length) {
      grid.innerHTML = '<div class="cells-empty">这一拍没有电芯电压读数（读数无效）。</div>';
      return;
    }

    const finiteValues = cells.filter((value) => Number.isFinite(value));
    const minV = finiteValues.length ? Math.min(...finiteValues) : null;
    const maxV = finiteValues.length ? Math.max(...finiteValues) : null;
    const minIdx = minV != null ? cells.findIndex((value) => value === minV) : -1;
    const maxIdx = maxV != null ? cells.findIndex((value) => value === maxV) : -1;
    const countOk = cells.length === 4;

    grid.innerHTML = cells.map((value, index) => {
      const finite = Number.isFinite(value);
      const low = finite && value <= 3.0;
      const high = finite && value >= 4.2;
      const rangeBad = !finite || value < 0 || value > 5;
      const danger = low || high || rangeBad;
      const warn = !danger && (!countOk || !out.sample_valid);
      const pct = finite ? clamp(((value - 2.8) / (4.2 - 2.8)) * 100, 0, 100) : 0;

      const tags = [];
      if (low) tags.push('<span class="cell-tag danger">低于安全线</span>');
      if (high) tags.push('<span class="cell-tag danger">高于安全线</span>');
      if (rangeBad && !low && !high) tags.push('<span class="cell-tag danger">读数越界</span>');
      if (!countOk) tags.push('<span class="cell-tag warn">节数不对</span>');
      if (!out.sample_valid && !danger && countOk) tags.push('<span class="cell-tag warn">读数无效</span>');
      if (index === minIdx) tags.push('<span class="cell-tag min">最低</span>');
      if (index === maxIdx && maxIdx !== minIdx) tags.push('<span class="cell-tag max">最高</span>');

      const classes = ['cell-card'];
      if (danger) classes.push('is-danger');
      else if (warn) classes.push('is-warn');
      if (index === minIdx && !danger) classes.push('is-min');
      if (rangeBad || !countOk) classes.push('is-invalid');

      const voltageClass = danger ? 'danger' : warn ? 'warn' : '';
      return `
        <div class="${classes.join(' ')}">
          <div class="cell-head">
            <span class="cell-name">电芯 ${index + 1}</span>
            <span class="cell-tags">${tags.join('')}</span>
          </div>
          <div class="cell-voltage ${voltageClass}">${finite ? value.toFixed(3) : '—'}<span>V</span></div>
          <div class="cell-track">
            <div class="cell-fill" style="width:${pct.toFixed(1)}%"></div>
            <div class="cell-marker uv" style="left:14.3%" title="欠压阈值 3.00 V"></div>
            <div class="cell-marker ov" style="left:100%" title="过压阈值 4.20 V"></div>
          </div>
          <div class="cell-scale"><span>2.80</span><span>3.00</span><span>4.20 V</span></div>
        </div>`;
    }).join('');
  }

  // ---------- chart helpers ----------

  function linearScale(d0, d1, r0, r1) {
    if (d1 === d0) return () => (r0 + r1) / 2;
    return (value) => r0 + ((value - d0) / (d1 - d0)) * (r1 - r0);
  }

  function niceDomain(min, max, targetTicks = 4) {
    if (!Number.isFinite(min) || !Number.isFinite(max)) return null;
    let lo = min;
    let hi = max;
    if (lo === hi) {
      const pad = Math.max(Math.abs(lo) * 0.015, 0.02);
      lo -= pad;
      hi += pad;
    }
    const rawStep = (hi - lo) / targetTicks;
    const magnitude = Math.pow(10, Math.floor(Math.log10(rawStep)));
    const normalized = rawStep / magnitude;
    const factor = normalized <= 1 ? 1 : normalized <= 2 ? 2 : normalized <= 5 ? 5 : 10;
    const step = factor * magnitude;
    const niceLo = Math.floor(lo / step) * step;
    const niceHi = Math.ceil(hi / step) * step;
    const ticks = [];
    const count = Math.round((niceHi - niceLo) / step);
    for (let i = 0; i <= count; i += 1) {
      ticks.push(Number((niceLo + i * step).toFixed(10)));
    }
    return { lo: niceLo, hi: niceHi, ticks, step };
  }

  function formatTickValue(value, step) {
    if (step >= 1) return value.toFixed(0);
    if (step >= 0.1) return value.toFixed(1);
    if (step >= 0.01) return value.toFixed(2);
    if (step >= 0.001) return value.toFixed(3);
    return value.toFixed(4);
  }

  function timeDecimals(span) {
    if (span >= 0.5) return 2;
    if (span >= 0.05) return 3;
    return 4;
  }

  function renderTimeAxis(svg, t0, t1, tx, plotW, topY, bottomY, labelY) {
    const L = CHART.L;
    if (t1 <= t0) {
      const x = L + plotW / 2;
      svg.push(`<line class="grid-line" x1="${x.toFixed(1)}" y1="${topY}" x2="${x.toFixed(1)}" y2="${bottomY}"/>`);
      svg.push(`<text class="axis-label" x="${x.toFixed(1)}" y="${labelY}" text-anchor="middle">${t0.toFixed(3)} s</text>`);
      return;
    }
    const decimals = timeDecimals(t1 - t0);
    const count = 5;
    for (let i = 0; i < count; i += 1) {
      const t = t0 + ((t1 - t0) * i) / (count - 1);
      const x = tx(t);
      const anchor = i === 0 ? 'start' : i === count - 1 ? 'end' : 'middle';
      svg.push(`<line class="grid-line" x1="${x.toFixed(1)}" y1="${topY}" x2="${x.toFixed(1)}" y2="${bottomY}"/>`);
      svg.push(`<text class="axis-label" x="${x.toFixed(1)}" y="${labelY}" text-anchor="${anchor}">${t.toFixed(decimals)} s</text>`);
    }
  }

  function bindChartClick(container) {
    const svg = container.querySelector('svg');
    if (!svg) return;
    svg.addEventListener('click', (event) => {
      if (!state.run) return;
      const steps = state.run.steps;
      const rect = svg.getBoundingClientRect();
      if (!rect.width) return;
      const localX = ((event.clientX - rect.left) / rect.width) * CHART.W;
      const plotW = CHART.W - CHART.L - CHART.R;
      const t0 = steps[0].input.now_s;
      const t1 = steps[steps.length - 1].input.now_s;
      let target = 0;
      if (t1 > t0 && steps.length > 1) {
        const frac = clamp((localX - CHART.L) / plotW, 0, 1);
        const targetT = t0 + frac * (t1 - t0);
        let bestDiff = Infinity;
        steps.forEach((step, index) => {
          const diff = Math.abs(step.input.now_s - targetT);
          if (diff < bestDiff) {
            bestDiff = diff;
            target = index;
          }
        });
      }
      pause();
      seek(target);
    });
  }

  function renderVoltageChart() {
    const container = $('voltage-chart');
    const run = state.run;
    if (!run) {
      container.innerHTML = '<div class="chart-empty">等待仿真运行</div>';
      return;
    }
    const steps = run.steps;
    const idx = state.index;
    const values = [];
    steps.forEach((step) => {
      step.input.cells_v.forEach((value) => {
        if (Number.isFinite(value)) values.push(value);
      });
    });
    if (!values.length) {
      container.innerHTML = '<div class="chart-empty">当前回放没有可绘制的单体电压</div>';
      return;
    }

    const rawMin = Math.min(...values);
    const rawMax = Math.max(...values);
    const pad = Math.max(0.03, (rawMax - rawMin) * 0.18);
    let domain = niceDomain(rawMin - pad, rawMax + pad, 4);
    // Keep the relevant protection threshold visible when the data is near it.
    if (rawMin <= 3.12 && domain.lo > 3.0) {
      domain = niceDomain(Math.min(domain.lo, 2.9), domain.hi, 5);
    }
    if (rawMax >= 4.08 && domain.hi < 4.2) {
      domain = niceDomain(domain.lo, Math.max(domain.hi, 4.3), 5);
    }

    const { W, H, L, R, T, B } = CHART;
    const plotW = W - L - R;
    const plotH = H - T - B;
    const t0 = steps[0].input.now_s;
    const t1 = steps[steps.length - 1].input.now_s;
    const tx = t1 > t0 ? linearScale(t0, t1, L, L + plotW) : () => L + plotW / 2;
    const ty = linearScale(domain.lo, domain.hi, T + plotH, T);
    const maxCells = Math.max(...steps.map((step) => step.input.cells_v.length));

    const svg = [];
    svg.push(`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="单体电压轨迹图" data-chart="voltage">`);

    domain.ticks.forEach((value) => {
      const y = ty(value);
      svg.push(`<line class="grid-line" x1="${L}" y1="${y.toFixed(1)}" x2="${L + plotW}" y2="${y.toFixed(1)}"/>`);
      svg.push(`<text class="axis-label" x="${L - 8}" y="${(y + 3.5).toFixed(1)}" text-anchor="end">${formatTickValue(value, domain.step)}</text>`);
    });
    renderTimeAxis(svg, t0, t1, tx, plotW, T, T + plotH, T + plotH + 18);

    svg.push(`<line class="axis-line" x1="${L}" y1="${T}" x2="${L}" y2="${T + plotH}"/>`);
    svg.push(`<line class="axis-line" x1="${L}" y1="${T + plotH}" x2="${L + plotW}" y2="${T + plotH}"/>`);
    svg.push(`<text class="axis-title" x="${L}" y="${T - 6}" text-anchor="start">电芯电压 / V</text>`);

    [
      { value: 3.0, cls: 'uv', label: '欠压线 3.00 V' },
      { value: 4.2, cls: 'ov', label: '过压线 4.20 V' },
    ].forEach(({ value, cls, label }) => {
      if (value >= domain.lo && value <= domain.hi) {
        const y = ty(value);
        svg.push(`<line class="threshold-line ${cls}" x1="${L}" y1="${y.toFixed(1)}" x2="${L + plotW}" y2="${y.toFixed(1)}"/>`);
        svg.push(`<text class="threshold-label ${cls}" x="${L + plotW - 2}" y="${(y - 4).toFixed(1)}" text-anchor="end">${label}</text>`);
      }
    });

    if (run.firstOffS != null && run.firstOffS >= t0 && run.firstOffS <= t1) {
      const x = tx(run.firstOffS);
      svg.push(`<line class="off-marker" x1="${x.toFixed(1)}" y1="${T}" x2="${x.toFixed(1)}" y2="${T + plotH}"/>`);
      svg.push(`<text class="off-label" x="${(x + 4).toFixed(1)}" y="${T + 11}">开关断开</text>`);
    }

    for (let cell = 0; cell < maxCells; cell += 1) {
      let d = '';
      let started = false;
      steps.forEach((step) => {
        const value = step.input.cells_v[cell];
        if (Number.isFinite(value)) {
          const x = tx(step.input.now_s);
          const y = ty(value);
          d += `${started ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)} `;
          started = true;
        } else {
          started = false;
        }
      });
      if (d) {
        svg.push(`<path class="chart-line c${(cell % 6) + 1}" d="${d.trim()}"/>`);
      }
    }

    steps[idx].input.cells_v.forEach((value, cell) => {
      if (!Number.isFinite(value)) return;
      const x = tx(steps[idx].input.now_s);
      const y = ty(value);
      svg.push(`<circle class="point-dot c${(cell % 6) + 1}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="3.3"/>`);
    });

    const currentX = tx(steps[idx].input.now_s);
    svg.push(`<line class="playhead" x1="${currentX.toFixed(1)}" y1="${T}" x2="${currentX.toFixed(1)}" y2="${T + plotH}"/>`);
    svg.push(`<circle class="playhead-dot" cx="${currentX.toFixed(1)}" cy="${T + plotH}" r="4"/>`);
    svg.push('</svg>');
    container.innerHTML = svg.join('');
    bindChartClick(container);
  }

  function renderSocChart() {
    const container = $('soc-chart');
    const run = state.run;
    if (!run) {
      container.innerHTML = '<div class="chart-empty">等待仿真运行</div>';
      return;
    }
    const steps = run.steps;
    const idx = state.index;
    const { W, H, L, R } = CHART;
    const plotW = W - L - R;
    const t0 = steps[0].input.now_s;
    const t1 = steps[steps.length - 1].input.now_s;
    const tx = t1 > t0 ? linearScale(t0, t1, L, L + plotW) : () => L + plotW / 2;

    const socTop = 20;
    const socBottom = 156;
    const laneOnY = 170;
    const laneFaultY = 190;
    const laneH = 12;

    const socValues = steps.map((step) => step.output.soc * 100);
    const rawMin = Math.min(...socValues);
    const rawMax = Math.max(...socValues);
    const pad = Math.max(0.01, (rawMax - rawMin) * 0.25);
    const domain = niceDomain(rawMin - pad, rawMax + pad, 4);
    const ty = linearScale(domain.lo, domain.hi, socBottom, socTop);

    const svg = [];
    svg.push(`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="SOC 与输出状态图" data-chart="soc">`);

    domain.ticks.forEach((value) => {
      const y = ty(value);
      if (y < socTop - 1 || y > socBottom + 1) return;
      svg.push(`<line class="grid-line" x1="${L}" y1="${y.toFixed(1)}" x2="${L + plotW}" y2="${y.toFixed(1)}"/>`);
      svg.push(`<text class="axis-label" x="${L - 8}" y="${(y + 3.5).toFixed(1)}" text-anchor="end">${formatTickValue(value, domain.step)}%</text>`);
    });

    renderTimeAxis(svg, t0, t1, tx, plotW, socTop, laneFaultY + laneH, 224);

    svg.push(`<line class="axis-line" x1="${L}" y1="${socTop}" x2="${L}" y2="${socBottom}"/>`);
    svg.push(`<line class="axis-line" x1="${L}" y1="${socBottom}" x2="${L + plotW}" y2="${socBottom}"/>`);
    svg.push(`<text class="axis-title" x="${L}" y="11" text-anchor="start">剩余电量 / % · 纵轴已放大</text>`);

    const points = steps.map((step) => ({
      x: tx(step.input.now_s),
      y: ty(step.output.soc * 100),
      step,
    }));
    const linePath = points.map((p, i) => `${i ? 'L' : 'M'}${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' ');
    const areaPath = `${linePath} L${points[points.length - 1].x.toFixed(1)} ${socBottom} L${points[0].x.toFixed(1)} ${socBottom} Z`;
    svg.push(`<path class="soc-area" d="${areaPath}"/>`);
    svg.push(`<path class="soc-line" d="${linePath}"/>`);
    points.forEach((p) => {
      if (!p.step.output.soc_valid) {
        svg.push(`<circle class="soc-invalid-dot" cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="3"/>`);
      }
    });

    svg.push(`<rect class="lane-bg" x="${L}" y="${laneOnY}" width="${plotW}" height="${laneH}" rx="3"/>`);
    svg.push(`<rect class="lane-bg" x="${L}" y="${laneFaultY}" width="${plotW}" height="${laneH}" rx="3"/>`);
    svg.push(`<text class="lane-label" x="${L - 8}" y="${laneOnY + 9}" text-anchor="end">开关</text>`);
    svg.push(`<text class="lane-label" x="${L - 8}" y="${laneFaultY + 9}" text-anchor="end">保护</text>`);

    const n = steps.length;
    steps.forEach((step, i) => {
      let x0;
      let x1;
      if (n === 1) {
        const center = L + plotW / 2;
        x0 = center - 5;
        x1 = center + 5;
      } else {
        const xc = tx(step.input.now_s);
        const prevX = i > 0 ? tx(steps[i - 1].input.now_s) : xc;
        const nextX = i < n - 1 ? tx(steps[i + 1].input.now_s) : xc;
        const left = i > 0 ? (prevX + xc) / 2 : xc - (nextX - xc) / 2;
        const right = i < n - 1 ? (xc + nextX) / 2 : xc + (xc - prevX) / 2;
        x0 = clamp(left, L, L + plotW) + 0.9;
        x1 = clamp(right, L, L + plotW) - 0.9;
      }
      const width = Math.max(1.2, x1 - x0);
      const current = i === idx ? ' current' : '';
      svg.push(`<rect class="state-block ${step.output.command_on ? 'on' : 'off'}${current}" x="${x0.toFixed(1)}" y="${laneOnY}" width="${width.toFixed(1)}" height="${laneH}" rx="2"/>`);
      if (step.output.faults) {
        svg.push(`<rect class="state-block fault${current}" x="${x0.toFixed(1)}" y="${laneFaultY}" width="${width.toFixed(1)}" height="${laneH}" rx="2"/>`);
      } else {
        svg.push(`<rect class="state-block${current}" x="${x0.toFixed(1)}" y="${laneFaultY}" width="${width.toFixed(1)}" height="${laneH}" rx="2" fill="#e3dbcd"/>`);
      }
    });

    if (run.firstOffS != null && run.firstOffS >= t0 && run.firstOffS <= t1) {
      const x = tx(run.firstOffS);
      svg.push(`<line class="off-marker" x1="${x.toFixed(1)}" y1="${socTop}" x2="${x.toFixed(1)}" y2="${laneFaultY + laneH}"/>`);
      svg.push(`<text class="off-label" x="${(x + 4).toFixed(1)}" y="${socTop + 11}">开关断开</text>`);
    }

    const currentX = points[idx].x;
    svg.push(`<line class="playhead" x1="${currentX.toFixed(1)}" y1="${socTop}" x2="${currentX.toFixed(1)}" y2="${laneFaultY + laneH}"/>`);
    svg.push(`<circle class="playhead-dot" cx="${currentX.toFixed(1)}" cy="${points[idx].y.toFixed(1)}" r="4.2"/>`);
    svg.push('</svg>');
    container.innerHTML = svg.join('');
    bindChartClick(container);
  }

  // ---------- inspector / events ----------

  function renderInspector(step) {
    const out = step.output;
    const inp = step.input;
    const faults = faultList(out.faults);
    const age = inp.now_s - inp.sampled_s;

    const items = [
      {
        name: '读数是否新鲜？',
        value: out.sample_valid ? '有效' : '无效',
        dot: out.sample_valid ? 'ok' : 'bad',
        sub: `读数时间 ${inp.sampled_s.toFixed(2)} 秒 · 距离现在 ${age.toFixed(2)} 秒`,
      },
      {
        name: '远程指令是否新鲜？',
        value: out.remote_fresh ? '新鲜' : '过期',
        dot: out.remote_fresh ? 'ok' : 'bad',
        sub: `最近收到 ${inp.remote_received_s.toFixed(2)} 秒 · 请求接通：${inp.remote_requested ? '是' : '否'}`,
      },
      {
        name: '开关实际反馈',
        value: out.feedback_closed ? '闭合' : '断开',
        dot: out.feedback_closed ? 'ok' : 'warn',
        sub: 'feedback_closed：开关现在实际通不通',
      },
      {
        name: '控制器命令',
        value: out.command_on ? '接通' : '断开',
        dot: out.command_on ? 'ok' : 'bad',
        sub: `remote_enable = ${out.command_on}`,
      },
      {
        name: '电量计算',
        value: out.soc_valid ? '正常' : '暂停',
        dot: out.soc_valid ? 'ok' : 'warn',
        sub: `soc = ${(out.soc * 100).toFixed(4)}%`,
      },
      {
        name: '当前输入',
        value: `${inp.current_a >= 0 ? '+' : ''}${inp.current_a.toFixed(2)} A`,
        dot: '',
        sub: `温度 ${inp.temp_c.toFixed(1)} °C · ${inp.cells_v.length} 节电芯`,
      },
    ];

    $('status-grid').innerHTML = items.map((item) => `
      <div class="status-item">
        <div class="status-top">
          <span class="status-name">${esc(item.name)}</span>
          <span class="status-value">${item.dot ? `<i class="s-dot ${item.dot}"></i>` : ''}${esc(item.value)}</span>
        </div>
        <div class="status-sub">${esc(item.sub)}</div>
      </div>`).join('');

    $('fault-count').textContent = faults.length ? `已触发 ${faults.length} 项` : '还没有触发保护';
    $('fault-chips').innerHTML = faults.length
      ? faults.map((code) => {
        const meta = faultMeta(code);
        return `<span class="fault-chip" title="${esc(meta.detail)}"><b>${esc(code)}</b>${esc(meta.name)}</span>`;
      }).join('')
      : '<span class="fault-chip none">还没有触发保护</span>';

    const notes = [];
    if (faults.length) {
      notes.push(`故障码：${faults.map((code) => `${code}（${faultMeta(code).name}）`).join('、')}。保护一旦锁存，开关就保持断开，直到重新运行。`);
    }
    if (!out.sample_valid) {
      notes.push('读数质量检查没通过：时间戳没有比上一拍更大，或者读数太旧 / 电芯数量、数值范围不对；电量保持上次算出的值。');
    }
    if (!out.remote_fresh) {
      notes.push(`远程指令停在 ${inp.remote_received_s.toFixed(2)} 秒，距离现在 ${(inp.now_s - inp.remote_received_s).toFixed(2)} 秒，超过 0.30 秒上限。`);
    }
    if (out.command_on) {
      notes.push('remote_enable = true：读数新鲜、远程指令新鲜、没有保护动作，而且远程请求接通。');
    } else if (!faults.length) {
      notes.push('remote_enable = false：读数或远程指令不满足条件，或者远程没有请求接通。');
    }
    if (!notes.length) notes.push('本拍没有异常。');
    $('inspector-note').textContent = notes.join(' ');
  }

  function makeFaultEvent(code, index, time, step) {
    const meta = faultMeta(code);
    let detail = meta.detail;
    if (code === 'UV' && step?.output?.min_v != null) {
      detail = `最低电芯只有 ${step.output.min_v.toFixed(3)} V，连续 0.2 秒低于 3.00 V 安全线，触发欠压保护并锁存，开关断开。`;
    }
    return {
      index,
      time,
      kind: meta.kind,
      title: meta.title,
      detail: `${detail}（故障码：${code}）`,
    };
  }

  function signedCurrent(value) {
    return `${value >= 0 ? '+' : ''}${value.toFixed(2)}`;
  }

  function buildEvents(run) {
    const steps = run.steps;
    const events = [];
    const first = steps[0];
    events.push({
      index: 0,
      time: first.input.now_s,
      kind: 'info',
      title: `开始仿真：${run.scenarioName}`,
      detail: `共 ${steps.length} 拍（${run.summary.durationS.toFixed(2)} 秒），每 ${run.config.period_s} 秒看一次电池状态。`,
    });

    const initialFaults = faultList(first.output.faults);
    initialFaults.forEach((code) => events.push(makeFaultEvent(code, 0, first.input.now_s, first)));
    if (!first.output.command_on && initialFaults.length === 0) {
      events.push({
        index: 0,
        time: first.input.now_s,
        kind: 'warn',
        title: '开关一开始就是断开的',
        detail: first.input.remote_requested ? '读数或远程指令不满足接通条件。' : '远程没有请求接通。',
      });
    }
    if (!first.output.sample_valid && !initialFaults.includes('SAMPLE_INVALID')) {
      events.push({
        index: 0,
        time: first.input.now_s,
        kind: 'warn',
        title: '第一拍读数就无效',
        detail: '电芯数量、数值范围或读数时间不合格。',
      });
    }
    if (!first.output.remote_fresh && !initialFaults.includes('COMM_TIMEOUT')) {
      events.push({
        index: 0,
        time: first.input.now_s,
        kind: 'warn',
        title: '第一拍远程指令就过期',
        detail: '最近一次远程指令已经超过 0.30 秒没更新。',
      });
    }

    for (let i = 1; i < steps.length; i += 1) {
      const prev = steps[i - 1];
      const cur = steps[i];
      const pi = prev.input;
      const ci = cur.input;
      const po = prev.output;
      const co = cur.output;
      const time = ci.now_s;

      const maxLen = Math.max(pi.cells_v.length, ci.cells_v.length);
      for (let cell = 0; cell < maxLen; cell += 1) {
        const before = pi.cells_v[cell];
        const after = ci.cells_v[cell];
        if (Number.isFinite(before) && Number.isFinite(after) && Math.abs(after - before) > 1e-6) {
          const low = after <= 3.0;
          const high = after >= 4.2;
          if (after < before) {
            const suffix = low
              ? '，已经低于 3.00 V 安全线；要连续 0.2 秒才会触发欠压保护。'
              : high
                ? '，已经碰到 4.20 V 过压线。'
                : '。';
            events.push({
              index: i,
              time,
              kind: low || high ? 'warn' : 'info',
              title: `电芯 ${cell + 1} 电压跌到 ${after.toFixed(3)} V`,
              detail: `从 ${before.toFixed(3)} V 掉到 ${after.toFixed(3)} V${suffix}`,
            });
          } else {
            const cleared = before <= 3.0 && after > 3.0
              ? '；刚才的低压计时清零，如果还没触发保护就不会动作。'
              : '。';
            events.push({
              index: i,
              time,
              kind: 'ok',
              title: `电芯 ${cell + 1} 电压回到 ${after.toFixed(3)} V`,
              detail: `从 ${before.toFixed(3)} V 回升到 ${after.toFixed(3)} V${cleared}`,
            });
          }
        }
      }

      if (Math.abs(ci.current_a - pi.current_a) > 1e-9) {
        events.push({
          index: i,
          time,
          kind: 'info',
          title: ci.current_a === 0
            ? '电流变成 0 A，停止放电'
            : `电流变为 ${signedCurrent(ci.current_a)} A（${ci.current_a > 0 ? '放电' : '充电'}）`,
          detail: ci.current_a === 0
            ? `电流从 ${signedCurrent(pi.current_a)} A 变成 0 A，电量不再变化。`
            : `电流从 ${signedCurrent(pi.current_a)} A 变成 ${signedCurrent(ci.current_a)} A。`,
        });
      }

      if (ci.remote_requested !== pi.remote_requested) {
        events.push({
          index: i,
          time,
          kind: 'info',
          title: ci.remote_requested ? '远程发出接通请求' : '远程撤回接通请求',
          detail: ci.remote_requested
            ? '远程控制器希望开关接通。'
            : '远程控制器不再请求接通，开关必须断开。',
        });
      }

      const prevFaults = faultList(po.faults);
      const curFaults = faultList(co.faults);
      const newFaults = curFaults.filter((code) => !prevFaults.includes(code));
      newFaults.forEach((code) => events.push(makeFaultEvent(code, i, time, cur)));

      if (co.command_on !== po.command_on) {
        if (po.command_on) {
          if (newFaults.length === 0) {
            events.push({
              index: i,
              time,
              kind: 'fault',
              title: '开关断开',
              detail: `控制器不再允许接通${co.feedback_closed ? '，但反馈还显示接通' : '；反馈也已经断开'}。`,
            });
          }
        } else {
          events.push({
            index: i,
            time,
            kind: 'ok',
            title: '开关恢复接通',
            detail: '接通条件重新满足：没有保护动作，读数和远程指令都新鲜。',
          });
        }
      }

      if (co.sample_valid !== po.sample_valid && !newFaults.includes('SAMPLE_INVALID')) {
        events.push({
          index: i,
          time,
          kind: co.sample_valid ? 'ok' : 'warn',
          title: co.sample_valid ? '读数恢复有效' : '读数变成无效',
          detail: co.sample_valid ? '读数时间戳重新向前走。' : '读数太旧，或时间戳没有向前走。',
        });
      }

      if (co.soc_valid !== po.soc_valid) {
        events.push({
          index: i,
          time,
          kind: co.soc_valid ? 'ok' : 'warn',
          title: co.soc_valid ? '电量恢复计算' : '电量停止更新',
          detail: co.soc_valid
            ? '采样间隔回到允许范围内。'
            : '读数无效或两拍间隔太大，先保持上次算出的电量，不硬算。',
        });
      }

      if (co.remote_fresh !== po.remote_fresh && !newFaults.includes('COMM_TIMEOUT')) {
        events.push({
          index: i,
          time,
          kind: co.remote_fresh ? 'ok' : 'warn',
          title: co.remote_fresh ? '远程指令恢复新鲜' : '远程指令过期',
          detail: `最近一次远程指令距离现在 ${(ci.now_s - ci.remote_received_s).toFixed(2)} 秒。`,
        });
      }

      if (co.feedback_closed !== po.feedback_closed) {
        events.push({
          index: i,
          time,
          kind: co.feedback_closed ? 'warn' : 'ok',
          title: co.feedback_closed ? '开关反馈变成「接通」' : '开关反馈变成「断开」',
          detail: co.feedback_closed
            ? '开关实际位置反馈显示仍然接通。'
            : '开关实际位置反馈显示已经断开。',
        });
      }
    }
    return events;
  }

  function renderEvents() {
    const list = $('event-list');
    const idx = state.index;
    $('event-count').textContent = `${state.events.length} 个事件`;
    let html = state.events.map((ev) => {
      const classes = ['event-item', `kind-${ev.kind}`];
      if (ev.index <= idx) classes.push('reached');
      if (ev.index === idx) classes.push('current');
      return `
        <button type="button" class="${classes.join(' ')}" data-index="${ev.index}" title="跳到 t = ${ev.time.toFixed(2)} s">
          <span class="event-time">${ev.time.toFixed(2)} s</span>
          <span class="event-dot"></span>
          <span class="event-content">
            <span class="event-title">${esc(ev.title)}</span>
            <span class="event-detail">${esc(ev.detail)}</span>
          </span>
        </button>`;
    }).join('');
    if (state.events.length === 1) {
      html += '<div class="events-empty">这次仿真一路正常：没有触发保护、读数无效或开关断开。可以拖动时间轴或点图表查看每一拍。</div>';
    }
    list.innerHTML = html;
  }

  // ---------- embedded library ----------

  function libraryChapters() {
    return state.library?.chapters || [];
  }

  function shortCategoryLabel(id) {
    return ({ course: '连续课程', bms: 'BMS 实战', analog: '模拟电路' })[id] || id;
  }

  function truncateText(text, max) {
    const value = String(text || '');
    return value.length > max ? `${value.slice(0, max - 1)}…` : value;
  }

  function initLibrary(index) {
    state.library = index;
    state.libraryById = {};
    (index.chapters || []).forEach((chapter) => {
      state.libraryById[chapter.id] = chapter;
    });
    $('library-count').textContent = String(index.totalChapters || 0);
    $('library-size').textContent = `${Math.max(1, Math.round((index.totalChars || 0) / 10000))} 万字`;
    state.libraryCategory = 'all';
    renderLibraryCategories();
    renderLibraryToc();
    renderLibraryHome();
  }

  function renderLibraryCategories() {
    if (!state.library) return;
    const categories = [
      { id: 'all', label: '全部' },
      { id: 'related', label: `配套：${scenarioDisplayName(currentScenarioForBook())}` },
      ...state.library.categories.map((category) => ({
        id: category.id,
        label: shortCategoryLabel(category.id),
      })),
    ];
    $('library-categories').innerHTML = categories.map((category) => `
      <button type="button" role="tab" aria-selected="${state.libraryCategory === category.id}"
        class="library-cat${state.libraryCategory === category.id ? ' active' : ''}"
        data-cat="${esc(category.id)}">${esc(category.label)}</button>`).join('');
  }

  function renderLibraryToc() {
    const toc = $('library-toc');
    if (!toc) return;
    const query = state.librarySearchQuery;
    if (query) {
      if (state.librarySearchHits === null) {
        toc.innerHTML = `<div class="toc-empty">正在搜索「${esc(query)}」…</div>`;
        return;
      }
      if (!state.librarySearchHits.length) {
        toc.innerHTML = `<div class="toc-empty">没找到含「${esc(query)}」的章节，换个词试试。</div>`;
        return;
      }
      const heading = `<div class="toc-group-title">找到 ${state.librarySearchHits.length} 篇${state.librarySearchHits.length >= 40 ? '（显示前 40 篇）' : ''}</div>`;
      toc.innerHTML = heading + state.librarySearchHits.map((hit) => `
        <button type="button" class="toc-item${hit.chapterId === state.currentChapterId ? ' active' : ''}" data-chapter-id="${esc(hit.chapterId)}">
          ${esc(hit.title)}
          <span class="toc-snippet">${esc(hit.snippet)}</span>
        </button>`).join('');
      return;
    }

    const filter = state.libraryCategory;
    const scenario = currentScenarioForBook();
    let chapters = libraryChapters().filter((chapter) => {
      if (filter === 'all') return true;
      if (filter === 'related') return chapter.scenarios.includes(scenario);
      return chapter.category === filter;
    });
    if (!chapters.length) {
      toc.innerHTML = filter === 'related'
        ? `<div class="toc-empty">当前仿真「${esc(scenarioDisplayName(scenario))}」暂时没有对应章节，去「全部」里逛逛吧。</div>`
        : '<div class="toc-empty">这个分类下还没有章节。</div>';
      return;
    }
    const groups = new Map();
    chapters.forEach((chapter) => {
      if (!groups.has(chapter.group)) groups.set(chapter.group, []);
      groups.get(chapter.group).push(chapter);
    });
    toc.innerHTML = Array.from(groups.entries()).map(([group, items]) => `
      <div class="toc-group">
        <div class="toc-group-title">${esc(group)}</div>
        ${items.map((chapter) => `
          <button type="button" class="toc-item${chapter.id === state.currentChapterId ? ' active' : ''}" data-chapter-id="${esc(chapter.id)}">
            ${esc(chapter.shortTitle || chapter.title)}${chapter.scenarios.length ? '<span class="toc-badge">配套</span>' : ''}
          </button>`).join('')}
      </div>`).join('');
  }

  function renderLibraryHome() {
    if (!state.library) return;
    const scenario = currentScenarioForBook();
    const primary = SCENARIO_PRIMARY_BOOK[scenario];
    const related = libraryChapters()
      .filter((chapter) => chapter.scenarios.includes(scenario))
      .sort((a, b) => {
        const rank = (chapter) => (chapter.id === primary ? 0 : chapter.category === 'course' ? 1 : chapter.category === 'bms' ? 2 : 3);
        return rank(a) - rank(b);
      })
      .slice(0, 6);

    $('library-related').className = 'library-section is-related';
    $('library-related').innerHTML = related.length ? `
      <div class="library-section-head">
        <h2>配合当前仿真：${esc(scenarioDisplayName(scenario))}</h2>
        <span>先读这些，再回仿真对照</span>
      </div>
      <div class="chapter-card-grid">
        ${related.map((chapter) => `
          <button type="button" class="chapter-card" data-chapter-id="${esc(chapter.id)}">
            <span class="card-cat">${esc(chapter.categoryTitle)} · ${esc(chapter.group)}</span>
            <span class="card-title">${esc(chapter.title)}</span>
            <span class="card-desc">${esc(chapter.question || chapter.blurb || '')}</span>
          </button>`).join('')}
      </div>` : '';

    const counts = {};
    libraryChapters().forEach((chapter) => {
      counts[chapter.category] = (counts[chapter.category] || 0) + 1;
    });
    $('library-category-cards').innerHTML = state.library.categories.map((category) => `
      <button type="button" class="lib-cat-card" data-cat-card="${esc(category.id)}">
        <span class="card-kicker">${counts[category.id] || 0} 篇 · ${esc(category.subtitle)}</span>
        <span class="card-title">${esc(category.title)}</span>
        <span class="card-desc">${esc(category.description)}</span>
        <span class="card-more">打开书架 →</span>
      </button>`).join('');
  }

  function showLibraryHome() {
    state.currentChapterId = null;
    state.currentChapter = null;
    $('library-reader').hidden = true;
    $('library-home').hidden = false;
    renderLibraryHome();
    renderLibraryToc();
    const main = $('library-main');
    if (main) main.scrollTop = 0;
  }

  function setLibraryCategory(category) {
    clearTimeout(state.librarySearchTimer);
    state.libraryCategory = category;
    state.librarySearchQuery = '';
    state.librarySearchHits = null;
    state.librarySearchSeq += 1;
    $('library-search-input').value = '';
    $('library-search-clear').hidden = true;
    renderLibraryCategories();
    showLibraryHome();
  }

  async function runLibrarySearch(query) {
    if (!invoke) return;
    const seq = ++state.librarySearchSeq;
    try {
      const hits = await invoke('search_library', { query });
      if (seq !== state.librarySearchSeq) return;
      state.librarySearchHits = Array.isArray(hits) ? hits : [];
      renderLibraryToc();
    } catch (error) {
      if (seq !== state.librarySearchSeq) return;
      state.librarySearchHits = [];
      renderLibraryToc();
      showToast(`搜索失败：${error}`, 'error', 4200);
    }
  }

  function handleLibrarySearchInput(value) {
    clearTimeout(state.librarySearchTimer);
    $('library-search-clear').hidden = !value;
    const query = value.trim();
    state.librarySearchQuery = query;
    if (!query) {
      state.librarySearchHits = null;
      state.librarySearchSeq += 1;
      renderLibraryToc();
      return;
    }
    state.librarySearchHits = null;
    renderLibraryToc();
    state.librarySearchTimer = setTimeout(() => runLibrarySearch(query), 160);
  }

  async function openChapter(id) {
    if (!invoke || !state.libraryById?.[id]) return;
    const seq = ++state.chapterSeq;
    try {
      const chapter = await invoke('library_chapter', { chapter_id: id });
      if (seq !== state.chapterSeq) return;
      state.currentChapter = chapter;
      state.currentChapterId = chapter.id;
      $('library-home').hidden = true;
      $('library-reader').hidden = false;
      renderReaderChapter(chapter);
      renderLibraryToc();
      const main = $('library-main');
      if (main) main.scrollTop = 0;
    } catch (error) {
      showToast(`无法打开这一章：${error}`, 'error', 4200);
    }
  }

  function renderReaderChapter(chapter) {
    $('reader-category').textContent = `${chapter.categoryTitle} · ${chapter.group}`;
    $('reader-crumb').textContent = `${chapter.categoryTitle} / ${chapter.group}`;
    $('reader-title').textContent = chapter.title;
    $('reader-meta').innerHTML = `
      <span>第 ${chapter.position} / ${chapter.totalInCategory} 篇</span>
      <span>约 ${Number(chapter.charCount).toLocaleString()} 字符</span>
      <span>来源：${esc(chapter.source)}</span>`;

    const compass = [
      ['这一章要回答', chapter.question],
      ['读完能做到', chapter.deliverable],
      ['这一章的边界', chapter.boundary],
    ].filter((item) => item[1]);
    $('reader-compass').innerHTML = compass.map(([label, value]) => `
      <div class="compass-item"><b>${esc(label)}</b>${esc(value)}</div>`).join('');

    if (chapter.scenarios?.length) {
      $('reader-related').innerHTML = `<span class="reader-related-label">配套仿真：</span>` + chapter.scenarios.map((id) => `
        <button type="button" class="rel-btn" data-go-scenario="${esc(id)}">${esc(scenarioDisplayName(id))}</button>`).join('');
    } else {
      $('reader-related').innerHTML = '';
    }

    const markdown = String(chapter.content || '').replace(/^\s*#\s+[^\n]*\n?/, '');
    const renderer = window.BMSMarkdown?.render;
    $('reader-content').innerHTML = renderer
      ? renderer(markdown)
      : `<pre>${esc(markdown)}</pre>`;

    const prevChapter = chapter.prevId ? state.libraryById?.[chapter.prevId] : null;
    const nextChapter = chapter.nextId ? state.libraryById?.[chapter.nextId] : null;
    const prevBtn = $('reader-prev');
    const nextBtn = $('reader-next');
    prevBtn.disabled = !prevChapter;
    nextBtn.disabled = !nextChapter;
    prevBtn.dataset.chapterId = prevChapter?.id || '';
    nextBtn.dataset.chapterId = nextChapter?.id || '';
    prevBtn.textContent = prevChapter
      ? `← ${truncateText(prevChapter.shortTitle || prevChapter.title, 18)}`
      : '已经是第一篇';
    nextBtn.textContent = nextChapter
      ? `${truncateText(nextChapter.shortTitle || nextChapter.title, 18)} →`
      : '已经是最后一篇';
  }

  function switchView(view) {
    const target = view === 'library' ? 'library' : view === 'sim' ? 'sim' : view === 'learn' ? 'learn' : view === 'analog' ? 'analog' : 'physics';
    const previous = state.view;
    if (previous === 'physics' && target !== 'physics') {
      clearPhysHover();
      if (state.phys.playing) pausePhysics(true);
    }
    state.view = target;
    $('physics-view').hidden = target !== 'physics';
    $('learn-view').hidden = target !== 'learn';
    $('sim-view').hidden = target !== 'sim';
    $('analog-view').hidden = target !== 'analog';
    $('library-view').hidden = target !== 'library';
    $('tab-physics').classList.toggle('active', target === 'physics');
    $('tab-learn').classList.toggle('active', target === 'learn');
    $('tab-sim').classList.toggle('active', target === 'sim');
    $('tab-analog').classList.toggle('active', target === 'analog');
    $('tab-library').classList.toggle('active', target === 'library');
    $('open-btn').hidden = target !== 'sim';

    if (target === 'physics') {
      if (state.playing) pause();
      if (state.phys.resumeOnReturn) {
        state.phys.resumeOnReturn = false;
        state.phys.playing = true;
        startPhysLoop();
      }
      updatePhysTransport();
      if (state.phys.frame) renderPhysicsDynamic(state.phys.frame);
      else updateRunState();
      if (state.learn.activeId) renderLessonBanner();
    } else if (target === 'sim') {
      if (state.phys.playing) pausePhysics(true);
      updateTransport();
      updateRunState();
    } else if (target === 'learn') {
      if (state.playing) pause();
      updateRunState();
      renderLearnView();
    } else if (target === 'analog') {
      if (state.playing) pause();
      if (state.phys.playing) pausePhysics(true);
      updateRunState();
      if (window.BMSAnalog) window.BMSAnalog.render();
    } else {
      if (previous === 'sim' || previous === 'physics' || previous === 'analog') {
        state.libraryReturnView = previous;
      }
      $('reader-back-sim').textContent = state.libraryReturnView === 'sim'
        ? '回到课程回放'
        : state.libraryReturnView === 'analog' ? '回到模拟电路' : '回到真实仿真';
      if (state.playing) pause();
      if (state.phys.playing) pausePhysics(true);
      updateRunState();
      if (state.library) {
        renderLibraryCategories();
        if ($('library-reader').hidden) {
          renderLibraryHome();
          renderLibraryToc();
        }
      }
    }
  }

  async function openLibraryForScenario(scenarioId) {
    if (!state.library) {
      showToast('书本内容还在载入，请稍后再试。');
      return;
    }
    const scenario = SCENARIO_LABELS[scenarioId] ? scenarioId : currentScenarioForBook();
    clearTimeout(state.librarySearchTimer);
    state.librarySearchQuery = '';
    state.librarySearchHits = null;
    state.librarySearchSeq += 1;
    $('library-search-input').value = '';
    $('library-search-clear').hidden = true;
    state.libraryCategory = 'related';
    renderLibraryCategories();
    renderLibraryToc();
    switchView('library');
    const primary = SCENARIO_PRIMARY_BOOK[scenario];
    if (primary && state.libraryById?.[primary]) {
      await openChapter(primary);
    } else {
      showLibraryHome();
    }
  }

  // ---------- real-time physics ----------

  function physSigned(value, digits = 2) {
    return `${value >= 0 ? '+' : ''}${value.toFixed(digits)}`;
  }

  function formatPhysClock(timeS) {
    const t = Math.max(0, Number(timeS) || 0);
    if (t < 60) return `${t.toFixed(2)} s`;
    if (t < 3600) {
      const total = Math.round(t * 10) / 10;
      const m = Math.floor(total / 60);
      const s = total - m * 60;
      return `${m} 分 ${s.toFixed(1)} 秒`;
    }
    const h = Math.floor(t / 3600);
    const m = Math.floor((t - h * 3600) / 60);
    return `${h} 小时 ${m} 分`;
  }

  function formatPhysEventTime(timeS) {
    const t = Math.max(0, Number(timeS) || 0);
    if (t < 60) return `${t.toFixed(2)} s`;
    if (t < 3600) {
      const m = Math.floor(t / 60);
      const s = Math.floor(t % 60);
      return `${m}m${String(s).padStart(2, '0')}s`;
    }
    return `${(t / 3600).toFixed(1)} h`;
  }

  function physTickLabel(t, span) {
    if (span < 30) return `${t.toFixed(2)} s`;
    if (span < 240) return `${t.toFixed(1)} s`;
    if (span < 7200) return `${(t / 60).toFixed(1)} 分`;
    return `${(t / 3600).toFixed(2)} h`;
  }

  function updatePhysTransport() {
    const phys = state.phys;
    const frame = phys.frame;
    const has = !!frame;
    const faults = frame?.faults || [];
    $('phys-play-btn').disabled = !has;
    $('phys-reset-btn').disabled = !has;
    $('phys-short-btn').disabled = !has || faults.length > 0 || !!frame?.shortActive;
    $('phys-play-icon').textContent = phys.playing ? '⏸' : '▶';
    let label = '开始仿真';
    if (phys.playing) label = '暂停仿真';
    else if (faults.length) label = '继续推进';
    else if (frame && frame.timeS > 0.001) label = '继续仿真';
    $('phys-play-label').textContent = label;
  }

  function pausePhysics(remember = false) {
    const phys = state.phys;
    phys.playing = false;
    if (remember) phys.resumeOnReturn = true;
    if (phys.raf) {
      cancelAnimationFrame(phys.raf);
      phys.raf = 0;
    }
    phys.lastTs = 0;
    updatePhysTransport();
    updateRunState();
  }

  function physScheduleNext() {
    const phys = state.phys;
    if (!phys.playing || state.view !== 'physics') return;
    if (phys.raf) return;
    phys.raf = requestAnimationFrame(physLoop);
  }

  function startPhysLoop() {
    const phys = state.phys;
    if (!invoke || !phys.playing || state.view !== 'physics') return;
    if (phys.raf) return;
    phys.lastTs = 0;
    phys.raf = requestAnimationFrame(physLoop);
  }

  function physLoop(now) {
    const phys = state.phys;
    phys.raf = 0;
    if (!phys.playing || state.view !== 'physics' || !invoke) return;
    if (phys.inFlight) {
      physScheduleNext();
      return;
    }
    const last = phys.lastTs || now;
    phys.lastTs = now;
    const dt = clamp((now - last) / 1000, 0.001, 0.2);
    const req = ++phys.reqSeq;
    phys.inFlight = true;
    invoke('physics_step', { real_dt_s: dt, speed: phys.speed }).then((frames) => {
      if (req !== phys.reqSeq) return;
      phys.inFlight = false;
      const frame = frames[frames.length - 1];
      if (!frame) throw new Error('未收到仿真帧');
      const faultsNow = (frame.faults || []).length > 0;
      const shouldPause = faultsNow && !phys.faultPaused && !frame.switchClosed;
      if (shouldPause) {
        phys.faultPaused = true;
        phys.resumeOnReturn = false;
      }
      // A tab change can pause playback while the backend is finishing this step.
      for (const sample of frames) {
        applyPhysicsFrame(sample, {
          deferRender: sample !== frame || state.view !== 'physics',
          forceRender: shouldPause || frames.length > 1,
        });
      }
      if (shouldPause) {
        pausePhysics(false);
        if (state.learn.activeId) maybeCheckActiveLesson(true);
        return;
      }
      physScheduleNext();
    }).catch((error) => {
      if (req !== phys.reqSeq) return;
      phys.inFlight = false;
      pausePhysics(false);
      showToast(`物理仿真推进失败：${error}`, 'error', 6000);
    });
  }

  function setPhysSpeed(speed) {
    const chosen = PHYS_SPEEDS.includes(Number(speed)) ? Number(speed) : 60;
    state.phys.speed = chosen;
    document.querySelectorAll('#phys-speed-group button[data-speed]').forEach((btn) => {
      btn.classList.toggle('active', Number(btn.dataset.speed) === chosen);
    });
  }

  function syncPhysControlsUI(controls) {
    const c = controls || {};
    const mode = PHYS_MODE_NAMES[c.mode] ? c.mode : 'discharge';
    const current = clamp(Number.isFinite(Number(c.currentA)) ? Number(c.currentA) : 2, 0.2, 10);
    const ambient = clamp(Number.isFinite(Number(c.ambientC)) ? Number(c.ambientC) : 25, 0, 45);
    const currentInput = $('phys-current');
    const ambientInput = $('phys-ambient');
    if (currentInput) currentInput.value = String(current);
    if (ambientInput) ambientInput.value = String(ambient);
    $('phys-current-label').textContent = `${current.toFixed(1)} A`;
    $('phys-ambient-label').textContent = `${Math.round(ambient)} °C`;
    document.querySelectorAll('#phys-mode-group button[data-mode]').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.mode === mode);
    });
  }

  function markPhysPresetActive() {
    document.querySelectorAll('#physics-preset-list .scenario-item[data-phys-preset]').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.physPreset === state.phys.presetId);
    });
  }

  function renderPhysPresetList() {
    const list = $('physics-preset-list');
    if (!list) return;
    if (!state.physPresets.length) {
      list.innerHTML = '<div class="scenario-placeholder">没有可用的物理仿真预设</div>';
      return;
    }
    list.innerHTML = state.physPresets.map((preset, index) => {
      const active = preset.id === state.phys.presetId;
      const tone = PHYS_PRESET_TONE[preset.id] || 'ok';
      const modeName = PHYS_MODE_NAMES[preset.controls?.mode] || '';
      return `
        <button type="button" class="scenario-item${active ? ' active' : ''}" data-phys-preset="${esc(preset.id)}" role="listitem" title="${esc(preset.description)} 预期：${esc(preset.expectation)}">
          <span class="scenario-num">${String(index + 1).padStart(2, '0')}</span>
          <span class="scenario-body">
            <span class="scenario-top">
              <span class="scenario-name">${esc(preset.name)}</span>
              <span class="scenario-badge tone-${tone}">${esc(preset.tag)}</span>
            </span>
            <span class="scenario-desc">${esc(preset.description)}</span>
            <span class="scenario-meta">${esc(String(preset.defaultSpeed))}× · ${Number(preset.controls?.currentA ?? 0).toFixed(1)} A ${esc(modeName)} · ${Number(preset.capacityAh ?? 2).toFixed(0)} Ah</span>
          </span>
        </button>`;
    }).join('');
  }

  function renderPhysicsStatic(frame) {
    const preset = state.phys.presetInfo;
    const cellCount = preset?.cellCount ?? (frame.cellTrueV || []).length ?? 4;
    const capacity = preset?.capacityAh ?? 2;
    const defaultSpeed = preset?.defaultSpeed ?? state.phys.speed;
    $('phys-hero-eyebrow').textContent = `真实物理仿真 · ${cellCount}S ${Number(capacity).toFixed(1)} Ah · 教学参数`;
    $('phys-hero-title').textContent = frame.presetName;
    $('phys-hero-desc').textContent = `${frame.presetSummary} 预期：${frame.presetExpectation}`;
    $('phys-hero-tags').innerHTML = [
      preset?.tag ? `<span class="tag accent">${esc(preset.tag)}</span>` : '',
      `<span class="tag"><b>${cellCount}</b> 串 · <b>${Number(capacity).toFixed(1)}</b> Ah</span>`,
      '<span class="tag">Thevenin 一阶 RC + 热模型 + EKF</span>',
      `<span class="tag">默认 ${esc(String(defaultSpeed))}× 快进</span>`,
    ].join('');
    const cellLegend = [0, 1, 2, 3]
      .map((index) => `<span><i style="--dot: var(--c${index + 1})"></i>电芯 ${index + 1}</span>`)
      .join('');
    $('phys-voltage-legend').innerHTML = cellLegend;
    $('phys-temp-legend').innerHTML = `${cellLegend}<span><i style="--dot: #94a3b8"></i>环境</span>`;
  }

  function addPhysEvent(ev) {
    const phys = state.phys;
    phys.eventSeq += 1;
    phys.eventsDirty = true;
    phys.events.unshift({
      id: phys.eventSeq,
      time: Number.isFinite(ev.time) ? ev.time : (phys.frame?.timeS ?? 0),
      kind: ev.kind || 'info',
      title: ev.title || '',
      detail: ev.detail || '',
    });
    if (phys.events.length > 40) phys.events.length = 40;
    return 1;
  }

  function detectPhysTransitions(prev, next) {
    let count = 0;
    const log = (ev) => {
      addPhysEvent({ time: next.timeS, ...ev });
      count += 1;
    };
    const prevFaults = prev.faults || [];
    const nextFaults = next.faults || [];
    const newFaults = nextFaults.filter((code) => !prevFaults.includes(code));

    if (!prev.shortActive && next.shortActive) {
      log({
        kind: 'fault',
        title: '外部短路发生',
        detail: `电流瞬间被拉高到 ${Math.abs(next.currentA).toFixed(1)} A，端电压跌到 ${next.packV.toFixed(2)} V；短路保护马上动作。`,
      });
    }

    newFaults.forEach((code) => {
      const meta = PHYS_FAULT_META[code] || {
        name: code,
        title: `保护动作（${code}）`,
        detail: '保护已锁存，需要重新开始复位。',
      };
      log({
        kind: 'fault',
        title: meta.title,
        detail: `${meta.detail} 开关命令已撤销，按 30 ms 动作延迟断开；重新开始可复位。`,
      });
    });

    const balancingPrev = (prev.balancing || []).some(Boolean);
    const balancingNow = (next.balancing || []).some(Boolean);
    if (!balancingPrev && balancingNow) {
      const values = next.cellTrueV || [];
      const high = values.length ? Math.max(...values).toFixed(3) : '—';
      const low = values.length ? Math.min(...values).toFixed(3) : '—';
      log({
        kind: 'ok',
        title: '开始充电均衡',
        detail: `最高电芯 ${high} V、最低电芯 ${low} V，压差达到均衡门限；BMS 开始旁路高电量电芯约 0.15 A。`,
      });
    } else if (balancingPrev && !balancingNow && nextFaults.length === 0) {
      log({
        kind: 'info',
        title: '停止充电均衡',
        detail: '电芯压差回到均衡门限以内，或充电电流已经收小。',
      });
    }

    if (prev.switchClosed && !next.switchClosed) {
      log({
        kind: 'info',
        title: '开关实际断开',
        detail: nextFaults.length
          ? '30 ms 动作延迟结束，开关反馈断开，电流变为 0。'
          : '开关反馈断开。',
      });
    } else if (!prev.switchClosed && next.switchClosed) {
      log({
        kind: 'ok',
        title: '开关实际接通',
        detail: '开关反馈闭合，电流开始流动。',
      });
    }

    if (next.controls?.mode === 'charge' && nextFaults.length === 0 && next.switchClosed) {
      const soc = next.socTrue;
      const cv = next.limits?.cvV ?? 4.17;
      if (!state.phys.cvAnnounced && next.timeS > 2 && next.currentA > -0.12 && soc > 0.75) {
        state.phys.cvAnnounced = true;
        log({
          kind: 'ok',
          title: '进入恒压（CV）阶段',
          detail: `电芯电压接近 ${cv.toFixed(2)} V，充电电流自动降到 ${Math.abs(next.currentA).toFixed(2)} A，后面会越来越小。`,
        });
      }
      if (!state.phys.doneAnnounced && soc > 0.96 && next.currentA > -0.04) {
        state.phys.doneAnnounced = true;
        log({
          kind: 'ok',
          title: '充电接近完成',
          detail: `真实电量 ${(soc * 100).toFixed(2)}%，电流只剩 ${Math.abs(next.currentA).toFixed(3)} A；恒压阶段自动收小电流，避免过充。`,
        });
      }
    }
    return count;
  }

  function pushPhysHistory(frame) {
    const history = state.phys.history;
    history.push({
      t: frame.timeS,
      cells: (frame.cellTrueV || []).slice(),
      meas: (frame.cellMeasV || []).slice(),
      ocv: (frame.cellOcvV || []).slice(),
      cellSoc: (frame.cellSoc || []).slice(),
      temps: (frame.cellTempC || []).slice(),
      packV: frame.packV,
      packMeasV: frame.packMeasV,
      packOcvV: frame.packOcvV,
      current: frame.currentA,
      measuredCurrent: frame.measuredCurrentA,
      setpoint: frame.currentSetpointA,
      socTrue: frame.socTrue,
      socEst: frame.socEst,
      tempMin: frame.tempMinC,
      tempMax: frame.tempMaxC,
      ambient: frame.ambientC,
      switchCommanded: frame.switchCommanded,
      switchClosed: frame.switchClosed,
      bmsState: frame.bmsState,
      faults: (frame.faults || []).join('|'),
      shortActive: !!frame.shortActive,
      heatW: frame.heatW,
    });
    if (history.length > PHYS_MAX_HISTORY) history.splice(0, history.length - PHYS_MAX_HISTORY);
  }

  function applyPhysicsFrame(frame, opts = {}) {
    if (!frame) return;
    const phys = state.phys;
    const reset = !!opts.reset;
    const prev = reset ? null : phys.prevFrame;
    phys.frame = frame;

    if (reset) {
      phys.history = [];
      phys.events = [];
      phys.eventSeq = 0;
      phys.eventsDirty = true;
      phys.diagSignature = '';
      phys.afeSig = '';
      phys.cvAnnounced = false;
      phys.doneAnnounced = false;
      phys.lastRenderAt = 0;
    }

    let added = 0;
    if (reset) {
      added += addPhysEvent({
        time: frame.timeS,
        kind: 'info',
        title: `开始仿真：${frame.presetName}`,
        detail: frame.presetExpectation,
      });
    } else if (prev) {
      added += detectPhysTransitions(prev, frame);
    }
    pushPhysHistory(frame);
    phys.prevFrame = frame;
    if (opts.deferRender) return;

    const nowMs = performance.now();
    const faultCount = (frame.faults || []).length;
    const prevFaultCount = prev ? (prev.faults || []).length : -1;
    const important = reset || opts.forceRender || added > 0 || faultCount !== prevFaultCount;
    const due = nowMs - phys.lastRenderAt >= 33;
    if (important || due) {
      phys.lastRenderAt = nowMs;
      renderPhysicsDynamic(frame);
    } else {
      updatePhysTransport();
      updateRunState();
    }
  }

  async function resetPhysics(presetId, autoplay = true, options = {}) {
    if (!invoke) return;
    const phys = state.phys;
    const keepControls = !!options.keepControls;
    const speedOverride = Number.isFinite(Number(options.speed)) ? Number(options.speed) : null;
    const savedControls = keepControls && phys.frame?.controls ? { ...phys.frame.controls } : null;
    const pendingAfe = phys.afePending || phys.frame?.analog?.config || null;
    const savedAfe = keepControls && pendingAfe ? { ...pendingAfe } : null;
    const savedSpeed = keepControls ? phys.speed : null;
    if (state.playing) pause();
    clearPhysHover();
    pausePhysics(false);
    phys.resumeOnReturn = false;
    phys.reqSeq += 1;
    phys.inFlight = false;
    const resetToken = ++phys.resetSeq;
    phys.injectionSeq += 1;
    phys.analogSeq += 1;
    phys.afePending = null;
    try {
      let frame = await invoke('physics_reset', { preset: presetId });
      if (resetToken !== phys.resetSeq) return;
      const preset = state.physPresets.find((item) => item.id === frame.presetId)
        || state.physPresets.find((item) => item.id === presetId)
        || null;
      phys.presetId = frame.presetId;
      phys.presetInfo = preset;
      phys.faultPaused = false;
      phys.prevFrame = null;
      phys.lastTs = 0;
      if (phys.raf) {
        cancelAnimationFrame(phys.raf);
        phys.raf = 0;
      }
      let effectiveControls = frame.controls || preset?.controls || { mode: 'discharge', currentA: 2, ambientC: 25 };
      if (keepControls && savedControls) {
        const candidate = {
          mode: PHYS_MODE_NAMES[savedControls.mode] ? savedControls.mode : effectiveControls.mode,
          currentA: clamp(Number.isFinite(Number(savedControls.currentA)) ? Number(savedControls.currentA) : effectiveControls.currentA, 0.2, 10),
          ambientC: clamp(Number.isFinite(Number(savedControls.ambientC)) ? Number(savedControls.ambientC) : effectiveControls.ambientC, 0, 45),
        };
        try {
          await invoke('physics_set_controls', {
            mode: candidate.mode,
            current_a: candidate.currentA,
            ambient_c: candidate.ambientC,
          });
          if (resetToken !== phys.resetSeq) return;
          effectiveControls = candidate;
        } catch (error) {
          showToast(`无法沿用当前调节，已使用预置参数：${error}`, '', 3600);
        }
      }
      if (keepControls && savedAfe) {
        try {
          frame = await invoke('physics_set_analog', {
            r1_kohm: savedAfe.r1Kohm,
            r2_kohm: savedAfe.r2Kohm,
            rc_r_kohm: savedAfe.rcRKohm,
            rc_c_nf: savedAfe.rcCNf,
            adc_bits: savedAfe.adcBits,
          });
          if (resetToken !== phys.resetSeq) return;
        } catch (error) {
          showToast(`无法沿用当前模拟前端，已使用默认前端：${error}`, '', 3600);
        }
      }
      const chosenSpeed = keepControls && savedSpeed ? savedSpeed : (speedOverride ?? preset?.defaultSpeed ?? 60);
      setPhysSpeed(chosenSpeed);
      frame.controls = { ...effectiveControls };
      syncPhysControlsUI(frame.controls);
      syncPhysInjectionControls(frame.injections || {});
      syncPhysAnalogControls(frame.analog);
      markPhysPresetActive();
      renderPhysicsStatic(frame);
      applyPhysicsFrame(frame, { reset: true, forceRender: true });
      if (autoplay) {
        phys.playing = true;
        phys.resumeOnReturn = false;
        updatePhysTransport();
        updateRunState();
        startPhysLoop();
      } else {
        phys.playing = false;
        updatePhysTransport();
        updateRunState();
      }
    } catch (error) {
      if (resetToken !== phys.resetSeq) return;
      showToast(`无法重置物理仿真：${error}`, 'error', 5200);
      updatePhysTransport();
      updateRunState();
    }
  }

  function togglePhysPlay() {
    const phys = state.phys;
    if (!phys.frame) return;
    if (phys.playing) {
      phys.resumeOnReturn = false;
      pausePhysics(false);
      if (state.learn.activeId) maybeCheckActiveLesson(true);
    } else {
      phys.playing = true;
      phys.resumeOnReturn = false;
      updatePhysTransport();
      updateRunState();
      startPhysLoop();
    }
  }

  async function triggerPhysShort() {
    const phys = state.phys;
    if (!invoke || !phys.frame) return;
    if ((phys.frame.faults || []).length) {
      showToast('保护已经触发，请先点「重新开始」复位。', '', 3200);
      return;
    }
    $('phys-short-btn').disabled = true;
    setPhysSpeed(1);
    try {
      const shortFrame = await invoke('physics_trigger_short');
      applyPhysicsFrame(shortFrame, { deferRender: true });
      addPhysEvent({
        time: phys.frame?.timeS ?? 0,
        kind: 'warn',
        title: '手动触发外部短路',
        detail: '外部短路已经接入；为了看清电流波形，时间快进自动切到 1×。',
      });
      renderPhysicsDynamic(phys.frame);
      if (!phys.playing) {
        phys.playing = true;
        phys.resumeOnReturn = false;
        updatePhysTransport();
        updateRunState();
        startPhysLoop();
      } else {
        updatePhysTransport();
      }
    } catch (error) {
      updatePhysTransport();
      showToast(`无法触发短路：${error}`, 'error', 4200);
    }
  }

  async function applyPhysControls(patch = {}) {
    const phys = state.phys;
    if (!invoke || !phys.frame) return;
    const base = phys.frame.controls || { mode: 'discharge', currentA: 2, ambientC: 25 };
    const activeMode = document.querySelector('#phys-mode-group button.active')?.dataset.mode || base.mode;
    const next = {
      mode: patch.mode || activeMode,
      currentA: Number.isFinite(patch.currentA) ? patch.currentA : Number($('phys-current').value),
      ambientC: Number.isFinite(patch.ambientC) ? patch.ambientC : Number($('phys-ambient').value),
    };
    if (!PHYS_MODE_NAMES[next.mode]) next.mode = base.mode;
    next.currentA = clamp(Number.isFinite(next.currentA) ? next.currentA : base.currentA, 0.2, 10);
    next.ambientC = clamp(Number.isFinite(next.ambientC) ? next.ambientC : base.ambientC, 0, 45);
    syncPhysControlsUI(next);
    try {
      await invoke('physics_set_controls', {
        mode: next.mode,
        current_a: next.currentA,
        ambient_c: next.ambientC,
      });
      phys.frame.controls = { ...next };
      addPhysEvent({
        time: phys.frame.timeS,
        kind: 'info',
        title: '手动调节控制',
        detail: `模式 ${PHYS_MODE_NAMES[next.mode]} · 设定电流 ${next.currentA.toFixed(1)} A · 环境 ${next.ambientC.toFixed(1)} °C`,
      });
      renderPhysicsDynamic(phys.frame);
    } catch (error) {
      showToast(`调节无效：${error}`, 'error', 4200);
      if (phys.frame?.controls) syncPhysControlsUI(phys.frame.controls);
    }
  }

  async function exportPhysCsv() {
    if (!invoke) return;
    const history = state.phys.history;
    if (!history.length) {
      showToast('还没有仿真记录可保存。');
      return;
    }
    const columns = ['time_s'];
    for (let i = 1; i <= 4; i += 1) columns.push(`cell${i}_true_v`);
    for (let i = 1; i <= 4; i += 1) columns.push(`cell${i}_meas_v`);
    for (let i = 1; i <= 4; i += 1) columns.push(`cell${i}_ocv_v`);
    for (let i = 1; i <= 4; i += 1) columns.push(`cell${i}_soc_pct`);
    for (let i = 1; i <= 4; i += 1) columns.push(`cell${i}_temp_c`);
    columns.push(
      'pack_v', 'pack_meas_v', 'pack_ocv_v', 'current_a', 'current_setpoint_a',
      'soc_true_pct', 'soc_est_pct', 'temp_min_c', 'temp_max_c', 'ambient_c', 'heat_w',
      'switch_commanded', 'switch_closed', 'bms_state', 'faults',
      'current_meas_a', 'short_active',
    );
    const fmt = (value, digits) => (Number.isFinite(value) ? value.toFixed(digits) : '');
    const rows = history.map((h) => {
      const row = [h.t.toFixed(4)];
      for (let i = 0; i < 4; i += 1) row.push(fmt(h.cells?.[i], 5));
      for (let i = 0; i < 4; i += 1) row.push(fmt(h.meas?.[i], 5));
      for (let i = 0; i < 4; i += 1) row.push(fmt(h.ocv?.[i], 5));
      for (let i = 0; i < 4; i += 1) row.push(fmt((h.cellSoc?.[i] ?? NaN) * 100, 4));
      for (let i = 0; i < 4; i += 1) row.push(fmt(h.temps?.[i], 3));
      row.push(
        fmt(h.packV, 5), fmt(h.packMeasV, 5), fmt(h.packOcvV, 5),
        fmt(h.current, 5), fmt(h.setpoint, 4),
        fmt(h.socTrue * 100, 4), fmt(h.socEst * 100, 4),
        fmt(h.tempMin, 3), fmt(h.tempMax, 3), fmt(h.ambient, 2), fmt(h.heatW, 4),
        h.switchCommanded ? '1' : '0', h.switchClosed ? '1' : '0',
        h.bmsState || '', h.faults || '',
        fmt(h.measuredCurrent, 5), h.shortActive ? '1' : '0',
      );
      return row.join(',');
    });
    const contents = `${columns.join(',')}\n${rows.join('\n')}\n`;
    const endT = history[history.length - 1].t;
    const defaultName = `bms-physics-${state.phys.presetId || 'run'}-${Math.round(endT)}s.csv`;
    try {
      const path = await invoke('save_export', {
        default_name: defaultName,
        contents,
        kind: 'csv',
      });
      if (path) showToast(`已保存 ${rows.length} 帧：${path}`);
      else showToast('已取消保存。');
    } catch (error) {
      showToast(`保存失败：${error}`, 'error', 5200);
    }
  }

  async function openPhysicsChapter(chapterId) {
    if (!state.library || !state.libraryById?.[chapterId]) {
      showToast('书本内容还在载入，请稍后再试。');
      return;
    }
    switchView('library');
    await openChapter(chapterId);
  }

  async function openAnalogChapter(chapterId) {
    if (!state.library || !state.libraryById?.[chapterId]) {
      showToast('书本内容还在载入，请稍后再试。');
      return;
    }
    switchView('library');
    await openChapter(chapterId);
  }

  const PACK_CELL_LAYOUT = { gaugeBottom: 208, gaugeMax: 82 };

  function buildPhysPackTemplate(frame) {
    const cells = Array.isArray(frame.cellTrueV) ? frame.cellTrueV : [];
    const centers = cells.map((_, index) => 259 + index * 138);
    const cellMarkup = cells.map((_, index) => {
      const cx = centers[index];
      return `
        <g class="pack-cell" data-cell="${index}">
          <rect class="pack-cell-slot" x="${cx - 47}" y="68" width="94" height="164" rx="15"/>
          <ellipse class="pack-cell-glow" cx="${cx}" cy="150" rx="48" ry="84"/>
          <ellipse class="pack-cell-shadow" cx="${cx}" cy="235" rx="44" ry="5.5"/>
          <path class="pack-cell-box" d="M ${cx - 42} 72 V 222 A 42 9 0 0 0 ${cx + 42} 222 V 72"/>
          <rect class="pack-cell-wrap" x="${cx - 40}" y="78" width="80" height="144" rx="4" fill="url(#pack-wrap-grad)" clip-path="url(#pack-wrap-clip-${index})"/>
          <g clip-path="url(#pack-wrap-clip-${index})">
            <rect class="pack-cell-edge" x="${cx + 28}" y="78" width="12" height="144"/>
            <rect class="pack-cell-shine" x="${cx - 24}" y="78" width="8" height="144"/>
            <path class="pack-cell-seam" d="M ${cx + 28} 82 V 214"/>
            <circle class="pack-plus-circle" cx="${cx + 27}" cy="94" r="7"/>
            <text class="pack-cell-plus" x="${cx + 27}" y="97.5" text-anchor="middle">+</text>
            <path class="pack-cell-code" d="M ${cx - 33} 197 v 9 M ${cx - 29} 197 v 9 M ${cx - 25} 197 v 6 M ${cx - 21} 197 v 9"/>
            <text class="pack-print-brand" x="${cx - 3}" y="99" text-anchor="middle">18650</text>
            <text class="pack-print-spec" x="${cx}" y="111" text-anchor="middle">2.0 Ah · 3.7 V</text>
            <rect class="pack-gauge-bg" x="${cx - 11}" y="124" width="22" height="84" rx="10"/>
            <rect class="pack-cell-fill" x="${cx - 9}" y="208" width="18" height="0" rx="3" fill="url(#pack-gauge-grad)" clip-path="url(#pack-gauge-clip-${index})"/>
            <rect class="pack-gauge-gloss" x="${cx - 11}" y="124" width="22" height="84" rx="10" fill="url(#pack-glass-grad)"/>
            <line class="pack-gauge-tick" x1="${cx - 8}" y1="146" x2="${cx + 8}" y2="146"/>
            <line class="pack-gauge-tick" x1="${cx - 8}" y1="166" x2="${cx + 8}" y2="166"/>
            <line class="pack-gauge-tick" x1="${cx - 8}" y1="186" x2="${cx + 8}" y2="186"/>
            <rect class="pack-cell-rim" x="${cx - 41}" y="214" width="82" height="7" rx="2" fill="url(#pack-metal-grad)"/>
          </g>
          <circle class="pack-ntc" cx="${cx + 34}" cy="190" r="3.2"/>
          <path class="pack-ntc-wire" d="M ${cx + 34} 190 Q ${cx + 43} 200 ${cx + 38} 214"/>
          <ellipse class="pack-cell-cap" cx="${cx}" cy="72" rx="42" ry="9" fill="url(#pack-metal-grad)"/>
          <ellipse class="pack-cell-cap-inner" cx="${cx}" cy="72" rx="30" ry="5.8"/>
          <ellipse class="pack-cell-nub" cx="${cx}" cy="59" rx="12" ry="4" fill="url(#pack-metal-bright-grad)"/>
          <ellipse class="pack-cell-nub-ring" cx="${cx}" cy="60.5" rx="16" ry="5"/>
          <ellipse class="pack-cell-bottom" cx="${cx}" cy="222" rx="42" ry="9" fill="url(#pack-metal-dark-grad)"/>
          <ellipse class="pack-cell-bottom-inner" cx="${cx}" cy="222" rx="29" ry="5.4"/>
          <text class="pack-cell-tag" x="${cx}" y="44" text-anchor="middle"></text>
          <text class="pack-cell-name" x="${cx}" y="254" text-anchor="middle">电芯 ${index + 1}</text>
          <text class="pack-cell-v" x="${cx}" y="274" text-anchor="middle">--</text>
          <text class="pack-cell-soc" x="${cx}" y="290" text-anchor="middle">SOC --</text>
          <text class="pack-cell-temp" x="${cx}" y="304" text-anchor="middle">-- °C</text>
        </g>`;
    }).join('');
    const clipPaths = cells.map((_, index) => {
      const cx = centers[index];
      return `
        <clipPath id="pack-wrap-clip-${index}"><rect x="${cx - 40}" y="78" width="80" height="144" rx="4"/></clipPath>
        <clipPath id="pack-gauge-clip-${index}"><rect x="${cx - 11}" y="124" width="22" height="84" rx="10"/></clipPath>`;
    }).join('');
    const busBars = cells.slice(0, -1).map((_, index) => {
      const x1 = centers[index];
      const x2 = centers[index + 1];
      return `
        <path class="pack-busbar" d="M ${x1} 58 H ${x2}"/>
        <circle class="pack-weld" cx="${x1}" cy="58" r="4.2"/>
        <circle class="pack-weld" cx="${x2}" cy="58" r="4.2"/>`;
    }).join('');
    const lastX = centers.length ? centers[centers.length - 1] : 673;
    const firstX = centers.length ? centers[0] : 259;
    return `
      <div class="pack-canvas">
        <svg class="pack-svg" viewBox="0 0 1060 320" role="img" aria-label="4S 锂离子电池组实时仿真示意图：4 节 18650 电芯、BMS、主开关与外部负载">
          <defs>
            <linearGradient id="pack-case-grad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#24332d"/><stop offset="100%" stop-color="#141f1b"/>
            </linearGradient>
            <linearGradient id="pack-wrap-grad" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stop-color="#06312d"/><stop offset="14%" stop-color="#0a4b45"/>
              <stop offset="34%" stop-color="#128077"/><stop offset="46%" stop-color="#2bb8aa"/>
              <stop offset="56%" stop-color="#159186"/><stop offset="78%" stop-color="#0b5a54"/>
              <stop offset="100%" stop-color="#052a27"/>
            </linearGradient>
            <linearGradient id="pack-metal-grad" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stop-color="#7f8f89"/><stop offset="35%" stop-color="#e6efec"/>
              <stop offset="62%" stop-color="#aebdb7"/><stop offset="100%" stop-color="#66756f"/>
            </linearGradient>
            <linearGradient id="pack-metal-bright-grad" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stop-color="#9eaca7"/><stop offset="45%" stop-color="#f6fbf9"/>
              <stop offset="100%" stop-color="#7c8b86"/>
            </linearGradient>
            <linearGradient id="pack-metal-dark-grad" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stop-color="#414f4a"/><stop offset="40%" stop-color="#8d9a95"/>
              <stop offset="100%" stop-color="#35423e"/>
            </linearGradient>
            <linearGradient id="pack-gauge-grad" x1="0" y1="1" x2="0" y2="0">
              <stop offset="0%" stop-color="#0f766e"/><stop offset="55%" stop-color="#2dd4bf"/>
              <stop offset="100%" stop-color="#99f6e4"/>
            </linearGradient>
            <linearGradient id="pack-glass-grad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#ffffff" stop-opacity="0.24"/>
              <stop offset="45%" stop-color="#ffffff" stop-opacity="0.04"/>
              <stop offset="100%" stop-color="#ffffff" stop-opacity="0.12"/>
            </linearGradient>
            <linearGradient id="pack-nickel-grad" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stop-color="#7d8a86"/><stop offset="35%" stop-color="#dbe4e1"/>
              <stop offset="70%" stop-color="#a8b5b1"/><stop offset="100%" stop-color="#6f7c78"/>
            </linearGradient>
            <linearGradient id="pack-pcb-grad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#123c34"/><stop offset="100%" stop-color="#0c2923"/>
            </linearGradient>
            <radialGradient id="pack-heat-grad" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stop-color="#f87171" stop-opacity="0.75"/>
              <stop offset="60%" stop-color="#f87171" stop-opacity="0.25"/>
              <stop offset="100%" stop-color="#f87171" stop-opacity="0"/>
            </radialGradient>
            <marker id="pack-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path class="pack-arrow-fill" d="M 0 1 L 9 5 L 0 9 z"/>
            </marker>
            ${clipPaths}
          </defs>
          <rect class="pack-case" x="146" y="8" width="640" height="304" rx="20" fill="url(#pack-case-grad)"/>
          <circle class="pack-screw" cx="162" cy="24" r="3"/>
          <circle class="pack-screw" cx="770" cy="24" r="3"/>
          <circle class="pack-screw" cx="162" cy="296" r="3"/>
          <circle class="pack-screw" cx="770" cy="296" r="3"/>
          <text class="pack-case-title" x="180" y="27">4S 锂离子电池组 · 4 × 18650 2.0 Ah</text>
          <text id="pack-case-sub" class="pack-case-sub" x="754" y="27" text-anchor="end">--</text>
          <path class="pack-sense" d="M 128 124 H 146 M 128 214 H 146"/>
          <rect class="pack-box pack-bms-box" x="12" y="40" width="116" height="232" rx="12"/>
          <path class="pack-pcb-trace" d="M 22 70 H 34 M 102 86 H 116 M 22 160 H 34 M 104 176 H 118 M 28 220 H 42 M 98 232 H 114"/>
          <text class="pack-kicker" x="70" y="64" text-anchor="middle">BMS 控制器</text>
          <circle class="pack-led" cx="26" cy="86" r="4"/>
          <text id="pack-bms-state" class="pack-bms-state" x="78" y="90" text-anchor="middle">--</text>
          <text class="pack-small" x="70" y="114" text-anchor="middle">EKF 估算 SOC</text>
          <text id="pack-bms-soc" class="pack-value" x="70" y="137" text-anchor="middle">--</text>
          <text class="pack-small" x="70" y="160" text-anchor="middle">故障码 / 注入</text>
          <text id="pack-bms-dtc" class="pack-value small" x="70" y="180" text-anchor="middle">0</text>
          <text id="pack-bms-inj" class="pack-small" x="70" y="197" text-anchor="middle">注入 无</text>
          <rect class="pack-chip" x="44" y="218" width="52" height="26" rx="4"/>
          <path class="pack-chip-pins" d="M 36 224 H 44 M 36 231 H 44 M 36 238 H 44 M 96 224 H 104 M 96 231 H 104 M 96 238 H 104"/>
          <text class="pack-chip-text" x="70" y="235" text-anchor="middle">MCU</text>
          ${cellMarkup}
          ${busBars}
          <path class="pack-lead pack-lead-pos" d="M ${lastX} 58 H 790"/>
          <path class="pack-lead pack-lead-neg" d="M ${firstX - 42} 222 H 184 V 238 H 790"/>
          <circle class="pack-terminal" cx="798" cy="58" r="5"/>
          <circle class="pack-terminal" cx="798" cy="238" r="5"/>
          <text class="pack-terminal-label" x="808" y="45">P+</text>
          <text class="pack-terminal-label" x="808" y="256">P−</text>
          <path class="pack-wire" d="M 802 58 H 842 M 930 58 H 980 V 88 M 980 136 V 238 H 802"/>
          <rect class="pack-switch-box" x="824" y="22" width="124" height="72" rx="10"/>
          <text class="pack-kicker" x="886" y="38" text-anchor="middle">主开关 SW</text>
          <circle class="pack-switch-terminal" cx="842" cy="58" r="4"/>
          <circle class="pack-switch-terminal" cx="930" cy="58" r="4"/>
          <line id="pack-switch-blade" class="pack-switch-blade" x1="842" y1="58" x2="930" y2="58"/>
          <text id="pack-switch-state" class="pack-switch-state" x="886" y="84" text-anchor="middle">--</text>
          <circle id="pack-load-circle" class="pack-load-circle" cx="980" cy="112" r="24"/>
          <text id="pack-load-glyph" class="pack-load-glyph" x="980" y="118" text-anchor="middle">放</text>
          <text id="pack-load-label" class="pack-load-label" x="980" y="157" text-anchor="middle">外部负载</text>
          <text id="pack-load-current" class="pack-load-current" x="980" y="175" text-anchor="middle">0.00 A</text>
          <path class="pack-flow pack-flow-discharge" d="M 802 58 H 980 V 86" marker-end="url(#pack-arrow)"/>
          <path class="pack-flow pack-flow-discharge" d="M 980 138 V 238 H 802" marker-end="url(#pack-arrow)"/>
          <path class="pack-flow pack-flow-charge" d="M 980 86 V 58 H 802" marker-end="url(#pack-arrow)"/>
          <path class="pack-flow pack-flow-charge" d="M 802 238 H 980 V 138" marker-end="url(#pack-arrow)"/>
          <path class="pack-flow-dots pack-flow-discharge" d="M 802 58 H 980 V 86"/>
          <path class="pack-flow-dots pack-flow-discharge" d="M 980 138 V 238 H 802"/>
          <path class="pack-flow-dots pack-flow-charge" d="M 980 86 V 58 H 802"/>
          <path class="pack-flow-dots pack-flow-charge" d="M 802 238 H 980 V 138"/>
          <g class="pack-spark">
            <path d="M 940 82 l 9 11 l -9 7 l 9 12"/>
            <path d="M 1020 86 l -9 11 l 9 7 l -9 12"/>
            <path d="M 962 62 l 5 13 l -8 1 l 9 13"/>
            <path d="M 998 62 l -5 13 l 8 1 l -9 13"/>
          </g>
        </svg>
      </div>`;
  }

  function updatePhysPack(frame) {
    const stage = $('phys-pack-stage');
    if (!stage || !frame) return;
    const cells = Array.isArray(frame.cellTrueV) ? frame.cellTrueV : [];
    if (stage.dataset.built !== '1' || stage.querySelectorAll('.pack-cell').length !== cells.length) {
      stage.innerHTML = buildPhysPackTemplate(frame);
      stage.dataset.built = '1';
    }
    const limits = frame.limits || {};
    const uvp = limits.uvpV ?? 3.0;
    const ovp = limits.ovpV ?? 4.2;
    const ot = limits.otC ?? 45.0;
    const ut = limits.utC ?? 0.0;
    const faults = frame.faults || [];
    const socs = frame.cellSoc || [];
    const temps = frame.cellTempC || [];
    const balancing = frame.balancing || [];
    const mode = frame.controls?.mode || 'discharge';
    const current = Number(frame.currentA) || 0;
    const switchClosed = !!frame.switchClosed;
    const pending = !!frame.switchCommanded !== switchClosed;
    const shortActive = !!frame.shortActive;
    const charging = mode === 'charge' && current < -0.02;
    const flowing = switchClosed && Math.abs(current) > 0.02;
    stage.dataset.flow = flowing ? (charging ? 'charge' : 'discharge') : 'none';
    stage.dataset.switch = pending ? 'pending' : switchClosed ? 'closed' : 'open';
    stage.dataset.faults = faults.join(',');
    stage.classList.toggle('is-flowing', flowing);
    stage.classList.toggle('is-charge', charging);
    stage.classList.toggle('is-short', shortActive);
    stage.classList.toggle('is-fault', faults.length > 0);
    stage.classList.toggle('is-open', !switchClosed);
    const flowSpeed = clamp(1.15 - Math.min(1.0, Math.abs(current) / 12) * 0.75, 0.35, 1.15);
    stage.style.setProperty('--pack-flow-dur', `${flowSpeed.toFixed(2)}s`);
    stage.querySelectorAll('.pack-flow-discharge').forEach((node) => node.classList.toggle('active', flowing && !charging));
    stage.querySelectorAll('.pack-flow-charge').forEach((node) => node.classList.toggle('active', flowing && charging));

    const stateEl = $('phys-pack-state');
    if (stateEl) {
      if (faults.length) {
        stateEl.textContent = `保护锁存 · ${frame.bmsStateName || '故障'}`;
        stateEl.className = 'pack-state-pill is-fault';
      } else if (shortActive) {
        stateEl.textContent = '外部短路';
        stateEl.className = 'pack-state-pill is-fault';
      } else {
        stateEl.textContent = frame.bmsStateName || '运行中';
        stateEl.className = `pack-state-pill${charging ? ' is-charge' : mode === 'rest' ? ' is-rest' : ''}`;
      }
    }
    const readingEl = $('phys-pack-reading');
    if (readingEl) {
      readingEl.textContent = `真实 SOC ${(frame.socTrue * 100).toFixed(1)}% · 端电压 ${frame.packV.toFixed(2)} V · 电流 ${current >= 0 ? '+' : ''}${current.toFixed(2)} A`;
    }

    const setText = (selector, text) => {
      const node = stage.querySelector(selector);
      if (node) node.textContent = text;
    };
    setText('#pack-case-sub', `总压 ${frame.packV.toFixed(2)} V`);
    setText('#pack-bms-state', frame.bmsStateName || '--');
    setText('#pack-bms-soc', `${(frame.socEst * 100).toFixed(1)}%`);
    const dtcs = Array.isArray(frame.dtcs) ? frame.dtcs : [];
    setText('#pack-bms-dtc', String(dtcs.length));
    const inj = frame.injections || {};
    const injCount = [
      !!inj.coolingLoss,
      Math.abs(inj.voltageSensorBiasV || 0) >= 0.005,
      Math.abs(inj.tempSensorBiasC || 0) >= 0.5,
      Math.abs(inj.currentZeroBiasA || 0) >= 0.05,
    ].filter(Boolean).length;
    setText('#pack-bms-inj', injCount ? `注入 ${injCount} 项` : '注入 无');
    const bmsBox = stage.querySelector('.pack-bms-box');
    if (bmsBox) bmsBox.classList.toggle('is-fault', faults.length > 0);

    const c = PACK_CELL_LAYOUT;
    const numericCells = cells.map((value) => Number(value) || 0);
    const minV = numericCells.length ? Math.min(...numericCells) : 0;
    const maxV = numericCells.length ? Math.max(...numericCells) : 0;
    const minIdx = numericCells.indexOf(minV);
    const maxIdx = numericCells.indexOf(maxV);
    const groups = stage.querySelectorAll('.pack-cell');
    groups.forEach((group, index) => {
      const value = numericCells[index] || 0;
      const soc = clamp(Number(socs[index]) || 0, 0, 1);
      const temp = Number(temps[index]) || 0;
      const low = value <= uvp + 1e-9;
      const high = value >= ovp - 1e-9;
      const tempHot = temp > ot + 1e-9;
      const tempCold = temp < ut - 1e-9;
      const danger = low || high || tempHot || tempCold;
      const bal = !!balancing[index];
      group.classList.toggle('is-danger', danger);
      group.classList.toggle('is-balance', bal);
      group.classList.toggle('is-min', index === minIdx);
      group.classList.toggle('is-max', index === maxIdx && maxIdx !== minIdx);
      group.classList.toggle('is-hot', tempHot || temp >= ot - 4);
      group.classList.toggle('is-cold', tempCold || temp <= ut + 3);
      const fill = group.querySelector('.pack-cell-fill');
      if (fill) {
        const fillH = Math.max(0, c.gaugeMax * soc);
        fill.setAttribute('y', String(c.gaugeBottom - fillH));
        fill.setAttribute('height', String(fillH));
      }
      const vEl = group.querySelector('.pack-cell-v');
      if (vEl) vEl.textContent = `${value.toFixed(3)} V`;
      const socEl = group.querySelector('.pack-cell-soc');
      if (socEl) socEl.textContent = `SOC ${(soc * 100).toFixed(1)}%`;
      const tempEl = group.querySelector('.pack-cell-temp');
      if (tempEl) {
        tempEl.textContent = `${temp.toFixed(1)} °C`;
        tempEl.classList.toggle('is-hot', tempHot || temp >= ot - 3);
        tempEl.classList.toggle('is-cold', tempCold);
      }
      const tagEl = group.querySelector('.pack-cell-tag');
      if (tagEl) {
        const tags = [];
        if (low) tags.push('欠压');
        if (high) tags.push('过压');
        if (tempHot) tags.push('过温');
        if (tempCold) tags.push('低温');
        if (bal) tags.push('均衡中');
        if (!tags.length) {
          if (index === minIdx) tags.push('最低');
          else if (index === maxIdx && maxIdx !== minIdx) tags.push('最高');
          else tags.push('正常');
        }
        tagEl.textContent = tags.join(' · ');
        tagEl.setAttribute('class', `pack-cell-tag${danger ? ' is-danger' : bal ? ' is-balance' : ''}`);
      }
    });

    const blade = stage.querySelector('#pack-switch-blade');
    if (blade) {
      if (switchClosed) {
        blade.setAttribute('x2', '930');
        blade.setAttribute('y2', '58');
      } else {
        blade.setAttribute('x2', pending ? '920' : '918');
        blade.setAttribute('y2', pending ? '44' : '36');
      }
    }
    const switchState = stage.querySelector('#pack-switch-state');
    if (switchState) {
      switchState.textContent = pending ? '动作中…' : switchClosed ? '接通' : '断开';
      switchState.setAttribute('class', `pack-switch-state ${switchClosed ? 'is-closed' : 'is-open'}`);
    }

    const loadCircle = stage.querySelector('#pack-load-circle');
    const glyph = stage.querySelector('#pack-load-glyph');
    const loadLabel = stage.querySelector('#pack-load-label');
    const loadCurrent = stage.querySelector('#pack-load-current');
    const rest = mode === 'rest' || Math.abs(current) <= 0.02;
    const loadTone = shortActive ? 'short' : charging ? 'charge' : rest ? 'rest' : 'discharge';
    if (loadCircle) loadCircle.setAttribute('class', `pack-load-circle is-${loadTone}`);
    if (glyph) {
      glyph.textContent = shortActive ? '短' : charging ? '充' : rest ? '停' : '放';
      glyph.setAttribute('class', `pack-load-glyph is-${loadTone}`);
    }
    if (loadLabel) {
      if (shortActive) loadLabel.textContent = '外部短路';
      else if (faults.length && !switchClosed) loadLabel.textContent = '已断开（保护锁存）';
      else if (charging) loadLabel.textContent = '充电机';
      else if (mode === 'rest') loadLabel.textContent = '静置（无负载）';
      else loadLabel.textContent = switchClosed ? '外部负载' : '已断开';
    }
    if (loadCurrent) loadCurrent.textContent = `${current >= 0 ? '+' : ''}${current.toFixed(2)} A`;
  }

  function renderPhysPack(frame) {
    updatePhysPack(frame);
  }

  function renderPhysicsDynamic(frame) {
    if (!frame) return;
    const pill = $('phys-state-pill');
    const faults = frame.faults || [];
    $('phys-time-label').textContent = `仿真时间 ${formatPhysClock(frame.timeS)}`;
    pill.textContent = faults.length ? `保护锁存 · ${frame.bmsStateName}` : frame.bmsStateName;
    pill.classList.toggle('is-fault', faults.length > 0);
    renderPhysStory(frame);
    renderPhysKpis(frame);
    renderPhysCells(frame);
    renderPhysPack(frame);
    renderPhysAnalog(frame);
    renderPhysDiagnostics(frame);
    renderPhysCharts();
    if (state.phys.eventsDirty) renderPhysEvents();
    updatePhysTransport();
    updateRunState();
    maybeCheckActiveLesson();
  }

  function renderPhysStory(frame) {
    const card = $('phys-story-card');
    if (!card) return;
    const limits = frame.limits || {};
    const uvp = limits.uvpV ?? 3.0;
    const ovp = limits.ovpV ?? 4.2;
    const ocp = limits.ocpA ?? 10.0;
    const scd = limits.scdA ?? 25.0;
    const ot = limits.otC ?? 45.0;
    const ut = limits.utC ?? 0.0;
    const cv = limits.cvV ?? 4.17;
    const faults = frame.faults || [];
    const cells = frame.cellTrueV || [];
    const temps = frame.cellTempC || [];
    let minV = cells.length ? Math.min(...cells) : 0;
    let maxV = cells.length ? Math.max(...cells) : 0;
    const minIdx = cells.length ? cells.indexOf(minV) : 0;
    const maxIdx = cells.length ? cells.indexOf(maxV) : 0;
    const minT = temps.length ? Math.min(...temps) : 0;
    const maxT = temps.length ? Math.max(...temps) : 0;
    const minTIdx = temps.length ? temps.indexOf(minT) : 0;
    const maxTIdx = temps.length ? temps.indexOf(maxT) : 0;
    const current = frame.currentA;
    const mode = frame.controls?.mode || 'discharge';
    const switchClosed = !!frame.switchClosed;
    const shortActive = !!frame.shortActive;
    const balancing = (frame.balancing || []).some(Boolean);
    const socPct = clamp(frame.socTrue * 100, 0, 100);
    const socEstPct = clamp(frame.socEst * 100, 0, 100);

    let tone = 'ok';
    let badge = '运行正常';
    let headline = '';
    let reason = '';
    let next = '';

    const faultNames = faults.map((code) => (PHYS_FAULT_META[code]?.name || code)).join('、');

    if (faults.length) {
      tone = 'danger';
      badge = faults.length > 1 ? `保护已锁存 · ${faults.length} 项` : (PHYS_FAULT_META[faults[0]]?.name || faults[0]);
      const switchNote = switchClosed
        ? (frame.switchCommanded ? '开关仍保持接通。' : '开关命令已撤销，约 30 ms 后实际断开。')
        : '开关已实际断开，电流为 0。';
      if (faults.includes('SCD')) {
        headline = `短路电流瞬间超过 ${scd.toFixed(0)} A，短路保护（SCD）立即锁存 → ${switchClosed ? '即将断开开关' : '开关已断开'}。`;
        reason = `短路电流由电池内阻和短路电阻决定；SCD 不做去抖等待，检测到超过 ${scd.toFixed(0)} A 立即动作并锁存。${switchNote}`;
        next = '点「重新开始」复位开关和保护；用 1× 速度可以回看短路瞬间。';
      } else if (faults.includes('OCP')) {
        headline = `放电电流曾超过 ${ocp.toFixed(0)} A 并持续 0.2 秒，过流保护（OCP）锁存 → ${switchClosed ? '即将断开开关' : '开关已断开'}。`;
        reason = `规则：放电电流大于 ${ocp.toFixed(0)} A 且连续保持 0.2 秒，OCP 锁存。${switchNote}`;
        next = '点「重新开始」复位；把设定电流降到 10 A 以下就不会触发 OCP。';
      } else if (faults.includes('UVP')) {
        headline = `最低一节电芯曾连续 0.2 秒低于 ${uvp.toFixed(2)} V，欠压保护（UVP）锁存 → ${switchClosed ? '即将断开开关' : '开关已断开'}。`;
        reason = `规则：最低电芯不高于 ${uvp.toFixed(2)} V 且持续 0.2 秒，UVP 锁存；串联电池包里最弱的一节会先到线。现在最低端电压回升到 ${minV.toFixed(3)} V，但锁存不会自动恢复；${switchNote}`;
        next = '点「重新开始」复位；其余电芯还有电，但整包已经被欠压保护停下来了。';
      } else if (faults.includes('OVP')) {
        headline = `最高一节电芯曾达到 ${ovp.toFixed(2)} V 并持续 0.2 秒，过压保护（OVP）锁存 → ${switchClosed ? '即将断开开关' : '开关已断开'}。`;
        reason = `规则：最高电芯达到 ${ovp.toFixed(2)} V 并持续 0.2 秒，OVP 锁存。现在最高端电压回落到 ${maxV.toFixed(3)} V，但锁存不会自动恢复；${switchNote}`;
        next = '点「重新开始」复位；正常充电会在 4.17 V 左右转恒压，避免走到过压线。';
      } else if (faults.includes('OT')) {
        headline = `电芯温度曾超出 ${ut.toFixed(0)}–${ot.toFixed(0)} °C 并持续 0.2 秒，温度保护（OT）锁存 → ${switchClosed ? '即将断开开关' : '开关已断开'}。`;
        reason = `规则：任一电芯温度高于 ${ot.toFixed(0)} °C 或低于 ${ut.toFixed(0)} °C 持续 0.2 秒，OT 锁存。现在温度回到 ${minT.toFixed(1)}–${maxT.toFixed(1)} °C，但锁存不会自动恢复；${switchNote}`;
        next = '点「重新开始」复位；降低环境温度或减小电流可以避免温度越界。';
      } else {
        const meta = PHYS_FAULT_META[faults[0]];
        headline = `${meta?.title || `保护动作（${faultNames}）`}${switchClosed ? '，开关即将断开。' : '，开关已断开。'}`;
        reason = `${meta?.detail || '保护已锁存。'}${switchNote}`;
        next = '点「重新开始」复位。';
      }
    } else if (shortActive) {
      tone = 'danger';
      badge = '外部短路中';
      headline = `外部短路！电流猛冲到 ${current.toFixed(1)} A，端电压被拉到 ${frame.packV.toFixed(2)} V，保护马上动作。`;
      reason = '短路电阻只有 20 mΩ，电流由电池内阻和短路电阻决定；端电压 = 电流 × 短路电阻，所以电压瞬间塌陷。';
      next = '下一拍短路保护（SCD）会立即断开开关并锁存。';
    } else if (minV <= uvp || maxV >= ovp) {
      tone = 'danger';
      badge = '保护计时中';
      if (minV <= uvp) {
        headline = `${minIdx + 1} 号电芯只有 ${minV.toFixed(3)} V，已经碰到 ${uvp.toFixed(2)} V 欠压线，还在等 0.2 秒去抖确认。`;
        reason = '规则：越线要连续保持 0.2 秒才会真的动作；这期间如果电压回到 3.00 V 以上，计时就清零。';
        next = '如果 0.2 秒内没有回升，欠压保护会锁存并断开开关。';
      } else {
        headline = `${maxIdx + 1} 号电芯达到 ${maxV.toFixed(3)} V，碰到 ${ovp.toFixed(2)} V 过压线，正在等 0.2 秒去抖确认。`;
        reason = '规则：越线要连续保持 0.2 秒才会动作；电压回到 4.20 V 以下计时清零。';
        next = '如果持续越线，过压保护会锁存并断开开关。';
      }
    } else if (maxT > ot || minT < ut) {
      tone = 'danger';
      badge = '温度越界计时中';
      const hot = maxT > ot;
      headline = `${hot ? `${maxTIdx + 1} 号电芯` : `${minTIdx + 1} 号电芯`}温度 ${hot ? maxT.toFixed(1) : minT.toFixed(1)} °C，超出 ${ut.toFixed(0)}–${ot.toFixed(0)} °C 范围，正在等 0.2 秒确认。`;
      reason = '规则：温度越界必须连续保持 0.2 秒才触发 OT；如果回到范围内，计时清零。';
      next = '如果持续越界，温度保护会锁存并断开开关。';
    } else if (!switchClosed) {
      tone = 'warn';
      badge = '开关断开';
      headline = frame.switchCommanded ? '开关正在按命令动作，马上接通（动作延迟约 30 ms）。' : '开关当前断开，电流为 0。';
      reason = '开关从命令到实际位置有约 30 ms 的机械延迟；命令和反馈不一致时会出现短暂过渡。';
      next = '等待下一拍开关反馈稳定。';
    } else if (balancing) {
      tone = 'ok';
      badge = '充电均衡中';
      headline = `正在充电均衡：最高的一节 ${maxV.toFixed(3)} V，最低的 ${minV.toFixed(3)} V，BMS 正在把高电量电芯旁路掉一点电流。`;
      reason = '均衡条件：充电中、最高电芯 ≥ 4.05 V，且最高与最低相差 ≥ 0.025 V；旁路电流约 0.15 A，让各节电量慢慢对齐。';
      next = '继续充电：电量接近满时充电电流会自动减小，避免过充。';
    } else if (mode === 'charge') {
      tone = 'ok';
      const absI = Math.abs(current);
      const setpoint = Math.abs(frame.currentSetpointA ?? 0);
      const tapering = absI < Math.max(0.05, setpoint - 0.08);
      if (absI < 0.03) {
        badge = '充电完成 · 恒压保持';
        headline = `充电电流已经降到 ${absI.toFixed(2)} A，电芯电压维持在 ${maxV.toFixed(3)} V 左右，电量 ${socPct.toFixed(1)}%。`;
        reason = `恒压阶段电压停在 ${cv.toFixed(2)} V 限值附近，电流越来越小；真实充电器看到电流低于截止值就会结束充电。`;
        next = '电池已经接近满电；切到放电或静置可以看到电压慢慢回落。';
      } else if (tapering) {
        badge = '恒压充电';
        headline = `充电进入恒压（CV）阶段：电流已经自动收小到 ${absI.toFixed(2)} A，电量 ${socPct.toFixed(1)}%。`;
        reason = `充电时电流为负；电压接近 ${cv.toFixed(2)} V 时自动转恒压，电流越来越小，不会硬冲到 ${ovp.toFixed(2)} V。`;
        next = '电流会继续往 0 靠，电量接近 100%；这时不需要外部干预。';
      } else {
        badge = '恒流充电';
        headline = `正在恒流充电：电流 ${absI.toFixed(2)} A，电量 ${socPct.toFixed(1)}%，4 节电芯都在安全范围。`;
        reason = `充电时电流为负；电压接近 ${cv.toFixed(2)} V 时自动转恒压，电流越来越小，不会硬冲到 ${ovp.toFixed(2)} V。`;
        next = '电量慢慢上升；某一节先到 4.05 V 且压差超过 25 mV 时会开始均衡。';
      }
    } else if (mode === 'discharge' && current > 0.02) {
      tone = 'ok';
      badge = '正在放电';
      const drop = frame.packOcvV - frame.packV;
      headline = `正在稳定放电：电流 ${current.toFixed(2)} A，真实电量 ${socPct.toFixed(2)}%，4 节电芯都在安全范围。`;
      reason = `端电压 = 开路电压 − 电流×内阻 − 极化电压；现在整包内阻和极化一共压低了 ${drop.toFixed(3)} V，所以端电压比开路电压低。`;
      next = maxT > ot - 5
        ? `温度最高 ${maxT.toFixed(1)} °C，已经接近 ${ot.toFixed(0)} °C 过温线；继续放电发热会更多。`
        : `最低的是 ${minIdx + 1} 号电芯 ${minV.toFixed(3)} V，离 ${uvp.toFixed(2)} V 欠压线还有 ${(minV - uvp).toFixed(3)} V。`;
    } else if (mode === 'rest' || Math.abs(current) < 0.02) {
      tone = 'ok';
      badge = '静置回弹';
      headline = `现在静置：电流为 0，端电压 ${frame.packV.toFixed(2)} V 正在向开路电压 ${frame.packOcvV.toFixed(2)} V 慢慢回弹。`;
      reason = '没有电流后 R0 上的瞬间压降立刻消失，RC 极化电压按 τ≈38 s 指数衰减；温度也会慢慢向环境温度靠拢。';
      next = `最低 ${minIdx + 1} 号电芯 ${minV.toFixed(3)} V；如果重新接通负载，端电压会再次瞬间掉一截。`;
    } else {
      tone = 'ok';
      badge = frame.bmsStateName || '运行中';
      headline = `电池组处于「${frame.bmsStateName || '运行'}」状态。`;
      reason = 'BMS 正在根据电压、电流和温度实时判断状态。';
      next = `真实电量 ${socPct.toFixed(2)}%，继续观察电压和温度的变化。`;
    }

    const voltageOk = minV > uvp && maxV < ovp;
    const tempOk = minT >= ut && maxT <= ot;
    const currentOk = current <= ocp;
    const voltageGood = voltageOk && !faults.includes('UVP') && !faults.includes('OVP');
    const tempGood = tempOk && !faults.includes('OT');
    const currentGood = currentOk && !faults.includes('OCP') && !faults.includes('SCD');
    let voltageText;
    if (faults.includes('UVP')) voltageText = `曾低于 ${uvp.toFixed(2)} V · UVP 已锁存`;
    else if (faults.includes('OVP')) voltageText = `曾达到 ${ovp.toFixed(2)} V · OVP 已锁存`;
    else voltageText = voltageOk ? `电压合格 ${minV.toFixed(2)}–${maxV.toFixed(2)} V` : `电压越线 ${minV.toFixed(3)} V`;
    let tempText;
    if (faults.includes('OT')) tempText = `曾超出 ${ut.toFixed(0)}–${ot.toFixed(0)} °C · OT 已锁存`;
    else tempText = tempOk ? `温度合格 ${minT.toFixed(1)}–${maxT.toFixed(1)} °C` : `温度越界 ${minT.toFixed(1)}–${maxT.toFixed(1)} °C`;
    let currentText;
    if (faults.includes('SCD')) currentText = `曾发生短路 · SCD 已锁存`;
    else if (faults.includes('OCP')) currentText = `曾超过 ${ocp.toFixed(0)} A · OCP 已锁存`;
    else currentText = currentOk ? `电流 ${current.toFixed(2)} A` : `过流 ${current.toFixed(2)} A`;
    const checks = [
      { ok: voltageGood, text: voltageText },
      { ok: tempGood, text: tempText },
      { ok: currentGood, text: currentText },
      { ok: switchClosed, text: switchClosed ? '开关接通' : '开关断开' },
      { ok: faults.length === 0, text: faults.length === 0 ? '没有保护动作' : `${faultNames} 已锁存` },
    ];
    const clock = formatPhysClock(frame.timeS);
    card.className = `panel story-panel tone-${tone}`;
    card.innerHTML = `
      <div class="story-top">
        <span class="story-badge">${esc(badge)}</span>
        <span class="story-time">t = ${esc(clock)} · ${esc(frame.presetName)}</span>
      </div>
      <h2 class="story-headline">${esc(headline)}</h2>
      <p class="story-reason">${esc(reason)}</p>
      <div class="story-checks">
        ${checks.map((item) => `<span class="check ${item.ok ? 'ok' : 'bad'}"><b>${item.ok ? '✓' : '✗'}</b>${esc(item.text)}</span>`).join('')}
        <span class="check decision ${switchClosed ? 'ok' : 'bad'}">→ 开关${switchClosed ? '接通' : '断开'}</span>
      </div>
      <div class="story-foot">
        <div class="story-next">
          <div class="story-next-label">接下来</div>
          <div class="story-next-text">${esc(next)}</div>
        </div>
        <div class="story-side">
          <div class="story-charge phys-story-charge">真实 ${socPct.toFixed(2)}% · BMS 估算 ${socEstPct.toFixed(2)}%</div>
          <button class="story-book-btn" type="button" data-open-phys-book="${esc(frame.primaryBook)}">去书里看相关章节 →</button>
        </div>
      </div>`;
  }

  function renderPhysKpis(frame) {
    const limits = frame.limits || {};
    const uvp = limits.uvpV ?? 3.0;
    const ovp = limits.ovpV ?? 4.2;
    const ocp = limits.ocpA ?? 10.0;
    const ot = limits.otC ?? 45.0;
    const ut = limits.utC ?? 0.0;
    const cells = frame.cellTrueV || [];
    const minV = cells.length ? Math.min(...cells) : 0;
    const maxV = cells.length ? Math.max(...cells) : 0;
    const minIdx = cells.length ? cells.indexOf(minV) : 0;
    const socPct = clamp(frame.socTrue * 100, 0, 100);
    const pending = !!frame.switchCommanded !== !!frame.switchClosed;
    const switchTone = frame.switchClosed ? (frame.switchCommanded ? 'ok' : 'warn') : 'danger';
    const minLow = minV <= uvp;
    const tempBad = frame.tempMaxC > ot || frame.tempMinC < ut;
    const currentOver = frame.currentA > ocp;
    const controlMode = frame.controls?.mode || 'discharge';
    const setpointText = Math.abs(frame.currentSetpointA).toFixed(1);
    let currentSub;
    if (controlMode === 'charge') {
      currentSub = Math.abs(frame.currentA) < 0.03
        ? '恒压保持 · 电流接近 0'
        : `充电中 · 设定 ${setpointText} A`;
    } else if (controlMode === 'discharge') {
      currentSub = frame.switchClosed
        ? `放电中 · 设定 ${setpointText} A`
        : '开关断开 · 电流 0';
    } else {
      currentSub = `静置 · 设定 ${setpointText} A`;
    }

    const cards = [
      {
        label: '开关状态',
        code: 'switch',
        value: frame.switchClosed ? '已接通' : '已断开',
        tone: switchTone,
        sub: `命令${frame.switchCommanded ? '接通' : '断开'} · 反馈${frame.switchClosed ? '闭合' : '断开'}${pending ? ' · 动作中' : ''}`,
      },
      {
        label: '真实电量 SOC',
        code: 'soc_true',
        value: `${socPct.toFixed(2)}<small>%</small>`,
        tone: 'neutral',
        sub: `<span class="nb">BMS 估算 ${(frame.socEst * 100).toFixed(2)}%</span> · <span class="nb">误差 ${physSigned(frame.socError * 100)}%</span>`,
        bar: socPct,
      },
      {
        label: '电池组总电压',
        code: 'pack_v',
        value: `${frame.packV.toFixed(2)}<small>V</small>`,
        tone: minLow ? 'warn' : 'neutral',
        sub: (() => {
          const gap = frame.packOcvV - frame.packV;
          const gapText = gap > 0.0005
            ? `压降 ${gap.toFixed(3)} V`
            : gap < -0.0005
              ? `高于开路 ${Math.abs(gap).toFixed(3)} V`
              : '与开路电压持平';
          return `<span class="nb">开路 ${frame.packOcvV.toFixed(2)} V</span> · <span class="nb">${gapText}</span>`;
        })(),
      },
      {
        label: '最低一节电芯',
        code: 'min_v',
        value: `${minV.toFixed(3)}<small>V</small>`,
        tone: minLow ? 'danger' : 'neutral',
        sub: `<span class="nb">${minIdx + 1} 号电芯</span> · <span class="nb">最高 ${maxV.toFixed(3)} V</span> · <span class="nb">安全线 ${uvp.toFixed(2)}–${ovp.toFixed(2)} V</span>`,
      },
      {
        label: '实际电流',
        code: 'current_a',
        value: `${frame.currentA > 0.005 ? '+' : ''}${frame.currentA.toFixed(2)}<small>A</small>`,
        tone: currentOver ? 'danger' : 'neutral',
        sub: currentSub,
      },
      {
        label: '电芯温度',
        code: 'temp_c',
        value: `${frame.tempMaxC.toFixed(1)}<small>°C</small>`,
        tone: tempBad ? 'danger' : 'neutral',
        sub: `<span class="nb">最低 ${frame.tempMinC.toFixed(1)} °C</span> · <span class="nb">环境 ${frame.ambientC.toFixed(1)} °C</span> · <span class="nb">发热 ${frame.heatW.toFixed(2)} W</span>`,
      },
    ];
    $('phys-kpi-grid').innerHTML = cards.map((card) => `
      <div class="kpi ${card.tone}">
        <div class="kpi-top">
          <span class="kpi-label">${card.label}</span>
          <span class="kpi-code">${card.code}</span>
        </div>
        <div class="kpi-value">${card.value}</div>
        <div class="kpi-sub">${card.sub}</div>
        ${card.bar != null ? `<div class="kpi-bar"><span style="width:${card.bar.toFixed(2)}%"></span></div>` : ''}
      </div>`).join('');
  }

  function renderPhysCells(frame) {
    const grid = $('phys-cells-grid');
    if (!grid) return;
    const limits = frame.limits || {};
    const uvp = limits.uvpV ?? 3.0;
    const ovp = limits.ovpV ?? 4.2;
    const ot = limits.otC ?? 45.0;
    const ut = limits.utC ?? 0.0;
    const cells = frame.cellTrueV || [];
    const minV = cells.length ? Math.min(...cells) : 0;
    const maxV = cells.length ? Math.max(...cells) : 0;
    const minIdx = cells.indexOf(minV);
    const maxIdx = cells.indexOf(maxV);
    const balancingCount = (frame.balancing || []).filter(Boolean).length;
    $('phys-cell-note').textContent = balancingCount
      ? `4S · 2 Ah · ${balancingCount} 节均衡中`
      : '4S · 2 Ah';

    grid.innerHTML = cells.map((value, index) => {
      const ocv = frame.cellOcvV?.[index] ?? value;
      const temp = frame.cellTempC?.[index] ?? 0;
      const soc = (frame.cellSoc?.[index] ?? 0) * 100;
      const low = value <= uvp;
      const high = value >= ovp;
      const tempBad = temp > ot || temp < ut;
      const danger = low || high || tempBad;
      const tags = [];
      if (low) tags.push('<span class="cell-tag danger">低于 3.00 V</span>');
      if (high) tags.push('<span class="cell-tag danger">高于 4.20 V</span>');
      if (tempBad) tags.push(`<span class="cell-tag danger">${temp > ot ? '过温' : '低温'}</span>`);
      if (index === minIdx) tags.push('<span class="cell-tag min">最低</span>');
      if (index === maxIdx && maxIdx !== minIdx) tags.push('<span class="cell-tag max">最高</span>');
      if (frame.balancing?.[index]) tags.push('<span class="cell-tag balance">均衡中</span>');
      const pct = clamp(((value - 2.8) / (4.2 - 2.8)) * 100, 0, 100);
      const classes = ['cell-card'];
      if (danger) classes.push('is-danger');
      if (index === minIdx && !danger) classes.push('is-min');
      return `
        <div class="${classes.join(' ')}">
          <div class="cell-head">
            <span class="cell-name">电芯 ${index + 1}</span>
            <span class="cell-tags">${tags.join('')}</span>
          </div>
          <div class="cell-voltage ${danger ? 'danger' : ''}">${value.toFixed(3)}<span>V</span></div>
          <div class="cell-track">
            <div class="cell-fill" style="width:${pct.toFixed(1)}%"></div>
            <div class="cell-marker uv" style="left:14.3%" title="欠压阈值 3.00 V"></div>
            <div class="cell-marker ov" style="left:100%" title="过压阈值 4.20 V"></div>
          </div>
          <div class="cell-scale"><span>2.80</span><span>3.00</span><span>4.20 V</span></div>
          <div class="cell-meta">
            <span>OCV <b>${ocv.toFixed(3)} V</b></span>
            <span>端压差 <b>${physSigned(value - ocv, 3)} V</b></span>
            <span>SOC <b>${soc.toFixed(1)}%</b></span>
            <span>温度 <b>${temp.toFixed(1)} °C</b></span>
          </div>
        </div>`;
    }).join('');
  }

  function renderPhysEvents() {
    const list = $('phys-event-list');
    state.phys.eventsDirty = false;
    if (!list) return;
    const events = state.phys.events;
    $('phys-event-count').textContent = `${events.length} 个事件`;
    if (!events.length) {
      list.innerHTML = '<div class="events-empty">仿真刚刚开始，事件会实时出现在这里。</div>';
      return;
    }
    list.innerHTML = events.map((ev) => `
      <div class="event-item reached kind-${esc(ev.kind || 'info')}">
        <span class="event-time">${esc(formatPhysEventTime(ev.time))}</span>
        <span class="event-dot"></span>
        <span class="event-content">
          <span class="event-title">${esc(ev.title)}</span>
          <span class="event-detail">${esc(ev.detail)}</span>
        </span>
      </div>`).join('');
  }

  function renderPhysChart(container, options) {
    if (!container) return;
    if (state.phys.hover && state.phys.hover.id === container.id) return;
    const hist = state.phys.history;
    if (!hist || !hist.length) {
      container._physChart = null;
      container.innerHTML = '<div class="chart-empty">等待仿真开始…</div>';
      return;
    }
    const lane = options.lane || null;
    const W = 680;
    const H = lane ? 240 : 232;
    const L = 54;
    const R = 18;
    const T = 20;
    const plotW = W - L - R;
    const plotBottom = lane ? 172 : H - 36;
    const plotH = plotBottom - T;
    const laneTop = 184;
    const laneH = 11;
    const xLabelY = lane ? 222 : 214;

    const values = [];
    (options.series || []).forEach((series) => {
      (series.values || []).forEach((value) => {
        if (Number.isFinite(value)) values.push(value);
      });
    });
    if (!values.length) {
      container._physChart = null;
      container.innerHTML = '<div class="chart-empty">等待仿真数据…</div>';
      return;
    }
    let rawMin = Math.min(...values);
    let rawMax = Math.max(...values);
    if (options.includeZero) {
      rawMin = Math.min(rawMin, 0);
      rawMax = Math.max(rawMax, 0);
    }
    (options.includeValues || []).forEach((value) => {
      if (!Number.isFinite(value)) return;
      rawMin = Math.min(rawMin, value);
      rawMax = Math.max(rawMax, value);
    });
    const pad = Math.max(options.minPad ?? 0.03, (rawMax - rawMin) * 0.14);
    const domain = niceDomain(rawMin - pad, rawMax + pad, 4);
    if (!domain) return;

    const t0 = hist[0].t;
    const t1 = hist[hist.length - 1].t;
    const span = Math.max(0, t1 - t0);
    const tx = t1 > t0 ? linearScale(t0, t1, L, L + plotW) : () => L + plotW / 2;
    const ty = linearScale(domain.lo, domain.hi, plotBottom, T);
    const tickBottom = lane ? laneTop + laneH : plotBottom;

    const svg = [];
    svg.push(`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(options.aria || options.axisTitle || '仿真曲线')}">`);

    domain.ticks.forEach((value) => {
      const y = ty(value);
      if (y < T - 1 || y > plotBottom + 1) return;
      svg.push(`<line class="grid-line" x1="${L}" y1="${y.toFixed(1)}" x2="${L + plotW}" y2="${y.toFixed(1)}"/>`);
      svg.push(`<text class="axis-label" x="${L - 8}" y="${(y + 3.5).toFixed(1)}" text-anchor="end">${formatTickValue(value, domain.step)}${options.ySuffix || ''}</text>`);
    });

    if (t1 <= t0) {
      const x = L + plotW / 2;
      svg.push(`<line class="grid-line" x1="${x.toFixed(1)}" y1="${T}" x2="${x.toFixed(1)}" y2="${tickBottom}"/>`);
      svg.push(`<text class="axis-label" x="${x.toFixed(1)}" y="${xLabelY}" text-anchor="middle">${physTickLabel(t0, 0)}</text>`);
    } else {
      const count = 5;
      for (let i = 0; i < count; i += 1) {
        const t = t0 + (span * i) / (count - 1);
        const x = tx(t);
        const anchor = i === 0 ? 'start' : i === count - 1 ? 'end' : 'middle';
        svg.push(`<line class="grid-line" x1="${x.toFixed(1)}" y1="${T}" x2="${x.toFixed(1)}" y2="${tickBottom}"/>`);
        svg.push(`<text class="axis-label" x="${x.toFixed(1)}" y="${xLabelY}" text-anchor="${anchor}">${physTickLabel(t, span)}</text>`);
      }
    }

    svg.push(`<line class="axis-line" x1="${L}" y1="${T}" x2="${L}" y2="${plotBottom}"/>`);
    svg.push(`<line class="axis-line" x1="${L}" y1="${plotBottom}" x2="${L + plotW}" y2="${plotBottom}"/>`);
    svg.push(`<text class="axis-title" x="${L}" y="11" text-anchor="start">${esc(options.axisTitle || '')}</text>`);

    (options.thresholds || []).forEach((threshold, index) => {
      const value = threshold.value;
      if (!Number.isFinite(value) || value < domain.lo || value > domain.hi) return;
      const y = ty(value);
      const onRight = index % 2 === 0;
      const labelX = onRight ? L + plotW - 2 : L + 4;
      const anchor = onRight ? 'end' : 'start';
      svg.push(`<line class="threshold-line" x1="${L}" y1="${y.toFixed(1)}" x2="${L + plotW}" y2="${y.toFixed(1)}" style="stroke:${threshold.color}"/>`);
      svg.push(`<text class="threshold-label" x="${labelX}" y="${(y - 4).toFixed(1)}" text-anchor="${anchor}" style="fill:${threshold.color}">${esc(threshold.label)}</text>`);
    });

    if (lane) {
      svg.push(`<rect class="lane-bg" x="${L}" y="${laneTop}" width="${plotW}" height="${laneH}" rx="3"/>`);
      svg.push(`<text class="lane-label" x="${L - 8}" y="${laneTop + 9}" text-anchor="end">开关</text>`);
      const n = hist.length;
      for (let i = 0; i < n; i += 1) {
        let x0;
        let x1;
        if (n === 1) {
          const center = L + plotW / 2;
          x0 = center - 5;
          x1 = center + 5;
        } else {
          const xc = tx(hist[i].t);
          const prevX = i > 0 ? tx(hist[i - 1].t) : xc;
          const nextX = i < n - 1 ? tx(hist[i + 1].t) : xc;
          const left = i > 0 ? (prevX + xc) / 2 : xc - (nextX - xc) / 2;
          const right = i < n - 1 ? (xc + nextX) / 2 : xc + (xc - prevX) / 2;
          x0 = clamp(left, L, L + plotW) + 0.5;
          x1 = clamp(right, L, L + plotW) - 0.5;
        }
        const width = Math.max(0.8, x1 - x0);
        svg.push(`<rect class="state-block ${lane[i].switchClosed ? 'on' : 'off'}" x="${x0.toFixed(1)}" y="${laneTop}" width="${width.toFixed(1)}" height="${laneH}" rx="2"/>`);
      }
    }

    (options.series || []).forEach((series) => {
      let d = '';
      let started = false;
      let lastPoint = null;
      (series.values || []).forEach((value, index) => {
        if (!Number.isFinite(value) || !hist[index]) {
          started = false;
          return;
        }
        const x = tx(hist[index].t);
        const y = ty(value);
        d += `${started ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)} `;
        started = true;
        lastPoint = { x, y };
      });
      if (!d) return;
      const styleParts = [];
      if (series.color) styleParts.push(`stroke:${series.color}`);
      if (series.width) styleParts.push(`stroke-width:${series.width}`);
      let attrs = '';
      if (styleParts.length) attrs += ` style="${styleParts.join(';')}"`;
      if (series.dashed) attrs += ' stroke-dasharray="5 4"';
      svg.push(`<path class="chart-line${series.cls ? ` ${series.cls}` : ''}" d="${d.trim()}"${attrs}/>`);
      if (lastPoint) {
        const dotClass = `point-dot${series.cls ? ` ${series.cls}` : ''}`;
        const dotStyle = series.color ? ` style="fill:${series.color}"` : '';
        svg.push(`<circle class="${dotClass}" cx="${lastPoint.x.toFixed(1)}" cy="${lastPoint.y.toFixed(1)}" r="3.1"${dotStyle}/>`);
      }
    });

    svg.push('</svg>');
    container._physChart = {
      W,
      H,
      L,
      plotW,
      T,
      plotBottom,
      hist: hist.slice(),
    };
    container.innerHTML = svg.join('');
  }

  function renderPhysCharts() {
    const hist = state.phys.history || [];
    const frame = state.phys.frame;
    if (!hist.length || !frame) {
      ['phys-voltage-chart', 'phys-soc-chart', 'phys-current-chart', 'phys-temp-chart'].forEach((id) => {
        const el = $(id);
        if (el) el.innerHTML = '<div class="chart-empty">等待仿真开始…</div>';
      });
      return;
    }
    const limits = frame.limits || {};
    const uvp = limits.uvpV ?? 3.0;
    const ovp = limits.ovpV ?? 4.2;
    const ocp = limits.ocpA ?? 10.0;
    const scd = limits.scdA ?? 25.0;
    const ot = limits.otC ?? 45.0;
    const ut = limits.utC ?? 0.0;

    const cellValues = [];
    hist.forEach((h) => (h.cells || []).forEach((value) => {
      if (Number.isFinite(value)) cellValues.push(value);
    }));
    if (cellValues.length) {
      const vMin = Math.min(...cellValues);
      const vMax = Math.max(...cellValues);
      const includeV = [];
      const thresholds = [];
      if (vMin <= uvp + 0.10) {
        includeV.push(uvp);
        thresholds.push({ value: uvp, color: '#d97706', label: `欠压线 ${uvp.toFixed(2)} V` });
      }
      if (vMax >= ovp - 0.10) {
        includeV.push(ovp);
        thresholds.push({ value: ovp, color: '#dc2626', label: `过压线 ${ovp.toFixed(2)} V` });
      }
      renderPhysChart($('phys-voltage-chart'), {
        axisTitle: '电芯端电压 / V',
        aria: '4 节电芯端电压曲线',
        series: [0, 1, 2, 3].map((index) => ({
          values: hist.map((h) => h.cells?.[index] ?? NaN),
          cls: `c${index + 1}`,
        })),
        thresholds,
        includeValues: includeV,
        minPad: 0.025,
      });
    }

    renderPhysChart($('phys-soc-chart'), {
      axisTitle: '剩余电量 / %',
      aria: '真实 SOC 与 BMS 估算对比曲线',
      ySuffix: '%',
      series: [
        { values: hist.map((h) => h.socTrue * 100), color: 'var(--accent)', width: 2.3 },
        { values: hist.map((h) => h.socEst * 100), color: '#2563eb', width: 2.0, dashed: true },
      ],
      lane: hist.map((h) => ({ switchClosed: !!h.switchClosed })),
      minPad: 0.02,
    });

    const currents = hist.map((h) => h.current);
    const cMax = Math.max(...currents);
    const includeC = [];
    const currentThresholds = [];
    if (cMax >= ocp - 1.5) {
      includeC.push(ocp);
      currentThresholds.push({ value: ocp, color: '#d97706', label: `过流 ${ocp.toFixed(0)} A` });
    }
    if (cMax >= scd - 5 || (frame.faults || []).includes('SCD')) {
      includeC.push(scd);
      currentThresholds.push({ value: scd, color: '#dc2626', label: `短路 ${scd.toFixed(0)} A` });
    }
    renderPhysChart($('phys-current-chart'), {
      axisTitle: '电流 / A（放电为正）',
      aria: '电池组实际电流曲线',
      series: [{ values: currents, color: '#b45309', width: 2.2 }],
      includeZero: true,
      includeValues: includeC,
      thresholds: currentThresholds,
      minPad: 0.15,
    });

    const tempValues = [];
    hist.forEach((h) => {
      (h.temps || []).forEach((value) => {
        if (Number.isFinite(value)) tempValues.push(value);
      });
      if (Number.isFinite(h.ambient)) tempValues.push(h.ambient);
    });
    if (tempValues.length) {
      const tMin = Math.min(...tempValues);
      const tMax = Math.max(...tempValues);
      const includeT = [];
      if (tMin <= ut + 3) includeT.push(ut);
      if (tMax >= ot - 4) includeT.push(ot);
      renderPhysChart($('phys-temp-chart'), {
        axisTitle: '温度 / °C',
        aria: '4 节电芯温度与环境温度曲线',
        series: [
          ...[0, 1, 2, 3].map((index) => ({
            values: hist.map((h) => h.temps?.[index] ?? NaN),
            cls: `c${index + 1}`,
          })),
          { values: hist.map((h) => h.ambient), color: '#94a3b8', width: 1.5, dashed: true },
        ],
        thresholds: [
          { value: ot, color: '#dc2626', label: `过温 ${ot.toFixed(0)} °C` },
          { value: ut, color: '#2563eb', label: `低温 ${ut.toFixed(0)} °C` },
        ],
        includeValues: includeT,
        minPad: 0.4,
      });
    }
  }

  // ---------- physics chart hover inspection ----------

  function clearPhysHover() {
    state.phys.hover = null;
    PHYS_CHART_IDS.forEach((id) => {
      const container = $(id);
      if (!container) return;
      container.querySelectorAll('.phys-hover-line, .phys-hover-tip').forEach((node) => node.remove());
    });
  }

  function ensurePhysHoverOverlay(container) {
    let line = container.querySelector('.phys-hover-line');
    let tip = container.querySelector('.phys-hover-tip');
    if (!line) {
      line = document.createElement('div');
      line.className = 'phys-hover-line';
      container.appendChild(line);
    }
    if (!tip) {
      tip = document.createElement('div');
      tip.className = 'phys-hover-tip';
      container.appendChild(tip);
    }
    return { line, tip };
  }

  function physHoverRow(label, value) {
    return `<div class="phys-hover-row"><span>${esc(label)}</span><b>${esc(value)}</b></div>`;
  }

  function physHoverContent(id, row) {
    const hint = '<div class="phys-hover-hint">悬停冻结本图 · 移开鼠标恢复刷新</div>';
    const time = `<div class="phys-hover-head">t = ${esc(formatPhysClock(row.t))}</div>`;
    const num = (value, digits, unit) => `${Number.isFinite(value) ? value.toFixed(digits) : '—'}${unit}`;
    if (id === 'phys-voltage-chart') {
      return `${time}${[0, 1, 2, 3].map((i) => physHoverRow(`电芯 ${i + 1}`, num(row.cells?.[i], 3, ' V'))).join('')}${hint}`;
    }
    if (id === 'phys-soc-chart') {
      const trueSoc = row.socTrue * 100;
      const estSoc = row.socEst * 100;
      return `${time}${physHoverRow('真实 SOC', num(trueSoc, 2, '%'))}${physHoverRow('BMS 估算', num(estSoc, 2, '%'))}${physHoverRow('估算误差', `${physSigned(estSoc - trueSoc)}%`)}${physHoverRow('开关', row.switchClosed ? '接通' : '断开')}${hint}`;
    }
    if (id === 'phys-current-chart') {
      return `${time}${physHoverRow('实际电流', `${row.current >= 0 ? '+' : ''}${row.current.toFixed(2)} A`)}${physHoverRow('设定电流', `${row.setpoint.toFixed(2)} A`)}${physHoverRow('BMS 状态', row.bmsState || '—')}${hint}`;
    }
    if (id === 'phys-temp-chart') {
      return `${time}${[0, 1, 2, 3].map((i) => physHoverRow(`电芯 ${i + 1}`, num(row.temps?.[i], 1, ' °C'))).join('')}${physHoverRow('环境', num(row.ambient, 1, ' °C'))}${hint}`;
    }
    return time;
  }

  function updatePhysHover(id, clientX) {
    const hover = state.phys.hover;
    const container = $(id);
    if (!hover || hover.id !== id || !container || !hover.meta) return;
    const meta = hover.meta;
    const hist = meta.hist;
    const svg = container.querySelector('svg');
    if (!svg || !hist || !hist.length) return;
    const svgRect = svg.getBoundingClientRect();
    const boxRect = container.getBoundingClientRect();
    if (!svgRect.width || !boxRect.width) return;
    const localX = clamp(clientX - svgRect.left, 0, svgRect.width);
    const svgX = (localX / svgRect.width) * meta.W;
    const t0 = hist[0].t;
    const t1 = hist[hist.length - 1].t;
    const frac = clamp((svgX - meta.L) / meta.plotW, 0, 1);
    const targetT = t1 > t0 ? t0 + frac * (t1 - t0) : t0;
    let lo = 0;
    let hi = hist.length - 1;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (hist[mid].t < targetT) lo = mid + 1;
      else hi = mid;
    }
    let index = lo;
    if (index > 0 && Math.abs(hist[index - 1].t - targetT) <= Math.abs(hist[index].t - targetT)) index -= 1;
    const row = hist[index];
    const xSvg = t1 > t0
      ? meta.L + ((row.t - t0) / (t1 - t0)) * meta.plotW
      : meta.L + meta.plotW / 2;
    const xPx = (xSvg / meta.W) * svgRect.width;
    const offsetX = svgRect.left - boxRect.left;
    const offsetY = svgRect.top - boxRect.top;
    const { line, tip } = ensurePhysHoverOverlay(container);
    line.style.left = `${(offsetX + xPx).toFixed(1)}px`;
    line.style.top = `${(offsetY + (meta.T / meta.H) * svgRect.height).toFixed(1)}px`;
    line.style.height = `${(Math.max(0, (meta.plotBottom - meta.T) / meta.H) * svgRect.height).toFixed(1)}px`;
    tip.innerHTML = physHoverContent(id, row);
    const lineLeft = offsetX + xPx;
    const tipWidth = tip.offsetWidth || 160;
    const tipHeight = tip.offsetHeight || 110;
    let left = lineLeft + 12;
    if (left + tipWidth > boxRect.width - 4) left = Math.max(4, lineLeft - tipWidth - 12);
    let top = Math.max(4, offsetY + 22);
    if (top + tipHeight > boxRect.height - 4) top = Math.max(4, boxRect.height - tipHeight - 4);
    tip.style.left = `${left.toFixed(1)}px`;
    tip.style.top = `${top.toFixed(1)}px`;
  }

  function onPhysChartPointer(id, event) {
    const container = $(id);
    if (!container) return;
    const meta = container._physChart;
    if (!meta) return;
    if (!state.phys.hover || state.phys.hover.id !== id) {
      state.phys.hover = { id, meta };
    } else {
      state.phys.hover.meta = meta;
    }
    updatePhysHover(id, event.clientX);
  }

  function endPhysHover(id) {
    if (!state.phys.hover || state.phys.hover.id !== id) return;
    state.phys.hover = null;
    if (state.view === 'physics') renderPhysCharts();
  }

  // ---------- guided learning ----------

  function lessonById(id) {
    return state.learn.lessons.find((lesson) => lesson.id === id) || null;
  }

  function currentLesson() {
    return lessonById(state.learn.activeId);
  }

  function lessonProgress(lessonId) {
    const ids = state.learn.progress[lessonId];
    return Array.isArray(ids) ? ids : [];
  }

  function mergeLessonProgress(lessonId, ids) {
    state.learn.progress[lessonId] = Array.from(new Set(Array.isArray(ids) ? ids : []));
  }

  function lessonDoneSet(lesson) {
    return new Set(lessonProgress(lesson.id));
  }

  function renderLearnView() {
    const lessons = state.learn.lessons || [];
    const list = $('learn-lesson-list');
    if (!list) return;
    if (!lessons.length) {
      list.innerHTML = '<div class="scenario-placeholder">正在载入学习任务…</div>';
      $('learn-progress-text').textContent = '正在载入…';
      return;
    }
    let totalSteps = 0;
    let doneSteps = 0;
    let doneLessons = 0;
    lessons.forEach((lesson) => {
      const done = lessonDoneSet(lesson);
      const steps = lesson.steps || [];
      const count = steps.filter((step) => done.has(step.id)).length;
      totalSteps += steps.length;
      doneSteps += count;
      if (steps.length && count === steps.length) doneLessons += 1;
    });
    $('learn-progress-text').textContent = `已完成 ${doneLessons} / ${lessons.length} 课 · ${doneSteps} / ${totalSteps} 步`;
    $('learn-progress-fill').style.width = `${totalSteps ? (doneSteps / totalSteps) * 100 : 0}%`;
    const renderCard = (lesson) => {
      const index = lessons.indexOf(lesson);
      const steps = lesson.steps || [];
      const done = lessonDoneSet(lesson);
      const doneCount = steps.filter((step) => done.has(step.id)).length;
      const complete = steps.length > 0 && doneCount === steps.length;
      const active = state.learn.activeId === lesson.id;
      const statusClass = complete ? 'done' : active || doneCount > 0 ? 'doing' : 'new';
      const statusText = complete ? '已完成' : active || doneCount > 0 ? `进行中 ${doneCount}/${steps.length}` : '未开始';
      const preset = state.physPresets.find((item) => item.id === lesson.presetId);
      const action = complete ? '重做本课 →' : doneCount > 0 || active ? '继续学习 →' : '开始实验 →';
      return `
        <button type="button" class="lesson-card${complete ? ' is-complete' : ''}${active && !complete ? ' is-active' : ''}" data-learn-lesson="${esc(lesson.id)}">
          <span class="lesson-card-num">${complete ? '✓' : String(index + 1).padStart(2, '0')}</span>
          <span class="lesson-card-body">
            <span class="lesson-card-top">
              <span class="lesson-card-title">${esc(lesson.title)}</span>
              <span class="lesson-status-pill ${statusClass}">${esc(statusText)}</span>
            </span>
            <span class="lesson-card-tag">${esc(lesson.tagline)}</span>
            <span class="lesson-card-goal">${esc(lesson.goal)}</span>
            <span class="lesson-card-meta">${steps.length} 步 · 约 ${lesson.minutes} 分钟 · 预置：${esc(preset?.name || lesson.presetId)}</span>
            <span class="lesson-card-action">${action}</span>
          </span>
        </button>`;
    };
    const knownLevels = new Set(LESSON_LEVELS.map((level) => level.id));
    const sections = LESSON_LEVELS.map((level) => {
      const group = lessons.filter((lesson) => {
        const levelId = knownLevels.has(lesson.level) ? lesson.level : 'basics';
        return levelId === level.id;
      });
      if (!group.length) return '';
      let tierTotal = 0;
      let tierDoneSteps = 0;
      let tierDoneLessons = 0;
      group.forEach((lesson) => {
        const steps = lesson.steps || [];
        const done = lessonDoneSet(lesson);
        const count = steps.filter((step) => done.has(step.id)).length;
        tierTotal += steps.length;
        tierDoneSteps += count;
        if (steps.length && count === steps.length) tierDoneLessons += 1;
      });
      return `
        <section class="lesson-tier" data-lesson-tier="${esc(level.id)}">
          <div class="lesson-tier-head">
            <div>
              <span class="lesson-tier-label level-${esc(level.id)}">${esc(level.label)}</span>
              <h2>${esc(level.title)}</h2>
            </div>
            <span class="lesson-tier-meta">${tierDoneSteps} / ${tierTotal} 步 · ${tierDoneLessons} / ${group.length} 课</span>
          </div>
          <p class="lesson-tier-desc">${esc(level.desc)}</p>
          <div class="lesson-grid">${group.map(renderCard).join('')}</div>
        </section>`;
    }).join('');
    list.innerHTML = sections;
  }

  function renderLessonBanner() {
    const panel = $('phys-lesson-panel');
    if (!panel) return;
    const learn = state.learn;
    const lesson = currentLesson();
    if (!lesson) {
      panel.hidden = true;
      return;
    }
    panel.hidden = false;
    const steps = lesson.steps || [];
    const done = lessonDoneSet(lesson);
    const finished = learn.stepIndex >= steps.length;
    $('phys-lesson-title').textContent = lesson.title;
    $('phys-lesson-progress').textContent = finished ? '已完成' : `第 ${learn.stepIndex + 1} / ${steps.length} 步`;
    $('phys-lesson-steps').innerHTML = steps.map((step, index) => {
      const isDone = done.has(step.id);
      const isCurrent = !finished && index === learn.stepIndex;
      return `<span class="lesson-step-chip${isDone ? ' done' : ''}${isCurrent ? ' current' : ''}">${isDone ? '✓' : '○'} ${esc(step.title)}</span>`;
    }).join('');
    const current = $('phys-lesson-current');
    if (finished) {
      current.innerHTML = `
        <div class="lesson-complete">
          <span class="lesson-complete-badge">本课完成</span>
          <p>${esc(lesson.goal)}</p>
          <div class="lesson-complete-actions">
            <button class="btn btn-primary" type="button" id="phys-lesson-map">返回学习地图 →</button>
            <button class="btn btn-soft" type="button" id="phys-lesson-again">重做本课</button>
            <button class="btn btn-soft" type="button" data-open-lesson-book="${esc(lesson.bookChapter)}">去书里看相关章节</button>
          </div>
        </div>`;
      return;
    }
    const step = steps[learn.stepIndex];
    if (!step) return;
    if (step.kind === 'sim') {
      current.innerHTML = `
        <div class="lesson-step-kicker">实验步骤 ${learn.stepIndex + 1} / ${steps.length}</div>
        <div class="lesson-instruction">${esc(step.instruction)}</div>
        <div class="lesson-hint">提示：${esc(step.hint)}</div>
        <div class="lesson-status-row">
          <div id="phys-lesson-status" class="lesson-status${learn.stepPassed ? ' ok' : ''}">${learn.stepPassed ? '✓ ' : '… '}${esc(learn.lastMessage || '正在检查实验条件…')}</div>
          ${learn.stepPassed ? '<button class="btn btn-primary lesson-next-btn" type="button" id="phys-lesson-next">下一步 →</button>' : ''}
        </div>`;
      return;
    }
    const quiz = step.quiz || { question: '', options: [] };
    const feedback = learn.quizFeedback;
    const selected = feedback ? feedback.selected : -1;
    const optionsHtml = (quiz.options || []).map((option, index) => {
      let cls = 'quiz-option';
      if (feedback) {
        cls += ' locked';
        if (selected === index) cls += feedback.correct ? ' correct' : ' wrong';
      }
      return `<button type="button" class="${cls}" data-quiz-option="${index}"${feedback ? ' disabled' : ''}><b>${String.fromCharCode(65 + index)}</b><span>${esc(option)}</span></button>`;
    }).join('');
    const allDone = steps.every((item) => done.has(item.id));
    const nextLabel = allDone ? '完成本课 →' : '下一步 →';
    current.innerHTML = `
      <div class="lesson-step-kicker">小测验 ${learn.stepIndex + 1} / ${steps.length}</div>
      <div class="lesson-quiz-question">${esc(quiz.question)}</div>
      <div class="lesson-quiz-options">${optionsHtml}</div>
      ${feedback ? `<div class="lesson-feedback ${feedback.correct ? 'ok' : 'bad'}">
          <b>${feedback.correct ? '✓ 回答正确' : '✗ 再想一想'}</b>
          <p>${esc(feedback.explanation)}</p>
        </div>
        ${feedback.correct
          ? `<button class="btn btn-primary lesson-next-btn" type="button" id="phys-lesson-next">${nextLabel}</button>`
          : '<button class="btn btn-soft lesson-next-btn" type="button" id="phys-lesson-retry">再试一次</button>'}` : ''}`;
  }

  function updateLessonStatus(message, passed) {
    state.learn.lastMessage = message || '';
    const el = $('phys-lesson-status');
    if (!el) return;
    el.textContent = `${passed ? '✓ ' : '… '}${message || ''}`;
    el.classList.toggle('ok', !!passed);
  }

  function maybeCheckActiveLesson(force = false) {
    const learn = state.learn;
    if (!learn.activeId || state.view !== 'physics' || !invoke || learn.suspended) return;
    const lesson = currentLesson();
    if (!lesson) return;
    if (learn.stepIndex >= lesson.steps.length) return;
    const step = lesson.steps[learn.stepIndex];
    if (!step || step.kind !== 'sim' || learn.stepPassed) return;
    if (learn.checking) {
      if (force) learn.pendingCheck = true;
      return;
    }
    const frame = state.phys.frame;
    if (!frame || frame.presetId !== lesson.presetId) {
      updateLessonStatus('当前预置不是本课预置：点「重做本课」重新载入。', false);
      return;
    }
    const now = performance.now();
    if (!force && now - learn.lastCheckAt < 350) return;
    learn.lastCheckAt = now;
    learn.checking = true;
    const seq = ++learn.checkSeq;
    const lessonId = lesson.id;
    const stepId = step.id;
    const stepIndex = learn.stepIndex;
    invoke('learning_check', { lesson_id: lessonId, step_id: stepId }).then((result) => {
      learn.checking = false;
      if (seq !== learn.checkSeq || learn.activeId !== lessonId || learn.stepIndex !== stepIndex) return;
      mergeLessonProgress(lessonId, result.completedStepIds);
      if (result.passed) {
        learn.pendingCheck = false;
        learn.stepPassed = true;
        learn.lastMessage = result.message;
        renderLessonBanner();
      } else {
        updateLessonStatus(result.message, false);
        if (learn.pendingCheck) {
          learn.pendingCheck = false;
          maybeCheckActiveLesson(true);
        }
      }
      if (state.view === 'learn') renderLearnView();
    }).catch((error) => {
      learn.checking = false;
      learn.pendingCheck = false;
      if (seq !== learn.checkSeq) return;
      updateLessonStatus(`检查失败：${error}`, false);
    });
  }

  function advanceLessonStep() {
    const learn = state.learn;
    const lesson = currentLesson();
    if (!lesson) return;
    learn.quizFeedback = null;
    learn.stepPassed = false;
    learn.lastMessage = '';
    learn.checkSeq += 1;
    learn.checking = false;
    learn.pendingCheck = false;
    const done = lessonDoneSet(lesson);
    const nextIndex = lesson.steps.findIndex((step) => !done.has(step.id));
    learn.stepIndex = nextIndex === -1 ? lesson.steps.length : nextIndex;
    renderLessonBanner();
    if (learn.stepIndex < lesson.steps.length) {
      const nextStep = lesson.steps[learn.stepIndex];
      if (nextStep.kind === 'sim') {
        learn.lastCheckAt = 0;
        maybeCheckActiveLesson(true);
      }
    }
    if (state.view === 'learn') renderLearnView();
  }

  function answerLessonQuiz(optionIndex) {
    const learn = state.learn;
    const lesson = currentLesson();
    if (!lesson || !invoke) return;
    const step = lesson.steps[learn.stepIndex];
    if (!step || step.kind !== 'quiz' || learn.quizPending || learn.quizFeedback) return;
    learn.quizPending = true;
    invoke('learning_answer', {
      lesson_id: lesson.id,
      step_id: step.id,
      option_index: optionIndex,
    }).then((result) => {
      learn.quizPending = false;
      mergeLessonProgress(lesson.id, result.completedStepIds);
      learn.quizFeedback = {
        correct: !!result.correct,
        explanation: result.explanation,
        selected: optionIndex,
      };
      if (result.correct) learn.stepPassed = true;
      renderLessonBanner();
      if (state.view === 'learn') renderLearnView();
    }).catch((error) => {
      learn.quizPending = false;
      showToast(`提交答案失败：${error}`, 'error', 4200);
    });
  }

  function exitLessonMode() {
    const learn = state.learn;
    learn.activeId = null;
    learn.stepIndex = 0;
    learn.stepPassed = false;
    learn.lastMessage = '';
    learn.quizFeedback = null;
    learn.quizPending = false;
    learn.checking = false;
    learn.pendingCheck = false;
    learn.checkSeq += 1;
    renderLessonBanner();
    switchView('learn');
  }

  async function startLesson(lessonId, restart = false) {
    const lesson = lessonById(lessonId);
    if (!lesson || !invoke) return;
    const learn = state.learn;
    state.phys.resumeOnReturn = false;
    learn.activeId = lessonId;
    learn.quizFeedback = null;
    learn.quizPending = false;
    learn.stepPassed = false;
    learn.lastMessage = '';
    learn.checking = false;
    learn.pendingCheck = false;
    learn.checkSeq += 1;
    learn.suspended = true;
    try {
      let done = lessonDoneSet(lesson);
      const allComplete = lesson.steps.length > 0 && lesson.steps.every((step) => done.has(step.id));
      if (restart || allComplete) {
        const ids = await invoke('learning_restart', { lesson_id: lessonId });
        mergeLessonProgress(lessonId, ids);
        done = new Set();
      }
      const firstIncomplete = lesson.steps.findIndex((step) => !done.has(step.id));
      learn.stepIndex = firstIncomplete === -1 ? 0 : firstIncomplete;
      switchView('physics');
      await resetPhysics(lesson.presetId, true, { speed: lesson.suggestedSpeed });
      learn.suspended = false;
      renderLessonBanner();
      learn.lastCheckAt = 0;
      maybeCheckActiveLesson(true);
    } catch (error) {
      learn.suspended = false;
      showToast(`无法开始本课：${error}`, 'error', 4600);
    }
  }

  // ---------- fault injection & diagnostics ----------

  function syncPhysInjectionControls(injections) {
    const data = injections || {};
    const cooling = !!data.coolingLoss;
    const temp = Number.isFinite(Number(data.tempSensorBiasC)) ? Number(data.tempSensorBiasC) : 0;
    const voltage = Number.isFinite(Number(data.voltageSensorBiasV)) ? Number(data.voltageSensorBiasV) : 0;
    const current = Number.isFinite(Number(data.currentZeroBiasA)) ? Number(data.currentZeroBiasA) : 0;
    const coolingBtn = $('inj-cooling');
    if (!coolingBtn) return;
    coolingBtn.classList.toggle('active', cooling);
    $('inj-v-bias').value = String(clamp(voltage, -0.4, 0.4));
    $('inj-t-bias').value = String(clamp(temp, -20, 20));
    $('inj-i-bias').value = String(clamp(current, -10, 10));
    updatePhysInjectionLabels();
  }

  function updatePhysInjectionLabels() {
    const coolingBtn = $('inj-cooling');
    if (!coolingBtn) return;
    const cooling = coolingBtn.classList.contains('active');
    coolingBtn.setAttribute('aria-pressed', cooling ? 'true' : 'false');
    $('inj-cooling-label').textContent = cooling ? '已注入' : '未注入';
    const voltage = Number($('inj-v-bias').value) || 0;
    const temp = Number($('inj-t-bias').value) || 0;
    const current = Number($('inj-i-bias').value) || 0;
    $('inj-v-bias-label').textContent = `${voltage >= 0 ? '+' : ''}${voltage.toFixed(2)} V`;
    $('inj-t-bias-label').textContent = `${temp >= 0 ? '+' : ''}${Math.round(temp)} °C`;
    $('inj-i-bias-label').textContent = `${current >= 0 ? '+' : ''}${current.toFixed(1)} A`;
  }

  function readPhysInjectionControls() {
    return {
      coolingLoss: $('inj-cooling').classList.contains('active'),
      tempSensorBiasC: Number($('inj-t-bias').value) || 0,
      voltageSensorBiasV: Number($('inj-v-bias').value) || 0,
      currentZeroBiasA: Number($('inj-i-bias').value) || 0,
    };
  }

  async function pushPhysInjections() {
    const phys = state.phys;
    if (!invoke || !phys.frame) return;
    const inj = readPhysInjectionControls();
    updatePhysInjectionLabels();
    const seq = ++phys.injectionSeq;
    try {
      const frame = await invoke('physics_set_injections', {
        cooling_loss: inj.coolingLoss,
        temp_sensor_bias_c: inj.tempSensorBiasC,
        voltage_sensor_bias_v: inj.voltageSensorBiasV,
        current_zero_bias_a: inj.currentZeroBiasA,
      });
      if (seq !== phys.injectionSeq) return;
      if (frame && phys.frame) {
        phys.frame = frame;
        renderPhysicsDynamic(frame);
      }
    } catch (error) {
      if (seq !== phys.injectionSeq) return;
      showToast(`故障注入失败：${error}`, 'error', 4200);
      if (phys.frame?.injections) syncPhysInjectionControls(phys.frame.injections);
    }
  }

  function clearPhysInjections() {
    const coolingBtn = $('inj-cooling');
    if (!coolingBtn) return;
    coolingBtn.classList.remove('active');
    $('inj-v-bias').value = '0';
    $('inj-t-bias').value = '0';
    $('inj-i-bias').value = '0';
    updatePhysInjectionLabels();
    pushPhysInjections();
  }

  function freezeInjectionSummary(injections) {
    if (!injections) return '无';
    const parts = [];
    if (injections.coolingLoss) parts.push('冷却失效');
    if (Math.abs(injections.voltageSensorBiasV || 0) >= 0.005) parts.push(`3 号电压偏置 ${physSigned(injections.voltageSensorBiasV, 2)} V`);
    if (Math.abs(injections.tempSensorBiasC || 0) >= 0.5) parts.push(`温度偏置 ${physSigned(injections.tempSensorBiasC, 0)} °C`);
    if (Math.abs(injections.currentZeroBiasA || 0) >= 0.05) parts.push(`电流零点 ${physSigned(injections.currentZeroBiasA, 1)} A`);
    return parts.length ? parts.join('、') : '无';
  }

  function syncPhysAnalogControls(analog) {
    const cfg = analog?.config || AFE_DEFAULTS;
    const r1El = $('afe-r1');
    const r2El = $('afe-r2');
    const rcREl = $('afe-rc-r');
    const rcCEl = $('afe-rc-c');
    if (!r1El || !r2El || !rcREl || !rcCEl) return;
    r1El.value = String(clamp(Number.isFinite(Number(cfg.r1Kohm)) ? Number(cfg.r1Kohm) : AFE_DEFAULTS.r1Kohm, 10, 200));
    r2El.value = String(clamp(Number.isFinite(Number(cfg.r2Kohm)) ? Number(cfg.r2Kohm) : AFE_DEFAULTS.r2Kohm, 10, 200));
    rcREl.value = String(clamp(Number.isFinite(Number(cfg.rcRKohm)) ? Number(cfg.rcRKohm) : AFE_DEFAULTS.rcRKohm, 1, 100));
    rcCEl.value = String(clamp(Number.isFinite(Number(cfg.rcCNf)) ? Number(cfg.rcCNf) : AFE_DEFAULTS.rcCNf, 10, 1000));
    const bits = Number(cfg.adcBits) || AFE_DEFAULTS.adcBits;
    document.querySelectorAll('#afe-bits-group .afe-chip').forEach((btn) => {
      btn.classList.toggle('active', Number(btn.dataset.afeBits) === bits);
    });
    updatePhysAnalogLabels();
  }

  function updatePhysAnalogLabels() {
    if (!$('afe-r1-label')) return;
    $('afe-r1-label').textContent = `${Math.round(Number($('afe-r1').value) || 0)} kΩ`;
    $('afe-r2-label').textContent = `${Math.round(Number($('afe-r2').value) || 0)} kΩ`;
    $('afe-rc-r-label').textContent = `${Math.round(Number($('afe-rc-r').value) || 0)} kΩ`;
    $('afe-rc-c-label').textContent = `${Math.round(Number($('afe-rc-c').value) || 0)} nF`;
  }

  function readPhysAnalogControls() {
    const bits = Number(document.querySelector('#afe-bits-group .afe-chip.active')?.dataset.afeBits) || AFE_DEFAULTS.adcBits;
    return {
      r1Kohm: Number($('afe-r1').value) || AFE_DEFAULTS.r1Kohm,
      r2Kohm: Number($('afe-r2').value) || AFE_DEFAULTS.r2Kohm,
      rcRKohm: Number($('afe-rc-r').value) || AFE_DEFAULTS.rcRKohm,
      rcCNf: Number($('afe-rc-c').value) || AFE_DEFAULTS.rcCNf,
      adcBits: bits,
    };
  }

  async function applyPhysAnalog(config) {
    const phys = state.phys;
    if (!invoke || !phys.frame) return null;
    const next = {
      r1Kohm: clamp(Number.isFinite(Number(config.r1Kohm)) ? Number(config.r1Kohm) : AFE_DEFAULTS.r1Kohm, 10, 200),
      r2Kohm: clamp(Number.isFinite(Number(config.r2Kohm)) ? Number(config.r2Kohm) : AFE_DEFAULTS.r2Kohm, 10, 200),
      rcRKohm: clamp(Number.isFinite(Number(config.rcRKohm)) ? Number(config.rcRKohm) : AFE_DEFAULTS.rcRKohm, 1, 100),
      rcCNf: clamp(Number.isFinite(Number(config.rcCNf)) ? Number(config.rcCNf) : AFE_DEFAULTS.rcCNf, 10, 1000),
      adcBits: [10, 12, 16].includes(Number(config.adcBits)) ? Number(config.adcBits) : 16,
    };
    syncPhysAnalogControls({ config: next });
    phys.afePending = { ...next };
    const seq = ++phys.analogSeq;
    try {
      const frame = await invoke('physics_set_analog', {
        r1_kohm: next.r1Kohm,
        r2_kohm: next.r2Kohm,
        rc_r_kohm: next.rcRKohm,
        rc_c_nf: next.rcCNf,
        adc_bits: next.adcBits,
      });
      if (seq !== phys.analogSeq) return null;
      phys.afePending = null;
      if (frame && phys.frame) {
        phys.frame = frame;
        renderPhysicsDynamic(frame);
        return frame;
      }
      return null;
    } catch (error) {
      if (seq !== phys.analogSeq) return null;
      phys.afePending = null;
      showToast(`模拟前端设置失败：${error}`, 'error', 4200);
      if (phys.frame?.analog) {
        syncPhysAnalogControls(phys.frame.analog);
        renderPhysAnalog(phys.frame);
      }
      return null;
    }
  }

  function pushPhysAnalog() {
    applyPhysAnalog(readPhysAnalogControls());
  }

  async function applyAnalogFrontEndFromLab(config, meta = {}) {
    switchView('physics');
    const phys = state.phys;
    if (!invoke || !phys.frame) {
      showToast('真实仿真尚未准备好，请稍后再试。', 'error', 3600);
      return false;
    }
    const frame = await applyPhysAnalog(config);
    if (!frame) return false;
    const afe = frame.analog || {};
    const cfg = afe.config || config;
    addPhysEvent({
      time: frame.timeS,
      kind: 'info',
      title: '从模拟电路应用前端参数',
      detail: `${meta.title ? `${meta.title} · ` : ''}R1 ${Number(cfg.r1Kohm).toFixed(0)} kΩ / R2 ${Number(cfg.r2Kohm).toFixed(0)} kΩ / R ${Number(cfg.rcRKohm).toFixed(0)} kΩ / C ${Number(cfg.rcCNf).toFixed(0)} nF / ${cfg.adcBits}-bit`,
    });
    if (state.view === 'physics') renderPhysicsDynamic(frame);
    showToast('已把模拟电路参数应用到真实仿真的 BMS 采样链路。', '', 3600);
    return true;
  }

  function renderPhysAnalog(frame) {
    if (!frame) return;
    const afe = frame.analog;
    const chain = $('afe-chain');
    if (!afe || !chain) return;
    const trueCells = frame.cellTrueV || [];
    const measCells = frame.cellMeasV || [];
    const filtered = afe.adcFilteredV || [];
    const codes = afe.adcCode || [];
    const sats = afe.adcSaturated || [];
    const sig = JSON.stringify([
      afe.config,
      afe.ratio,
      afe.tauS,
      afe.lsbCellV,
      codes,
      sats,
      filtered.map((v) => Number(v).toFixed(4)),
      trueCells.map((v) => Number(v).toFixed(4)),
      measCells.map((v) => Number(v).toFixed(4)),
      frame.injections?.voltageSensorBiasV || 0,
    ]);
    if (state.phys.afeSig === sig) return;
    state.phys.afeSig = sig;

    const bits = afe.config?.adcBits ?? 16;
    const tauMs = afe.tauS * 1000;
    const fcText = afe.fcHz >= 10 ? afe.fcHz.toFixed(1) : afe.fcHz.toFixed(2);
    $('afe-ratio').textContent = `${afe.ratio.toFixed(4)} · ${(afe.ratio * 100).toFixed(2)}%`;
    $('afe-tau').textContent = `${tauMs.toFixed(2)} ms · ${fcText} Hz`;
    $('afe-lsb').textContent = `${bits} bit · ${(afe.lsbAdcV * 1000).toFixed(3)} mV`;
    $('afe-lsb-cell').textContent = `${(afe.lsbCellV * 1000).toFixed(2)} mV`;
    $('afe-mode-pill').textContent = `${bits}-bit · 分压 ${afe.ratio.toFixed(3)} · τ ${tauMs.toFixed(2)} ms`;

    const satCount = sats.filter(Boolean).length;
    const warning = $('afe-warning');
    if (warning) {
      warning.hidden = satCount === 0;
      warning.textContent = satCount
        ? `ADC 饱和：${satCount} 节电芯的分压/滤波输出超过 Vref ${afe.vrefV.toFixed(2)} V，ADC 码值已钳位在 ${afe.adcLevels}，BMS 只能读到 ${(afe.vrefV / afe.ratio).toFixed(3)} V（与真实电压偏离）。`
        : '';
    }
    const biasV = Math.abs(frame.injections?.voltageSensorBiasV || 0) >= 0.005;
    chain.innerHTML = trueCells.map((trueV, index) => {
      const div = trueV * afe.ratio;
      const rc = filtered[index] ?? div;
      const code = codes[index] ?? 0;
      const sat = !!sats[index];
      const meas = measCells[index] ?? trueV;
      const deltaMv = (meas - trueV) * 1000;
      const biasNote = index === 2 && biasV ? '（含注入偏置）' : '';
      return `<div class="afe-cell${sat ? ' is-sat' : ''}">
        <div class="afe-cell-head"><b>电芯 ${index + 1}</b><span>BMS − 真实 ${deltaMv >= 0 ? '+' : ''}${deltaMv.toFixed(2)} mV${biasNote} · ${sat ? 'ADC 饱和' : 'ADC 正常'}</span></div>
        <div class="afe-pipeline">
          <span class="afe-step"><i>真实端压</i><b>${trueV.toFixed(3)} V</b></span>
          <span class="afe-arrow">→</span>
          <span class="afe-step"><i>分压后</i><b>${div.toFixed(3)} V</b></span>
          <span class="afe-arrow">→</span>
          <span class="afe-step"><i>RC 滤波后</i><b>${rc.toFixed(3)} V</b></span>
          <span class="afe-arrow">→</span>
          <span class="afe-step is-adc${sat ? ' is-sat' : ''}"><i>ADC 码值</i><b>${code}${sat ? ' · 饱和' : ''}</b></span>
          <span class="afe-arrow">→</span>
          <span class="afe-step is-bms"><i>BMS 测量</i><b>${meas.toFixed(3)} V</b></span>
        </div>
      </div>`;
    }).join('');
  }

  function renderPhysDiagnostics(frame) {
    if (!frame) return;
    const dtcs = Array.isArray(frame.dtcs) ? frame.dtcs : [];
    const injections = frame.injections || {};
    const freeze = frame.freezeFrame || null;
    const sig = JSON.stringify([
      dtcs.map((item) => [item.code, item.status, item.severity]),
      injections,
      freeze ? [freeze.timeS, freeze.faults, freeze.measuredMaxCellV, freeze.measuredCurrentA] : null,
    ]);
    if (state.phys.diagSignature === sig) return;
    state.phys.diagSignature = sig;

    $('phys-dtc-count').textContent = `${dtcs.length} 个故障码`;
    $('phys-dtc-list').innerHTML = dtcs.length
      ? dtcs.map((item) => `
        <div class="dtc-card sev-${esc(item.severity || 'warn')}">
          <span class="dtc-code">${esc(item.code)}</span>
          <span class="dtc-body"><b>${esc(item.name)}</b>${esc(item.detail)}</span>
          <span class="dtc-status">${item.status === 'latched' ? '已锁存' : '注入中'}</span>
        </div>`).join('')
      : '<div class="dtc-empty">当前没有故障码。在左侧注入冷却失效或传感器偏置，观察 BMS 是正确保护还是被采样值“骗到”。</div>';

    $('phys-freeze').innerHTML = freeze
      ? `<div class="freeze-grid">
          <div class="freeze-item">保护时刻<b>${esc(formatPhysClock(freeze.timeS))}</b></div>
          <div class="freeze-item">总压（真实 / 采样）<b>${freeze.packV.toFixed(2)} / ${freeze.packMeasV.toFixed(2)} V</b></div>
          <div class="freeze-item">电流（真实 / 采样）<b>${freeze.currentA.toFixed(2)} / ${freeze.measuredCurrentA.toFixed(2)} A</b></div>
          <div class="freeze-item">SOC（真实 / 估算）<b>${(freeze.socTrue * 100).toFixed(1)} / ${(freeze.socEst * 100).toFixed(1)} %</b></div>
          <div class="freeze-item">电芯真实电压范围<b>${freeze.minCellV.toFixed(3)}–${freeze.maxCellV.toFixed(3)} V</b></div>
          <div class="freeze-item">采样电压范围<b>${freeze.measuredMinCellV.toFixed(3)}–${freeze.measuredMaxCellV.toFixed(3)} V</b></div>
          <div class="freeze-item">电芯真实温度范围<b>${freeze.tempMinC.toFixed(1)}–${freeze.tempMaxC.toFixed(1)} °C</b></div>
          <div class="freeze-item">采样温度范围<b>${freeze.measuredTempMinC.toFixed(1)}–${freeze.measuredTempMaxC.toFixed(1)} °C</b></div>
        </div>
        <div class="freeze-note">保护位：${esc((freeze.faults || []).join('、') || '—')} · 触发时注入：${esc(freezeInjectionSummary(freeze.injections))}</div>`
      : '<div class="freeze-empty">尚未触发保护。首次保护动作时，Rust 引擎会定格真实量、采样量、SOC 与故障位，方便对照诊断。</div>';
  }

  // ---------- automated test bench ----------

  function renderTestbenchPlans() {
    const list = $('testbench-plan-list');
    if (!list) return;
    const plans = state.testbench.plans || [];
    const summary = $('testbench-summary');
    if (summary) summary.textContent = `${plans.length} 个测试计划 · Rust 无头运行`;
    if (!plans.length) {
      list.innerHTML = '<div class="scenario-placeholder">正在载入测试计划…</div>';
      return;
    }
    const runningId = state.testbench.runningId;
    const report = state.testbench.report;
    list.innerHTML = plans.map((plan) => {
      const selected = report && report.planId === plan.id;
      const cardClass = selected ? (report.passed ? ' is-pass' : ' is-fail') : '';
      const caseNames = Array.isArray(plan.caseNames) ? plan.caseNames : [];
      const isRunning = runningId === plan.id;
      return `
        <article class="testbench-card${cardClass}">
          <div class="testbench-card-head">
            <span class="testbench-cat">${esc(plan.category)}</span>
            <span class="testbench-count">${caseNames.length} 个用例</span>
          </div>
          <h3>${esc(plan.name)}</h3>
          <p>${esc(plan.description)}</p>
          <div class="testbench-cases">${caseNames.map((name) => `<span>${esc(name)}</span>`).join('')}</div>
          <button type="button" class="btn ${isRunning ? 'btn-soft' : 'btn-primary'} testbench-run" data-run-plan="${esc(plan.id)}"${runningId ? ' disabled' : ''}>${isRunning ? '运行中…' : '运行验收 →'}</button>
        </article>`;
    }).join('');
  }

  function renderTestbenchReport() {
    const panel = $('testbench-report');
    if (!panel) return;
    const report = state.testbench.report;
    if (!report) {
      panel.hidden = true;
      panel.innerHTML = '';
      return;
    }
    panel.hidden = false;
    const cases = Array.isArray(report.cases) ? report.cases : [];
    panel.innerHTML = `
      <div class="testbench-report-head">
        <div>
          <div class="eyebrow">TEST REPORT · ${esc(report.category || '')}</div>
          <h3>${esc(report.planName)} <span class="testbench-badge ${report.passed ? 'ok' : 'fail'}">${report.passed ? '全部通过' : '存在失败'}</span></h3>
          <div class="testbench-meta">${report.passedCases} / ${report.totalCases} 用例通过 · 仿真时间 ${Number(report.totalSimulatedTimeS || 0).toFixed(1)} s · 耗时 ${report.elapsedMs} ms</div>
        </div>
        <button type="button" class="btn btn-soft" id="testbench-export">保存报告 JSON</button>
      </div>
      <div class="testbench-results">
        ${cases.map((item) => `
          <div class="testbench-case ${item.passed ? 'ok' : 'fail'}">
            <span class="testbench-mark">${item.passed ? '✓' : '✗'}</span>
            <span class="testbench-case-body"><b>${esc(item.name)}</b>${esc(item.detail)}</span>
            <span class="testbench-case-time">t=${Number(item.simulatedTimeS || 0).toFixed(1)} s</span>
          </div>`).join('')}
      </div>`;
  }

  async function runTestPlan(planId) {
    if (!invoke || state.testbench.runningId) return;
    state.testbench.runningId = planId;
    renderTestbenchPlans();
    try {
      const report = await invoke('testing_run', { plan_id: planId });
      state.testbench.runningId = null;
      state.testbench.report = report;
      renderTestbenchPlans();
      renderTestbenchReport();
      if (report.passed) {
        showToast(`验收通过：${report.planName}（${report.passedCases} / ${report.totalCases}）`, '', 3200);
      } else {
        showToast(`验收失败：${report.planName}（${report.passedCases} / ${report.totalCases}）`, 'error', 5200);
      }
    } catch (error) {
      state.testbench.runningId = null;
      renderTestbenchPlans();
      showToast(`运行测试失败：${error}`, 'error', 5200);
    }
  }

  async function exportTestReport() {
    if (!invoke || !state.testbench.report) return;
    const report = state.testbench.report;
    try {
      const path = await invoke('save_export', {
        default_name: `bms-test-${report.planId}.json`,
        contents: JSON.stringify(report, null, 2),
        kind: 'json',
      });
      if (path) showToast(`已保存测试报告：${path}`);
      else showToast('已取消保存。');
    } catch (error) {
      showToast(`保存报告失败：${error}`, 'error', 5200);
    }
  }

  // ---------- export / toast / errors ----------

  async function exportRun(type) {
    if (!state.run || !invoke) return;
    const map = {
      report: { suffix: 'report.json', kind: 'json', contents: state.run.exports.reportJson },
      trace: { suffix: 'trace.csv', kind: 'csv', contents: state.run.exports.traceCsv },
      input: { suffix: 'input.json', kind: 'json', contents: state.run.exports.inputJson },
    };
    const item = map[type];
    if (!item) return;
    const base = state.run.scenario === 'custom' ? 'bms-custom' : `bms-${state.run.scenario}`;
    try {
      const path = await invoke('save_export', {
        default_name: `${base}-${item.suffix}`,
        contents: item.contents,
        kind: item.kind,
      });
      if (path) showToast(`已导出：${path}`);
      else showToast('已取消导出。');
    } catch (error) {
      showToast(`导出失败：${error}`, 'error', 5600);
    }
  }

  function showToast(message, type = '', duration = 3200) {
    const el = $('toast');
    clearTimeout(state.toastTimer);
    el.textContent = message;
    el.className = `toast show${type === 'error' ? ' error' : ''}`;
    state.toastTimer = setTimeout(() => {
      el.className = 'toast';
      state.toastTimer = 0;
    }, duration);
  }

  function showFatal(title, message) {
    $('fatal-title').textContent = title;
    $('fatal-text').textContent = message;
    $('fatal-banner').hidden = false;
  }

  function hideFatal() {
    $('fatal-banner').hidden = true;
  }

  // ---------- wiring / boot ----------

  function bindEvents() {
    $('open-btn').addEventListener('click', () => $('file-input').click());
    $('open-side-btn').addEventListener('click', () => $('file-input').click());
    $('file-input').addEventListener('change', async (event) => {
      const file = event.target.files?.[0];
      event.target.value = '';
      if (file) await openFile(file);
    });

    $('play-btn').addEventListener('click', togglePlay);
    $('reset-btn').addEventListener('click', () => {
      pause();
      seek(0);
    });
    $('prev-btn').addEventListener('click', () => {
      pause();
      seek(state.index - 1);
    });
    $('next-btn').addEventListener('click', () => {
      pause();
      seek(state.index + 1);
    });
    $('timeline').addEventListener('input', (event) => {
      const targetIndex = Number(event.target.value);
      pause();
      seek(targetIndex);
    });
    $('speed-group').addEventListener('click', (event) => {
      const btn = event.target.closest('button[data-speed]');
      if (!btn) return;
      state.speed = Number(btn.dataset.speed) || 1;
      document.querySelectorAll('#speed-group button').forEach((item) => {
        item.classList.toggle('active', item === btn);
      });
    });

    $('scenario-list').addEventListener('click', (event) => {
      const btn = event.target.closest('.scenario-item');
      if (!btn || state.loading) return;
      loadScenario(btn.dataset.id, true);
    });

    $('event-list').addEventListener('click', (event) => {
      const btn = event.target.closest('.event-item');
      if (!btn) return;
      pause();
      seek(Number(btn.dataset.index));
    });

    document.querySelectorAll('[data-export]').forEach((btn) => {
      btn.addEventListener('click', () => exportRun(btn.dataset.export));
    });

    $('story-card').addEventListener('click', (event) => {
      const btn = event.target.closest('[data-open-book]');
      if (!btn) return;
      openLibraryForScenario(btn.dataset.openBook);
    });

    $('tab-physics').addEventListener('click', () => switchView('physics'));
    $('tab-learn').addEventListener('click', () => switchView('learn'));
    $('tab-sim').addEventListener('click', () => switchView('sim'));
    $('tab-analog').addEventListener('click', () => switchView('analog'));
    $('tab-library').addEventListener('click', () => switchView('library'));

    $('learn-lesson-list').addEventListener('click', (event) => {
      const btn = event.target.closest('[data-learn-lesson]');
      if (!btn) return;
      startLesson(btn.dataset.learnLesson);
    });
    $('testbench-plan-list').addEventListener('click', (event) => {
      const btn = event.target.closest('[data-run-plan]');
      if (!btn) return;
      runTestPlan(btn.dataset.runPlan);
    });
    $('testbench-report').addEventListener('click', (event) => {
      if (event.target.closest('#testbench-export')) exportTestReport();
    });
    $('testbench-jump').addEventListener('click', () => {
      const panel = $('testbench-panel');
      if (panel) panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
    $('phys-lesson-exit').addEventListener('click', exitLessonMode);
    $('phys-lesson-restart').addEventListener('click', () => {
      if (state.learn.activeId) startLesson(state.learn.activeId, true);
    });
    $('phys-lesson-current').addEventListener('click', (event) => {
      const option = event.target.closest('[data-quiz-option]');
      if (option) {
        answerLessonQuiz(Number(option.dataset.quizOption));
        return;
      }
      if (event.target.closest('#phys-lesson-next')) {
        advanceLessonStep();
        return;
      }
      if (event.target.closest('#phys-lesson-retry')) {
        state.learn.quizFeedback = null;
        renderLessonBanner();
        return;
      }
      if (event.target.closest('#phys-lesson-map')) {
        exitLessonMode();
        return;
      }
      if (event.target.closest('#phys-lesson-again')) {
        if (state.learn.activeId) startLesson(state.learn.activeId, true);
        return;
      }
      const bookBtn = event.target.closest('[data-open-lesson-book]');
      if (bookBtn) {
        openPhysicsChapter(bookBtn.dataset.openLessonBook);
      }
    });
    PHYS_CHART_IDS.forEach((id) => {
      const chart = $(id);
      if (!chart) return;
      chart.addEventListener('pointerenter', (event) => onPhysChartPointer(id, event));
      chart.addEventListener('pointermove', (event) => onPhysChartPointer(id, event));
      chart.addEventListener('pointerleave', () => endPhysHover(id));
      chart.addEventListener('pointercancel', () => endPhysHover(id));
    });

    $('physics-preset-list').addEventListener('click', (event) => {
      const btn = event.target.closest('[data-phys-preset]');
      if (!btn) return;
      resetPhysics(btn.dataset.physPreset, true);
    });
    $('phys-play-btn').addEventListener('click', togglePhysPlay);
    $('phys-reset-btn').addEventListener('click', () => {
      resetPhysics(state.phys.presetId || 'discharge', true, { keepControls: true });
    });
    $('phys-short-btn').addEventListener('click', triggerPhysShort);
    $('phys-mode-group').addEventListener('click', (event) => {
      const btn = event.target.closest('button[data-mode]');
      if (!btn) return;
      applyPhysControls({ mode: btn.dataset.mode });
    });
    $('phys-current').addEventListener('input', (event) => {
      $('phys-current-label').textContent = `${Number(event.target.value).toFixed(1)} A`;
    });
    $('phys-current').addEventListener('change', (event) => {
      applyPhysControls({ currentA: Number(event.target.value) });
    });
    $('phys-ambient').addEventListener('input', (event) => {
      $('phys-ambient-label').textContent = `${Math.round(Number(event.target.value))} °C`;
    });
    $('phys-ambient').addEventListener('change', (event) => {
      applyPhysControls({ ambientC: Number(event.target.value) });
    });
    $('phys-speed-group').addEventListener('click', (event) => {
      const btn = event.target.closest('button[data-speed]');
      if (!btn) return;
      setPhysSpeed(Number(btn.dataset.speed));
    });
    $('inj-cooling').addEventListener('click', () => {
      const btn = $('inj-cooling');
      btn.classList.toggle('active');
      updatePhysInjectionLabels();
      pushPhysInjections();
    });
    ['inj-v-bias', 'inj-t-bias', 'inj-i-bias'].forEach((id) => {
      $(id).addEventListener('input', updatePhysInjectionLabels);
      $(id).addEventListener('change', pushPhysInjections);
    });
    $('inj-clear').addEventListener('click', clearPhysInjections);
    ['afe-r1', 'afe-r2', 'afe-rc-r', 'afe-rc-c'].forEach((id) => {
      const el = $(id);
      if (!el) return;
      el.addEventListener('input', updatePhysAnalogLabels);
      el.addEventListener('change', pushPhysAnalog);
    });
    $('afe-bits-group').addEventListener('click', (event) => {
      const btn = event.target.closest('[data-afe-bits]');
      if (!btn) return;
      applyPhysAnalog({ ...readPhysAnalogControls(), adcBits: Number(btn.dataset.afeBits) });
    });
    $('afe-presets').addEventListener('click', (event) => {
      const btn = event.target.closest('[data-afe-preset]');
      if (!btn) return;
      const preset = AFE_PRESETS[btn.dataset.afePreset];
      if (preset) applyPhysAnalog(preset);
    });
    $('afe-default-btn').addEventListener('click', () => applyPhysAnalog(AFE_DEFAULTS));
    $('phys-story-card').addEventListener('click', (event) => {
      const btn = event.target.closest('[data-open-phys-book]');
      if (!btn) return;
      openPhysicsChapter(btn.dataset.openPhysBook);
    });
    $('phys-export-btn').addEventListener('click', exportPhysCsv);

    $('library-categories').addEventListener('click', (event) => {
      const btn = event.target.closest('.library-cat');
      if (!btn) return;
      setLibraryCategory(btn.dataset.cat);
    });
    $('library-toc').addEventListener('click', (event) => {
      const btn = event.target.closest('.toc-item[data-chapter-id]');
      if (!btn) return;
      openChapter(btn.dataset.chapterId);
    });
    $('library-home').addEventListener('click', (event) => {
      const chapterBtn = event.target.closest('.chapter-card[data-chapter-id]');
      if (chapterBtn) {
        openChapter(chapterBtn.dataset.chapterId);
        return;
      }
      const categoryBtn = event.target.closest('[data-cat-card]');
      if (categoryBtn) setLibraryCategory(categoryBtn.dataset.catCard);
    });
    $('library-search-input').addEventListener('input', (event) => {
      handleLibrarySearchInput(event.target.value);
    });
    $('library-search-clear').addEventListener('click', () => {
      const input = $('library-search-input');
      input.value = '';
      handleLibrarySearchInput('');
      input.focus();
    });
    $('reader-back-home').addEventListener('click', showLibraryHome);
    $('reader-back-sim').addEventListener('click', () => {
      const back = state.libraryReturnView;
      switchView(back === 'sim' ? 'sim' : back === 'analog' ? 'analog' : 'physics');
    });
    $('reader-prev').addEventListener('click', (event) => {
      if (event.currentTarget.dataset.chapterId) openChapter(event.currentTarget.dataset.chapterId);
    });
    $('reader-next').addEventListener('click', (event) => {
      if (event.currentTarget.dataset.chapterId) openChapter(event.currentTarget.dataset.chapterId);
    });
    $('reader-content').addEventListener('click', (event) => {
      const chapterLink = event.target.closest('a[data-chapter]');
      if (chapterLink) {
        event.preventDefault();
        openChapter(chapterLink.dataset.chapter);
        return;
      }
      const externalLink = event.target.closest('a[data-ext]');
      if (externalLink) {
        event.preventDefault();
        showToast(`外部链接：${externalLink.dataset.ext}（请用浏览器打开）`, '', 4800);
      }
    });
    $('reader-related').addEventListener('click', (event) => {
      const btn = event.target.closest('[data-go-scenario]');
      if (!btn) return;
      const scenario = btn.dataset.goScenario;
      switchView('sim');
      loadScenario(scenario, true);
    });

    $('fatal-close').addEventListener('click', hideFatal);

    window.addEventListener('unhandledrejection', (event) => {
      showFatal('脚本错误', String(event.reason || '未知错误'));
    });
  }

  async function init() {
    bindEvents();
    $('open-btn').hidden = state.view !== 'sim';
    if (!invoke) {
      $('engine-version').textContent = '需要桌面环境';
      setRunState('error', '无法连接引擎');
      showFatal(
        '请通过桌面应用启动',
        '未检测到 Tauri IPC。请在 bms-sim 目录运行 cargo run --release，或双击 bms-sim/launch.cmd。',
      );
      return;
    }
    try {
      const [scenarios, info, libraryIndex, presets, learning, testingPlans] = await Promise.all([
        invoke('list_scenarios'),
        invoke('app_info'),
        invoke('library_index'),
        invoke('physics_presets'),
        invoke('learning_overview'),
        invoke('testing_plans'),
      ]);
      state.scenarios = Array.isArray(scenarios) ? scenarios : [];
      state.physPresets = Array.isArray(presets) ? presets : [];
      state.testbench.plans = Array.isArray(testingPlans) ? testingPlans : [];
      state.learn.lessons = Array.isArray(learning?.lessons) ? learning.lessons : [];
      state.learn.progress = {};
      if (Array.isArray(learning?.progress)) {
        learning.progress.forEach((item) => {
          if (item?.lessonId) state.learn.progress[item.lessonId] = Array.isArray(item.completedStepIds) ? item.completedStepIds : [];
        });
      }
      if (info?.version) {
        $('engine-version').textContent = `Rust engine · v${info.version}`;
      }
      if (libraryIndex) initLibrary(libraryIndex);
      if (window.BMSAnalog) window.BMSAnalog.init({ openBook: openAnalogChapter, applyAfe: applyAnalogFrontEndFromLab });
      renderScenarioList();
      renderPhysPresetList();
      renderLearnView();
      renderLessonBanner();
      renderTestbenchPlans();
      renderTestbenchReport();
      const first = state.scenarios[0]?.id || 'nominal';
      await loadScenario(first, false);
      const firstPreset = state.physPresets[0]?.id || 'discharge';
      await resetPhysics(firstPreset, true);
    } catch (error) {
      setRunState('error', '载入失败');
      showFatal('应用初始化失败', String(error));
    }
  }

  window.BMSPhysics = { applyFrontEnd: applyAnalogFrontEndFromLab };

  init();
})();
