// The map's markers (page/chat_page.html mapCluster, mapKind): stations near
// each other ON THE SCREEN are one bubble, so the same stations merge when
// the map is far out and come apart when it is close; and what a station is,
// for the filter over the map, whatever machine it runs on.
//   node test/map_cluster_test.js
const fs = require('fs');
const path = require('path');
const page = fs.readFileSync(path.join(__dirname, '..', 'page', 'chat_page.html'), 'utf8');
const pick = name => {
  const i = page.indexOf('function ' + name + '(');
  if (i < 0) throw new Error('no ' + name + ' in the page');
  let depth = 0, j = page.indexOf('{', i);
  for (; j < page.length; j++) {
    if (page[j] === '{') depth++;
    else if (page[j] === '}' && --depth === 0) break;
  }
  return page.slice(i, j + 1);
};
const sizeVars = page.match(/var MAP_R_MIN=[^;]*;/)[0];
const api = new Function(pick('mapCluster') + pick('mapKind') + pick('mapDiscSize') + pick('mapFanOut') + pick('mapCountText') + pick('mapMercator') +
  sizeVars + 'return {mapCluster, mapKind, mapDiscSize, mapFanOut, mapCountText, mapMercator};')();

let fails = 0;
function check(ok, what) { console.log((ok ? '  [PASS] ' : '  [FAIL] ') + what); if (!ok) fails++; }

// Web Mercator in pixels, as Leaflet's project() at zoom z.
const project = z => ll => {
  const s = 256 * Math.pow(2, z), lat = ll[0] * Math.PI / 180;
  return { x: (ll[1] + 180) / 360 * s, y: (1 - Math.log(Math.tan(lat) + 1 / Math.cos(lat)) / Math.PI) / 2 * s };
};
// The screenshot's stations: two squares near Mannheim, one near Darmstadt,
// the archiver near Weinheim.
const pts = [
  { call: 'X1AAA', ll: [49.5, 8.5] }, { call: 'X1BBB', ll: [49.5, 8.5] },
  { call: 'X1CCC', ll: [49.75, 8.65] },
  { call: 'X1DDD', ll: [48.78, 9.18] },               // Stuttgart, further off
];
const sizes = cs => cs.map(c => c.pts.length).sort((a, b) => b - a).join(',');

let cs = api.mapCluster(pts, project(6), 44);
check(sizes(cs) === '3,1', 'zoomed out (6): the two squares near each other are one bubble of 3: ' + sizes(cs));
cs = api.mapCluster(pts, project(4), 44);
check(sizes(cs) === '4', 'further out (4): everything one bubble of 4: ' + sizes(cs));
cs = api.mapCluster(pts, project(10), 44);
check(sizes(cs) === '2,1,1', 'close (10): apart, and one square\'s two stay one bubble: ' + sizes(cs));
cs = api.mapCluster(pts, project(18), 44);
check(cs.find(c => c.pts.length === 2), 'stations in the very same square never come apart (listed instead)');
check(api.mapCluster([], project(5), 44).length === 0, 'nothing placed: no bubble');

// A thousand stations in one area: one pass, a handful of bubbles.
const many = [];
for (let i = 0; i < 1000; i++) many.push({ call: 'X1' + i, ll: [49 + (i % 40) * 0.01, 8 + Math.floor(i / 40) * 0.01] });
const t0 = Date.now();
cs = api.mapCluster(many, project(8), 44);
check(cs.length < 10 && cs.reduce((n, c) => n + c.pts.length, 0) === 1000,
  'a thousand stations: ' + cs.length + ' bubbles, none lost, ' + (Date.now() - t0) + ' ms');

// A circle's area is how many are there, against the busiest place in view.
const D = (n, top) => api.mapDiscSize(n, top);
const r = n => D(n, 10000) / 2;
check(D(2, 10000) < D(100, 10000) && D(100, 10000) < D(1000, 10000) && D(1000, 10000) < D(10000, 10000),
  'bigger with more: ' + [2, 100, 1000, 10000].map(n => D(n, 10000)).join(' ') + ' px');
check(D(10000, 10000) >= 4 * D(2, 10000), 'ten thousand is plainly bigger than two: ' + D(10000, 10000) + ' vs ' + D(2, 10000));
check(Math.abs((r(10000) - r(2)) / (r(2500) - r(2)) - 2) < 0.1, 'area, not width, follows the count (4x as many, 2x the radius beyond the smallest)');
check(D(3, 3) === D(3, 60), 'a quiet view does not blow three stations up to the largest size');
check(D(2, 10000) >= 22, 'the smallest still a finger to tap: ' + D(2, 10000) + ' px');
// Opening a place fans its stations out a finger apart, none on another.
for (const n of [2, 5, 9, 10, 24]) {
  const f = api.mapFanOut(n);
  let min = 1e9;
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) min = Math.min(min, Math.hypot(f[i].x - f[j].x, f[i].y - f[j].y));
  check(f.length === n && min >= 26, n + ' fanned out, at least ' + Math.round(min) + ' px apart');
}
check([7, 840, 1000, 1240, 35400, 1200000].map(api.mapCountText).join(' ') === '7 840 1k 1.2k 35k 1.2M',
  'counts short enough for a disc: ' + [7, 840, 1000, 1240, 35400, 1200000].map(api.mapCountText).join(' '));
// The page's own projection is the map's: the same pixels as project().
const pm = api.mapMercator(7), pl = project(7);
check([[49.41, 8.69], [-33.9, 151.2], [64.1, -21.9]].every(ll => Math.abs(pm(ll).x - pl(ll).x) < 1e-6 && Math.abs(pm(ll).y - pl(ll).y) < 1e-6),
  'its own Web Mercator gives the pixels Leaflet does');
check(api.mapKind({ call: 'X3PTZM', serve: ['archive'] }) === 'archive', 'a server that archives: an archiver');
check(api.mapKind({ call: 'X1ABC', serve: ['archive', 'files'] }) === 'archive', 'any callsign announcing serve:archive is an archiver');
check(api.mapKind({ call: 'X1ABC', serve: [] }) === 'people', 'a person');
check(api.mapKind({ call: 'X3BRD', serve: ['relay'] }) === 'other', 'a board that relays: another station');

if (fails) { console.log(fails + ' failed'); process.exit(1); }
console.log('all passed');
