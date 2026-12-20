// ---- the XPRS packet, read and written in ONE place (XPRS.md 4, 4.10) ----
// The page's only packet codec, the browser's twin of the core's XprsPacket
// (a page cannot run the Dart core, and a board serves it offline). Nothing
// else in the page splits a wire on ' m:', runs a regex over one, or glues
// 't:'+... by hand: it calls these, so a change of the format is one change
// here (2026-12-08: the m:, sig:, via: order). test/packet_test.js holds it to
// every packet in the specification.
//
// A packet is handled as its JSON form: a plain object, keys in wire order,
// every value a string, `m` the words alone.
var XP_KEY=/^[a-z][a-z0-9]{0,15}$/;
/* The fields after m: (section 4): sig:, then via:. The message is m:'s
 * value only; what follows it belongs to those two and is never words. The
 * boundary is the last sig: of its own shape (no space, 40 or more
 * characters) after which nothing but trailer is left, or, unsigned, the
 * first via: list after which nothing but trailer is left. Trailer is a
 * via: list and what broken copies leave beside it: a via: cut short and
 * pieces of callsign lists. Seen 2026-12-20 on Global, from a Bluetooth hop
 * that sent an earlier, longer copy's tail after the real end
 * (`... sig:<sig> via:X3PTZM,X3K9Y4,X333SM K9Y4,X333SM`): the signature was
 * read as words and the room showed the message twice. The core's
 * XprsPacket._trailer is the same rule. */
var XP_SIG_AT=/ sig:(\S{40,})/g;
var XP_VIA_AT=/ via:[A-Za-z0-9\/-]/g;
var XP_TRAILER_TOKEN=/^(?:v|vi|via|via:[A-Za-z0-9,\/-]*|[A-Z0-9,\/-]+)$/;
var XP_WHOLE_CALL=/^[A-Za-z0-9\/-]+$/;
function xpOnlyTrailer(s){
  var t=s.split(' ');
  for(var i=0;i<t.length;i++)if(t[i]&&!XP_TRAILER_TOKEN.test(t[i]))return false;
  return true;}
/* m:'s value and the fields after it: [words, sig or null, via or null]. */
function xpTrailer(rest){
  rest=rest.replace(/[\r\n\x00]+$/,'');
  var cut=-1,sig=null,tail='',x,all=[];
  XP_SIG_AT.lastIndex=0;
  while((x=XP_SIG_AT.exec(rest)))all.push(x);
  for(var j=all.length-1;j>=0;j--){
    var after=rest.slice(all[j].index+all[j][0].length);
    if(xpOnlyTrailer(after)){sig=all[j][1];cut=all[j].index;tail=after;break;}
  }
  if(cut<0){
    XP_VIA_AT.lastIndex=0;
    while((x=XP_VIA_AT.exec(rest))){
      if(xpOnlyTrailer(rest.slice(x.index))){cut=x.index;tail=rest.slice(x.index);break;}
    }
    /* A via: cut short by the size limit just before it (` vi`). */
    if(cut>=0){var cs=/ (?:v|vi|via|via:)$/.exec(rest.slice(0,cut));if(cs)cut=cs.index;}
  }
  if(cut<0)return [rest,null,null];
  var calls=[],toks=tail.split(' ');
  for(var i=0;i<toks.length;i++){
    if(toks[i].slice(0,4)!=='via:')continue;   /* a piece of a list: dropped */
    var cs=toks[i].slice(4).split(',');
    for(var k=0;k<cs.length;k++)
      if(XP_WHOLE_CALL.test(cs[k])&&calls.indexOf(cs[k])<0)calls.push(cs[k]);
  }
  return [rest.slice(0,cut),sig,calls.length?calls.join(','):null];
}
/* Wire -> JSON form, or null when it is not XPRS (no leading t:). Malformed
 * tokens are skipped (design rule 8); where a key repeats the first wins.
 * The message runs from m: to the fields after it (xpTrailer); a packet of the earlier order (sig:/via:
 * ahead of m:) reads the same. */
function xpParse(w){
  w=String(w==null?'':w);
  /* A wire never holds a NUL: one that does was written over an earlier,
   * longer copy and sent with the old length, and what follows is that
   * copy's tail (2026-12-20). The packet ends at the first NUL. */
  var nul=w.indexOf('\u0000');if(nul>=0)w=w.slice(0,nul);
  if(w.slice(0,2)!=='t:')return null;
  var o={},i=0,put=function(k,v){if(!(k in o))o[k]=v;};
  while(i<w.length){
    if(w.slice(i,i+2)==='m:'){
      var tr=xpTrailer(w.slice(i+2));
      put('m',tr[0]);if(tr[1]!=null)put('sig',tr[1]);if(tr[2]!=null)put('via',tr[2]);
      break;
    }
    var e=w.indexOf(' ',i);if(e<0)e=w.length;
    var tok=w.slice(i,e);i=e+1;
    var c=tok.indexOf(':');
    if(c<=0||!XP_KEY.test(tok.slice(0,c)))continue;
    put(tok.slice(0,c),tok.slice(c+1));
  }
  return 't' in o?o:null;
}
/* JSON form -> wire: t first, the other keys in order, then m, sig, via
 * (section 4). Empty and null values are left out. Null when there is no t:
 * or a value other than m's holds a space (it would read back as something
 * else). */
function xpEncode(o){
  if(!o||!o.t)return null;
  var head=['t:'+o.t],k,v,tail={m:null,sig:null,via:null};
  for(k in o){
    v=o[k];
    if(k==='t'||v==null||v==='')continue;
    v=String(v);
    if(!XP_KEY.test(k))return null;
    if(k in tail){tail[k]=v;continue;}
    if(v.indexOf(' ')>=0)return null;
    head.push(k+':'+v);
  }
  if(tail.sig!=null&&tail.sig.indexOf(' ')>=0)return null;
  if(tail.via!=null&&tail.via.indexOf(' ')>=0)return null;
  if(tail.m!=null)head.push('m:'+tail.m);
  if(tail.sig!=null)head.push('sig:'+tail.sig);
  if(tail.via!=null)head.push('via:'+tail.via);
  return head.join(' ');
}
/* The JSON form without some keys (a copy). */
function xpWithout(o,keys){
  var r={},k;for(k in o)if(keys.indexOf(k)<0)r[k]=o[k];return r;}
/* The text a signature and the section 5 identifier cover: the packet with
 * sig: and via: left out, whichever order it came in. '' for a non-packet. */
function xpCanon(w){
  var o=xpParse(w);return o?xpEncode(xpWithout(o,['sig','via'])):'';}
/* One value of a wire, '' when absent (m: is the words alone). */
function xpGet(w,k){var o=xpParse(w);return o&&o[k]!=null?o[k]:'';}
