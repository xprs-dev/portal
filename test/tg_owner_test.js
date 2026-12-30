// Whom the page inside Telegram sends the launch data to (page/chat_page.html
// tgClaims, tgKeyAsk): whoever holds it can ask the real phone for the key, so
// a callsign that only claims the account must never get it.
//   node test/tg_owner_test.js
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
const check = (ok, what) => { console.log((ok ? '  [PASS] ' : '  [FAIL] ') + what); if (!ok) fails++; };

function run(answer, { kept = {}, mycall = 'X1GUEST', typed = null } = {}) {
  const got = { sent: [], used: [], state: null };
  const f = new Function('got', 'answer', 'kept', 'mycall', 'typed', codec + `
    var tgLink=null,extMode=false,priv=1,sess=1;
    var XprsTg={user:function(){return {id:77};},on:function(){return true;},
      kept:function(k,cb){cb(kept[k]||null);}};
    function getJSON(u,cb){cb(answer);}
    function accList(){return [];} function accIndex(){return -1;}
    function nsecDecode(v){return v;} function pubkeyX(k){return k;} function npubEncode(k){return k;}
    function callsignFromNpub(k){return k;}
    function tgKeyUse(b){got.used.push(b);} function tgKeySend(x,u){got.sent.push(x);} function tgBar(){}
    function snack(t){got.said=t;} function el(){return {value:typed};}
    ` + ['baseCall', 'tgClaims', 'tgKeyAsk', 'tgNamed'].map(pick).join('\n') + `
    tgKeyAsk(); got.state=tgLink&&tgLink.state; if(typed!==null)tgNamed();`);
  f(got, answer, kept, mycall, typed);
  return got;
}
const row = (c, data = 'TG77', sig = 'verified') =>
  ({ sig, wire: `t:identity f:${c} ts:2026-12-30_10:00:00 idtype:telegram data:${data} sig:${'a'.repeat(60)}` });

let g = run({ rows: [row('X1REAL')], proven: true });
check(g.sent.join() === 'X1REAL', 'a proven owner is asked at once');
g = run({ rows: [row('X1EVIL')] });
check(!g.sent.length && g.state === 'name', 'one claim alone gets nothing: the person is asked');
g = run({ rows: [row('X1EVIL'), row('X1EVL2'), row('X1REAL')] });
check(!g.sent.length && g.state === 'name', 'nor do several');
g = run({ rows: [row('X1EVIL')] }, { typed: ' x1real ' });
check(g.sent.join() === 'X1REAL', 'the callsign the person types is asked, also when false claims hid it');
g = run({ rows: [row('X1EVIL')] }, { typed: 'EVIL' });
check(!g.sent.length && /X1/.test(g.said), 'what is no callsign is asked for again');
g = run({ rows: [row('X1EVIL'), row('X1REAL')] }, { kept: { xprs_nsec_X1REAL: 'X1REAL' } });
check(g.used.join() === 'X1REAL' && !g.sent.length, 'a key given before is used, whoever claims the account');
g = run({ rows: [row('X1EVIL'), row('X1ME')] }, { mycall: 'X1ME' });
check(!g.sent.length && !g.state, 'who is in already stays in');
g = run({ rows: [row('X1OTHR', 'TG78'), row('X1FAKE', 'TG77', 'forged')], proven: true });
check(!g.sent.length && !g.state, 'another account, or a forged signature, is nobody');

console.log(fails ? `\n${fails} FAILED` : '\nall passed');
process.exit(fails ? 1 : 0);
