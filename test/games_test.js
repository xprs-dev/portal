// The text games in the page: the terminal screen (page/xprs_term.js) and the
// lock of what a game keeps (gmLock), against the same values as the core
// (term_screen.dart, person_kv_lock.dart).   node test/games_test.js
const fs = require('fs'), path = require('path'), nc = require('crypto');
const rd = f => fs.readFileSync(path.join(__dirname, '..', 'page', f), 'utf8');
const page = rd('chat_page.html');
let fails = 0;
const check = (ok, what, x) => { console.log((ok ? '  [PASS] ' : '  [FAIL] ') + what + (ok ? '' : '  -- ' + JSON.stringify(x))); if (!ok) fails++; };
const pick = n => { const i = page.indexOf('function ' + n + '('); let d = 0, j = page.indexOf('{', i); for (; ; j++) { if (page[j] === '{') d++; else if (page[j] === '}' && --d === 0) break; } return page.slice(i, j + 1); };

const Term = new Function(rd('xprs_term.js') + ';return XprsTerm;')();
const E = '\x1b[';
let t = new Term(10, 4);
t.write('one\r\ntwo\r' + E + 'Kthree');
check(t.text(0) === 'one' && t.text(1) === 'three', 'CR, LF and a cleared line', t.rows);
t = new Term(10, 4); t.write('0123456789ab');
check(t.text(0) === '0123456789' && t.text(1) === 'ab', 'a long line wraps', t.text(1));
t = new Term(10, 4); t.write('0123456789\r\nx');
check(t.rows.length === 2 && t.text(1) === 'x', 'a full line and CR LF is one line down', t.rows.length);
t = new Term(40, 4); t.write(E + '38;5;11m  1. ' + E + '0mDeal' + E + '1;31mred' + E + '7mon' + E + '0m.');
check(JSON.stringify(t.runs(0).map(r => [r.t, r.fg, r.bg, r.b])) === JSON.stringify([['  1. ', 11, -1, false], ['Deal', -1, -1, false], ['red', 1, -1, true], ['on', 0, 1, true], ['.', -1, -1, false]]), 'colours, bold and inverse', t.runs(0));
check(t.html(0).indexOf('<span style="color:#f5f543;">  1. </span>Deal') === 0, 'as HTML', t.html(0));
t = new Term(20, 4); t.write('<b>&\u{1F409}x');
check(t.html(0) === '&lt;b&gt;&amp;\u{1F409}x' && t.rows[0].c.length === 6, 'escaped, a picture letter is one', t.html(0));
t = new Term(20, 4); t.write(E + '38;5;'); t.write('203mA');
check(t.runs(0)[0].fg === 203, 'a colour cut between two answers');
t = new Term(20, 5); t.write('a\r\nb\r\nc' + E + '2A\r' + E + 'JZ');
check(t.rows.length === 1 && t.text(0) === 'Z', 'up two rows and the rest cleared', t.rows.length);
t = new Term(20, 5); t.write('old' + E + '2J' + E + 'Hnew');
check(t.text(0) === 'old' && t.text(1) === 'new', 'a new page keeps the old one above');
t = new Term(20, 5); for (let i = 0; i < 1000; i++) t.write(i + '\r\n');
check(t.rows.length <= 606 && t.gone + t.rows.length === 1001, 'old rows go, and are counted', [t.rows.length, t.gone]);
t = new Term(40, 20);
t.write(E + '38;5;11m  1. ' + E + '0mHit\r\n  2. X1ABCD 40 gold\r\n' + E + '38;5;11m  x. ' + E + '0mLook\r\n');
check(JSON.stringify(t.choices(0)) === '[{"key":"1","row":0},{"key":"x","row":2}]', 'choices by their colour, a board is none', t.choices(0));
const rgb = new Function(rd('xprs_term.js') + ';return termRgb;')();
check(rgb(203) === '#ff5f5f' && rgb(243) === '#767676' && rgb(16) === '#000000' && rgb(1) === '#cd3131', 'the 256 colours', [rgb(203), rgb(243)]);

const key = nc.randomBytes(32);
const lock = (priv, ext) => new Function('priv', 'extMode', rd('xprs_crypto.js').split('// ---- node test against')[0] +
  'function u8(s){return new Uint8Array(Buffer.from(s));}' + pick('gmLock') + ';return gmLock();')(priv, ext);
check(lock(new Uint8Array(key), false) === nc.createHmac('sha256', 'xprs-person-kv-v1').update(key.toString('hex')).digest('hex'), 'the lock is that of SSH and the app');
check(lock(null, true) === '', 'a key in an extension: none');
const from = new Function('location', pick('gmFromAddress') + ';return gmFromAddress();');
check(from({ hash: '#game=Dragon' }) === 'dragon' && from({ hash: '#games' }) === '' && from({ hash: '#g=X5ABC' }) === null && from({ hash: '#game="><x' }) === null, 'the link of a game');
console.log(fails ? fails + ' FAILED' : 'ok'); process.exit(fails ? 1 : 0);
