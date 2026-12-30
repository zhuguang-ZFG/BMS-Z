const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const window = {};
const sandbox = vm.createContext({ window });
for (const name of ['experiments', 'analog']) {
  const code = fs.readFileSync(path.join(__dirname, '../ui', name + '.js'), 'utf8');
  vm.runInContext(code.replace('window.BMSAnalog = { init, render };',
    'window.labTests = { LABS, CALC, SCHEM, CHART, getCtrl };'), sandbox);
}
const { LABS, CALC, SCHEM, CHART, getCtrl } = window.labTests;
const chapters = new Set(require('../data/library.json').chapters.map(c => c.id));
const examples = {
  "pulse": {
    "r": 5,
    "width": 2
  },
  "rl": {
    "r": 50,
    "l": 10
  },
  "highpass": {
    "r": 5
  },
  "resonance": {
    "r": 40,
    "l": 25,
    "c": 1000
  },
  "led": {
    "r": 300
  },
  "zener": {
    "r": 330
  },
  "half": {
    "v": 10
  },
  "bridge": {
    "v": 8,
    "c": 470
  },
  "bjt": {
    "drive": 3.3,
    "rb": 4
  },
  "mos": {
    "drive": 5
  },
  "pwm": {
    "d": 50,
    "r": 20,
    "c": 500
  },
  "invert": {
    "rf": 30
  },
  "integrate": {
    "r": 3,
    "c": 50
  },
  "timer": {
    "a": 6,
    "b": 12,
    "c": 50
  }
};

test('catalog has unique ids and offline reading', () => {
  assert.equal(new Set(LABS.map(lab => lab.id)).size, 20);
  for (const lab of LABS) assert.ok(chapters.has(lab.chapterId), lab.id);
});
for (const [id, settings] of Object.entries(examples)) {
  test(id + ' has a reachable solution and finite plots', () => {
    const lab = LABS.find(l => l.id === id);
    const defaults = getCtrl(lab);
    const solution = { ...defaults, ...settings };
    assert.ok(CALC[id](defaults).tasks.some(t => !t.ok));
    assert.ok(CALC[id](solution).tasks.every(t => t.ok));
    const cases = [solution, defaults];
    for (const {key, min, max, step} of lab.controls) {
      const value = solution[key];
      assert.ok(value >= min && value <= max);
      const ticks = (value-min)/step;
      assert.ok(Math.abs(ticks-Math.round(ticks)) < 1e-7);
      cases.push({...defaults, [key]:min}, {...defaults, [key]:max});
    }
    for (const c of cases) {
      const m = CALC[id](c);
      assert.doesNotMatch(SCHEM[id](c,m) + CHART[id](c,m) + JSON.stringify(m.metrics), /NaN|Infinity|undefined/);
      assert.ok(m.plot.series.every(s => s.points.every(([x,y]) => Number.isFinite(x+y))));
    }
  });
}
