// The page's one packet codec (page/xprs_packet.js) against every packet of
// the specification's corpus: a wire read and written again is the same
// bytes, and its canonical text hashes to the corpus identifier (XPRS.md 5).
// Also the two orders of the tail (sig:/via: before or after m:), and a
// message that only mentions via: or sig: in its words.
//   node test/packet_test.js
const fs = require('fs');
const path = require('path');
const nodeCrypto = require('crypto');
const src = fs.readFileSync(path.join(__dirname, '..', 'page', 'xprs_packet.js'), 'utf8');
const xp = new Function(src + 'return {xpParse, xpEncode, xpGet, xpCanon, xpWithout};')();

let fails = 0;
function check(ok, what) { if (!ok) { console.log('  [FAIL] ' + what); fails++; } }
function pass(what) { console.log('  [PASS] ' + what); }
const sha6 = s => nodeCrypto.createHash('sha256').update(Buffer.from(s, 'utf8')).digest('hex').slice(0, 6);

// The corpus: the specification's, else the app's copy, else one shipped beside the tests.
const where = [path.join(__dirname, '..', '..', 'spec', 'xprs_corpus.json'),
               path.join(__dirname, '..', '..', 'app', 'test', 'xprs_corpus.json'),
               path.join(__dirname, '..', 'spec', 'xprs_corpus.json'),
               path.join(__dirname, 'xprs_corpus.json')].find(p => fs.existsSync(p));
if (where) {
  const corpus = JSON.parse(fs.readFileSync(where, 'utf8'));
  let n = 0, before = fails;
  for (const c of corpus) {
    const w = c.wire, o = xp.xpParse(w);
    check(o !== null, 'parses: ' + w);
    if (!o) continue;
    check(xp.xpEncode(o) === w, 'round trip: ' + w + '\n         got: ' + xp.xpEncode(o));
    if (c.id) check(sha6(xp.xpCanon(w)) === c.id, 'id ' + c.id + ' of ' + w + ' (got ' + sha6(xp.xpCanon(w)) + ')');
    n++;
  }
  if (fails === before) pass(n + ' corpus packets read back byte for byte and hash to their ids');
} else {
  console.log('  [SKIP] no xprs_corpus.json beside this repo');
}

// Both orders of the tail read the same.
const SIG = 'K'.repeat(60);
const oldW = 't:message f:X1QZ3N ts:2026-08-08_14:26:40 sig:' + SIG + ' via:X3A m:hi';
const newW = 't:message f:X1QZ3N ts:2026-08-08_14:26:40 m:hi sig:' + SIG + ' via:X3A';
const a = xp.xpParse(oldW), b = xp.xpParse(newW);
const same = (x, y) => Object.keys(x).length === Object.keys(y).length && Object.keys(x).every(k => x[k] === y[k]);
check(same(a, b), 'the earlier order reads as the new one (same keys and values)');
check(a.m === 'hi' && a.sig === SIG && a.via === 'X3A', 'm:, sig: and via: are their own keys');
check(xp.xpEncode(a) === newW, 'written back in the new order');
check(xp.xpCanon(oldW) === xp.xpCanon(newW) && xp.xpCanon(newW) === 't:message f:X1QZ3N ts:2026-08-08_14:26:40 m:hi',
      'one canonical text for both, without sig: and via:');
check(xp.xpGet(newW, 'via') === 'X3A' && xp.xpGet(newW, 'f') === 'X1QZ3N' && xp.xpGet(newW, 'r') === '',
      'xpGet reads one value, empty when absent');
if (fails === 0) pass('both orders of the tail');

// Words that mention via: or sig: stay words.
const before2 = fails;
const talk = 't:message f:X1QZ3N ts:2026-08-08_14:26:40 m:send it via:X3A or sign with sig:short please';
const t = xp.xpParse(talk);
check(t.m === 'send it via:X3A or sign with sig:short please' && t.sig === undefined && t.via === undefined,
      'a message that mentions via:/sig: stays whole');
check(xp.xpEncode(t) === talk, 'and is written back unchanged');
const tail = talk + ' sig:' + SIG + ' via:X3A,X3B';
const t2 = xp.xpParse(tail);
check(t2.m === t.m && t2.sig === SIG && t2.via === 'X3A,X3B', 'with a real tail after it, only the tail is taken off');
check(xp.xpCanon(tail) === talk, 'the canonical text keeps the words whole');
if (fails === before2) pass('a message mentioning via:/sig: stays whole');

