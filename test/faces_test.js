// The drawn pictures (page/xprs_faces.js) are the app's (generated_avatar.dart):
// the same SVG for the same callsign, so a person wears one face everywhere.
//   node test/faces_test.js [dart.jsonl]
// faces_ref.jsonl holds [seed, svg] lines the app's generatedAvatarSvg wrote;
// after a change to the app's generator, write them again and port the change.
const fs = require('fs');
const path = require('path');
const src = fs.readFileSync(path.join(__dirname, '..', 'page', 'xprs_faces.js'), 'utf8');
const {faceSvg} = new Function(src + 'return {faceSvg};')();
let fails = 0;
function check(ok, what) { console.log((ok ? '  [PASS] ' : '  [FAIL] ') + what); if (!ok) fails++; }
const ref = process.argv[2] || path.join(__dirname, 'faces_ref.jsonl');
const rows = fs.readFileSync(ref, 'utf8').split('\n').filter(l => l.startsWith('[')).map(l => JSON.parse(l));
let bad = rows.filter(([s, svg]) => faceSvg(s, s.startsWith('X6') ? 'Maps (X6)' : '') !== svg);
bad.slice(0, 3).forEach(([s, svg]) => { console.log('    ' + s + '\n    app:  ' + svg.slice(0, 300) + '\n    page: ' + faceSvg(s, s.startsWith('X6') ? 'Maps (X6)' : '').slice(0, 300)); });
check(rows.length > 60 && bad.length === 0, rows.length + ' callsigns draw as the app draws them (' + bad.length + ' differ)');
check(faceSvg('X1HPNX') === faceSvg('x1hpnx-3'), 'case and SSID do not change the face');
console.log(fails ? fails + ' failed' : 'all passed');
process.exit(fails ? 1 : 0);
