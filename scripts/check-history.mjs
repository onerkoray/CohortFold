// Compare the homepage counts to the default synthetic Studio calculation.
// Run only on a trusted checkout. Child code has no dependency on the DOM.
import {readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import assert from 'node:assert/strict';
const read = name => readFileSync(new URL('../'+name, import.meta.url),'utf8');
const studio = name => read('engine/studio/'+name+'.js');
const defaults = studio('history-ui').match(/^const hDefault=.*;$/m);
assert.ok(defaults, 'Review changes to the default scenario');
const input = [studio('simulation'),studio('history'),defaults[0],
  'console.log(JSON.stringify(hSim(hDefault).metrics))'].join('\n');
const actual = JSON.parse(execFileSync(process.execPath,['-'],{input,encoding:'utf8'}));
assert.equal(actual.cohort,108);
assert.equal(actual.min_k,5);
const counts = actual.series.map(x=>[x.fixed.below_k,x.history.below_k,x.history.composition_below_k]);
const displayed = JSON.parse(read('web/site.js').match(/const series = (\[.*\]);/)[1]);
assert.deepEqual(displayed,counts);
assert.deepEqual(counts.at(-1),[6,49,41],'Review the README, guide and product example');
const html = read('web/index.html');
for (const [i,cls] of ['orange','blue'].entries()){
  const line=html.match(new RegExp('<g class="'+cls+'"><polyline class="trace" points="([^"]+)"'));
  assert.ok(line, cls);
  assert.deepEqual(line[1].split(' '),counts.map((v,j)=>(48+132*j)+','+(178-3*v[i])));
}
console.log('PASS synthetic cohort, individual counts, combined counts and chart geometry');
