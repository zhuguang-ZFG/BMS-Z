const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

// Run playback and CSV export with a simulated Tauri response and no WebView.
const source = fs.readFileSync(path.join(__dirname, '../ui/app.js'), 'utf8');
for (const leaveTab of [false, true]) {
  test(leaveTab ? 'cutoff during tab change' : 'fast-forward cutoff', async () => {
    const short = { timeS: 1.5, currentA: 90, measuredCurrentA: 2, packV: 1,
      switchClosed: true, switchCommanded: true, shortActive: true, faults: [] };
    const trip = { ...short, timeS: 1.6, measuredCurrentA: 89, switchCommanded: false, faults: ['SCD'] };
    const open = { ...trip, timeS: 1.63, currentA: 0, switchClosed: false };
    let csv;
    const core = { async invoke(command, args) {
      if (command === 'physics_step') return [short, trip, open];
      assert.equal(command, 'save_export');
      csv = args.contents;
    } };
    const window = { __TAURI__: { core }, renders: [] };
    vm.runInNewContext(source.replace('  init();',
      '  Object.assign(window, {state, physLoop, exportPhysCsv});' +
      '  renderPhysicsDynamic = f => window.renders.push(f.timeS);' +
      '  updateRunState = updatePhysTransport = showToast = () => {};'), { window, performance });
    const { state } = window;
    state.view = 'physics';
    state.phys.playing = true;
    state.phys.prevFrame = { switchClosed: true, faults: [] };
    window.physLoop(100);
    if (leaveTab) {
      state.view = 'book';
      state.phys.resumeOnReturn = true;
    }
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(state.phys.playing, false);
    assert.equal(state.phys.resumeOnReturn, false);
    assert.deepEqual(window.renders, leaveTab ? [] : [1.63]);
    assert.deepEqual(Array.from(state.phys.events, e => e.time), [1.63, 1.6, 1.5]);
    await window.exportPhysCsv();
    const [header, ...rows] = csv.trim().split('\n').map(line => line.split(','));
    const column = key => rows.map(row => Number(row[header.indexOf(key)]));
    assert.deepEqual(column('time_s'), [1.5, 1.6, 1.63]);
    assert.deepEqual(column('current_a'), [90, 90, 0]);
    assert.deepEqual(column('current_meas_a'), [2, 89, 89]);
    assert.deepEqual(column('short_active'), [1, 1, 1]);
    assert.deepEqual(column('switch_closed'), [1, 1, 0]);
  });
}
