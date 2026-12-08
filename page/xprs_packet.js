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
var XP_VIA_TAIL=/ via:([A-Za-z0-9\/-]+(?:,[A-Za-z0-9\/-]+)*)$/;
var XP_SIG_TAIL=/ sig:(\S{40,})$/;
/* Wire -> JSON form, or null when it is not XPRS (no leading t:). Malformed
 * tokens are skipped (design rule 8); where a key repeats the first wins.
 * The message runs from m: to a closing ` sig:` and then ` via:`, each read
 * off the end in its own shape; a packet of the earlier order (sig:/via:
 * ahead of m:) reads the same. */
function xpParse(w){
  w=String(w==null?'':w);
  if(w.slice(0,2)!=='t:')return null;
  var o={},i=0,put=function(k,v){if(!(k in o))o[k]=v;};
  while(i<w.length){
    if(w.slice(i,i+2)==='m:'){
      var rest=w.slice(i+2),x,sig=null,via=null;
      if((x=XP_VIA_TAIL.exec(rest))){via=x[1];rest=rest.slice(0,x.index);}
      if((x=XP_SIG_TAIL.exec(rest))){sig=x[1];rest=rest.slice(0,x.index);}
      put('m',rest);if(sig!=null)put('sig',sig);if(via!=null)put('via',via);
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
