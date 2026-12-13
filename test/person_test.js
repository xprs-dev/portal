// A person's page shows what they signed (page/chat_page.html personOf):
// an unsigned or forged copy under their name is left out. The case is the
// one seen on xprs.dev/x1watt (2026-12-13): a relay inserted via: ahead of
// m: and cut the wire at 200 bytes, so the signature no longer closed it and
// was read as part of the words; the server kept it as an unsigned row.
//   node test/person_test.js
const fs = require('fs');
const path = require('path');
const page = fs.readFileSync(path.join(__dirname, '..', 'page', 'chat_page.html'), 'utf8');
const codec = fs.readFileSync(path.join(__dirname, '..', 'page', 'xprs_packet.js'), 'utf8');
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
let fails = 0;
function check(ok, what) { console.log((ok ? '  [PASS] ' : '  [FAIL] ') + what); if (!ok) fails++; }

const personOf = new Function(codec + '\n' +
  'function baseCall(c){return String(c).split("-")[0].toUpperCase();}\n' +
  'function blogPosts(){return [];}\nfunction wireId(w){return w;}\nfunction mapPos(p){return p;}\n' +
  pick('personOf') + '\nreturn personOf;')();

const good = 't:status f:X1WATT ts:2026-12-10_12:04:40 m:1.17.0 is now released, should arrive ' +
  'tomorrow for those updating from F-Droid sig:Z[qRm@8+[0d6nsQs1NgWP<_Xw17h7_]ESU3+6q>d-<czVN!LG?RwC@iys%JE';
const cut = 't:status f:X1WATT ts:2026-12-10_12:04:40 via:X3SQS6 m:1.17.0 is now released, should arrive ' +
  'tomorrow for those updating from F-Droid sig:Z[qRm@8+[0d6nsQs1NgWP<_Xw17h7_]ESU3+6q>d-<czVN!LG?RwC@iys%JE vi';
const row = (id, wire, sig, heardTs) => ({ id, wire, sig, from: 'X1WATT', type: 'status', ts: 1796904280, heardTs });

let p = personOf('X1WATT', [row('94de59', cut, 'unsigned', 1796909259), row('58a878', good, 'verified', 1796904281)]);
check(p.statuses.length === 1, 'one status: the cut, unsigned copy is not theirs');
check(p.statuses[0] && p.statuses[0].text.indexOf('sig:') < 0, 'its words carry no signature');
check(p.statuses[0] && /F-Droid$/.test(p.statuses[0].text), 'the words end where the author ended them');

p = personOf('X1WATT', [row('a', good, 'none'), row('b', good, 'forged')]);
check(p.statuses.length === 0, "a board's unsigned row (sig:none) and a forged one are left out");

p = personOf('X1WATT', [row('c', good, 'unverified')]);
check(p.statuses.length === 1, 'signed but its key not known here yet: still shown');

console.log(fails ? `\n${fails} FAILED` : '\nall passed');
process.exit(fails ? 1 : 0);
