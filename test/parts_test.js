// A split chat message (page/chat_page.html joinPart): the n:k/N parts of one
// (f, ts) become one bubble once all are in, joined with one space (XPRS.md
// 6.6), the head of part 1 (file:) kept and n: dropped; a hole is not shown.
//   node test/parts_test.js
const fs = require('fs');
const path = require('path');
const page = fs.readFileSync(path.join(__dirname, '..', 'page', 'chat_page.html'), 'utf8');
const packet = fs.readFileSync(path.join(__dirname, '..', 'page', 'xprs_packet.js'), 'utf8');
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
// The page's state around joinPart, stubbed: one peer key, a seal opened
// as base64 of its words ('bad' cannot be opened), identifiers by length.
const api = new Function('var partSets={},keys={X106QR:1},keyMiss={},plainCache={},extMode=false,priv=0,mycall="X58QRA";' +
  'function canSign(){return true}function fetchKey(){}function rerender(){}' +
  'function wireId(w){return "id"+w.length}' +
  'function openBody(p,k,x){return x==="bad"?null:atob(x)}' +
  pick('baseCall') + packet + pick('partWords') + pick('joinPart') + 'return {joinPart};')();

let fails = 0;
function check(ok, what) { console.log((ok ? '  [PASS] ' : '  [FAIL] ') + what); if (!ok) fails++; }

const head = 't:message f:X106QR d:X58QRA ts:2026-11-23_20:11:17 file:abc.jpg size:8690';
const part = (k, of, m, sig) => ({from: 'X106QR', ts: 1, sig: sig || 'unsigned',
  wire: head + ' n:' + k + '/' + of + (k === of ? ' sig:S' : '') + ' m:' + m});

check(api.joinPart({from: 'A', wire: 't:message f:A m:hi'}).wire === 't:message f:A m:hi',
  'a whole message passes through');
check(api.joinPart(part(3, 3, 'c', 'verified')) === null, 'the last part alone is not shown');
check(api.joinPart(part(1, 3, 'a\u2028b')) === null, 'nor two of three');
const whole = api.joinPart(part(2, 3, 'x'));
check(whole && whole.wire === head + ' m:a\u2028b x c', 'all in: one message, parts joined in order');
check(whole && whole.sig === 'verified', "the whole carries the last part's signature state");
check(api.joinPart(part(1, 3, 'a\u2028b')) === whole, 'a repeated part gives the same message');
check(api.joinPart({from: 'A', wire: 't:message f:A n:9/2 m:x'}) === null, 'a part beyond its count is dropped');

// XPRS.md 4: the last part ends m:<text> sig:<sig>; the signature is no
// part of the words.
const SIG = 'K'.repeat(60), h2 = head.replace('20:11:17', '20:12:00');
const part2 = (k, of, m) => ({from: 'X106QR', ts: 2, sig: k === of ? 'verified' : 'unsigned',
  wire: h2 + ' n:' + k + '/' + of + ' m:' + m + (k === of ? ' sig:' + SIG : '')});
check(api.joinPart(part2(1, 2, 'first half')) === null, 'new order: one of two waits');
const w2 = api.joinPart(part2(2, 2, 'second half'));
check(w2 && w2.wire === h2 + ' m:first half second half', 'new order: the sig: after the last part is not text');
check(w2 && w2.sig === 'verified', 'new order: the whole carries the signature state');

// A private message's parts are each sealed on their own (6.2): each is
// opened and the words joined; drawn sealed, its parts' identifiers kept
// for their receipts. A part that cannot be opened says so in its place.
const h3 = 't:message f:X106QR d:X58QRA ts:2026-11-23_20:13:00 r:abc123';
const sealedPart = (k, of, x) => ({from: 'X106QR', ts: 3, sig: k === of ? 'verified' : 'unsigned',
  wire: h3 + ' n:' + k + '/' + of + ' x:' + x + (k === of ? ' sig:' + SIG : '')});
check(api.joinPart(sealedPart(3, 3, btoa('three'))) === null, 'sealed: the last part alone is not shown');
check(api.joinPart(sealedPart(1, 3, btoa('one'))) === null, 'sealed: nor two of three');
const w3 = api.joinPart(sealedPart(2, 3, btoa('two')));
check(w3 && w3.plain === 'one two three', 'sealed: all in, opened and joined in order');
check(w3 && w3.sealed === true, 'sealed: drawn as sealed');
check(w3 && w3.wire === h3 + ' m:one two three', 'sealed: the whole has no x:, n: or sig:');
check(w3 && w3.partIds.length === 3, "sealed: each part's identifier kept for its receipt");
check(w3 && w3.sig === 'verified', "sealed: the whole carries the last part's signature state");
const h4 = h3.replace('20:13:00', '20:14:00');
api.joinPart({from: 'X106QR', ts: 4, wire: h4 + ' n:1/2 x:bad'});
const w4 = api.joinPart({from: 'X106QR', ts: 4, wire: h4 + ' n:2/2 x:' + btoa('end')});
check(w4 && /could not be opened/.test(w4.plain) && /end$/.test(w4.plain), 'sealed: a part that cannot be opened says so');

if (fails) { console.log(fails + ' failed'); process.exit(1); }
console.log('all passed');