// What a broken copy leaves after via: is never words (Global, 2026-12-20:
// a Bluetooth hop sent an earlier copy's tail after the real end). The
// exact wires TANK2 held, beside the clean copy each one is.
const before4 = fails;
const realSig = 'VT(J,>%l@j=%dDWfZk&mN$?kY<E^uYJCu?*Ng=42(ryI^o6oQ,ob4n3-mN6_';
const cleanW = 't:message f:X1MCHJ ts:2026-12-20_04:28:03 r:7f69b2 m:i mean donating even a bit of storage / network is great sig:' + realSig;
for (const junk of [' via:X3PTZM,X3K9Y4,X333SM K9Y4,X333SM', ' via:X3PTZM,X3K9Y4,X333SM K9Y4,X333SM via:X1V7L6',
                    ' via:X3PTZM,X3K9Y4,X333SM ,X1V7L6,X333SM', ' via:X3PTZM v', ' via:X3PTZM via:X3S']) {
  const d = xp.xpParse(cleanW + junk);
  check(d.m === 'i mean donating even a bit of storage / network is great' && d.sig === realSig,
        'the words stay the words after "' + junk + '": ' + JSON.stringify(d));
  check(xp.xpCanon(cleanW + junk) === xp.xpCanon(cleanW), 'the same identifier after "' + junk + '"');
  check(/^X3PTZM/.test(d.via), 'the path is kept after "' + junk + '"');
}
const part = xp.xpParse('t:message f:X1MCHJ ts:2026-12-20_04:27:18 n:1/2 m:another bug (when the cursor stops via:X3PTZM,X3K9Y4,X333SM ,X1V7L6,X333SM');
check(part.m === 'another bug (when the cursor stops' && part.via === 'X3PTZM,X3K9Y4,X333SM' && part.sig === undefined,
      'an unsigned part keeps only its words: ' + JSON.stringify(part));
const nulW = xp.xpParse(cleanW + ' via:X3PTZM,X3K9Y4,X333SM\u0000K9Y4,X333SM via:X3K9Y4');
check(nulW.m === 'i mean donating even a bit of storage / network is great' && nulW.via === 'X3PTZM,X3K9Y4,X333SM' &&
      xp.xpCanon(cleanW + ' via:X3PTZM\u00004.1L4T via:X3N5K5') === xp.xpCanon(cleanW), 'a NUL ends the wire: ' + JSON.stringify(nulW));
const vi = xp.xpParse('t:message f:X1A ts:T n:1/4 m:received both normally, as soon vi via:X1V7L6');
check(vi.m === 'received both normally, as soon' && vi.via === 'X1V7L6', 'a via: cut short before the next relay: ' + JSON.stringify(vi));
const caps = xp.xpParse('t:message f:X1A ts:T m:CQ CQ DE X3AAAA K');
check(caps.m === 'CQ CQ DE X3AAAA K', 'a message in capitals with no trailer stays whole');
if (fails === before4) pass('what a broken copy leaves after via: is never words');

// Writing: key order kept, t first, m/sig/via last, empty values left out, spaces refused.
const before3 = fails;
check(xp.xpEncode({t: 'reaction', f: 'X1A', d: '', ts: 'T', scope: undefined, add: 'like', r: 'abcdef'}) ===
      't:reaction f:X1A ts:T add:like r:abcdef', 'empty values are left out, order kept');
check(xp.xpEncode({sig: 'S'.repeat(60), m: 'hi there', f: 'X1A', t: 'message', n: '1/2'}) ===
      't:message f:X1A n:1/2 m:hi there sig:' + 'S'.repeat(60), 't first, m then sig at the end');
check(xp.xpEncode({t: 'blog', title: 'two words'}) === null, 'a value other than m with a space is refused');
check(xp.xpEncode({f: 'X1A'}) === null && xp.xpParse('f:X1A m:hi') === null, 'no t: is no packet');
if (fails === before3) pass('writing a packet');

if (fails) { console.log(fails + ' failed'); process.exit(1); }
console.log('all passed');
