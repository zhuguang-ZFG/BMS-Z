const test = require('node:test');
const assert = require('node:assert/strict');
const source = require('node:fs').readFileSync(require.resolve('../ui/dc.js'), 'utf8');
const {solveDC:solve,transient} = require('node:vm').runInNewContext(source + '\n({solveDC,transient})');
const parts = [
  {id:'G',type:'G'}, {id:'V',type:'V',value:12},
  {id:'A',type:'R',value:2000}, {id:'B',type:'R',value:1000},
];
const common = [['V.1','G.0'],['V.0','A.0'],['B.1','G.0']];
test('series divider', () => {
  const {volts,amps}=solve({parts,wires:[...common,['A.1','B.0']]});
  assert.ok(Math.abs(volts['B.0']-4)<1e-10);
  assert.ok(Math.abs(amps.V+0.004)<1e-10);
});
test('parallel branches share terminals', () => {
  const {amps}=solve({parts,wires:[...common,['B.0','A.0'],['A.1','B.1']]});
  assert.ok(Math.abs(amps.V+0.018)<1e-10);
});
test('shorted source', () => assert.throws(()=>solve({parts,wires:[...common,['V.0','G.0']]}),/短接/));
test('floating subnetwork', () => assert.throws(()=>solve({parts,wires:[]}),/浮空/));
test('missing reference', () => assert.throws(()=>solve({parts:parts.slice(1),wires:[]}),/接地/));

function series(type,value,resistance=1000,voltage=5) {
  return {parts:[parts[0],{...parts[1],value:voltage},{...parts[2],value:resistance},{id:'B',type,value}],
    wires:[...common,['A.1','B.0']]};
}
test('DC capacitor open, inductor short',()=>{
  assert.equal(solve(series('C',10)).amps.B,0);
  assert.ok(Math.abs(solve(series('L',100)).amps.B-0.005)<1e-10);
});
test('RC charges and discharges at 10 ms time constant',()=>{
  const f=transient(series('C',10),100,true);
  assert.equal(f.length,500);
  assert.ok(Math.abs(f[49].volts['B.0']-5*(1-Math.exp(-1)))<0.02);
  assert.ok(f[249].volts['B.0']>4.95 && f[250].amps.B<0);
  assert.ok(f[499].volts['B.0']<0.04);
});
test('RL current at 1 ms time constant',()=>{
  const f=transient(series('L',100,100),5);
  assert.ok(Math.abs(f[99].amps.B-0.05*(1-Math.exp(-1)))<0.0001);
  assert.ok(f[499].amps.B>0.049);
});
test('diode conduction, reverse leakage and pulse turnoff',()=>{
  const c=series('D',0.7);
  assert.ok(Math.abs(solve(c).amps.B-4.3/1001)<1e-10);
  assert.ok(Math.abs(solve(series('D',0.7,1000,-5)).amps.B)<1e-9);
  assert.equal(transient(c,10,true)[250].amps.B,0);
});
test('invalid duration rejected',()=>assert.throws(()=>transient(series('C',10),0),/时长/));
