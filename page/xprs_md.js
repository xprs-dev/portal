// ---- formatted text (XPRS.md 4.11): a small markdown, read safely --------
// A t:blog's m: is markdown: paragraphs, headings, emphasis, lists, quotes,
// links and images. The wire carries no newline (one packet per line, parts
// joined by a space), so a line break travels as U+2028 and a paragraph break
// as U+2029. An image or a file is named by its content reference (7.7 `ref`:
// the SHA-256 as 43 base64url characters, a dot, the type) with no `file:`
// before it, so a slow link carries only the words and whoever can fetches
// the bytes by hash. Everything is escaped first; nothing typed becomes HTML.
var MD_LS='\u2028',MD_PS='\u2029';
var MD_IMG={jpg:1,jpeg:1,png:1,gif:1,webp:1,avif:1,bmp:1};
/* A content reference: base64url (what a sender writes) or 64 hex, a dot,
 * 1 to 8 lowercase letters or digits (7.7). */
function isRef(s){return /^(?:[A-Za-z0-9_-]{43}|[0-9a-f]{64})\.[a-z0-9]{1,8}$/.test(s||'');}
function refExt(r){return (r||'').split('.').pop();}
function isImageRef(r){return isRef(r)&&!!MD_IMG[refExt(r)];}
/* The reference a file gets: sha256 of its bytes as base64url, no padding. */
function refOf(bytes,ext){
  return b64uEnc(sha256(bytes))+'.'+String(ext||'bin').toLowerCase().replace(/[^a-z0-9]/g,'').slice(0,8);}
/* Composer text -> what m: carries: newlines become the separators, spaces
 * around them go (the splitter cuts only at a plain space and the join puts
 * one back, so a space beside a separator would be noise), other control
 * characters become a space. */
function mdToWire(t){
  return String(t||'').replace(/\r\n?/g,'\n').replace(/[ \t]*\n[ \t]*/g,'\n').trim()
    .replace(/\n{2,}/g,MD_PS).replace(/\n/g,MD_LS)
    .replace(/[\x00-\x1f\x7f]+/g,' ');}
/* And back, for editing a post again. */
function mdFromWire(t){return String(t||'').replace(/ ?\u2029 ?/g,'\n\n').replace(/ ?\u2028 ?/g,'\n');}
function mdEsc(t){return String(t==null?'':t).replace(/&/g,'&amp;').replace(/</g,'&lt;')
  .replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');}
/* Every reference the text names, images and files, in order, once each. */
function mdRefs(text){
  var out=[],seen={},re=/\]\(([A-Za-z0-9_-]{43}\.[a-z0-9]{1,8}|[0-9a-f]{64}\.[a-z0-9]{1,8})\)/g,m;
  while((m=re.exec(String(text||''))))if(!seen[m[1]]){seen[m[1]]=1;out.push(m[1]);}
  return out;}
/* A name no group may wear (7.3), as the core rules (xprsIsOpenGroupName):
 * a self-generated callsign (X1-X5), another network's node (3.2) or what
 * reads as a licence (prefix, numeral, letters). */
function mdCallShaped(s){
  var shape=/^(X[1-6][A-Z0-9]{2,5}|[A-Z0-9]{1,3}[0-9][A-Z0-9]*)(-[0-9]{1,2})?(\/[A-Z0-9]{1,4})?$/;
  return (/^X[1-5]/.test(s)&&shape.test(s))||/^M[TC][0-9A-F]{8}$/.test(s)||
    /^[A-Z0-9]{1,3}[0-9][A-Z]{1,4}(-[0-9]{1,2})?(\/[A-Z0-9]{1,4})?$/.test(s);}
/* An open group's name as 7.5.3 reads it after a #, in any case and any
 * script: 1 to 16 letters and digits (with their marks), - and _, at most 32
 * bytes, a letter or digit at each end, a letter in it, no callsign's shape.
 * The group is the name in uppercase (#русский is РУССКИЙ). */
function mdIsGroupName(n){
  var u=String(n||'').toUpperCase();
  return /^[\p{L}\p{N}](?:[\p{L}\p{M}\p{N}_-]*[\p{L}\p{M}\p{N}])?$/u.test(u)&&/\p{L}/u.test(u)&&
    Array.from(u).length<=16&&unescape(encodeURIComponent(u)).length<=32&&!mdCallShaped(u);}
/* What a composer sends: an @x1abc, #lisboa or #русский typed in any case goes out
 * uppercase when it reads as a callsign (7.5.2) or an open group's name
 * (7.5.3), the only form either has on the wire; an address, a URL's
 * fragment, #1 and `code` stay as typed. */
function mdUpcaseRefs(t){
  var parts=String(t||'').split('`'),i;
  var shape=/^(X[1-6][A-Z0-9]{2,5}|[A-Z0-9]{1,3}[0-9][A-Z0-9]*)(-[0-9]{1,2})?(\/[A-Z0-9]{1,4})?$/;
  for(i=0;i<parts.length;i+=2){
    if(i===parts.length-1&&parts.length%2===0)break;
    parts[i]=parts[i].replace(/(^|[^\p{L}\p{M}\p{N}_@#&\/:.])([@#])([\p{L}\p{N}](?:[\p{L}\p{M}\p{N}\/_-]*[\p{L}\p{M}\p{N}])?)(?![\p{L}\p{M}\p{N}])/gu,
      function(all,pre,sig,word){var u=word.toUpperCase();
        return (sig==='@'?shape.test(u):mdIsGroupName(u))?pre+sig+u:all;});
  }
  return parts.join('`');}
/* The @ or # word being typed just before the cursor (in `before`),
 * uppercase, or '': what the composer offers to complete. */
function mdTypingRef(before){
  var m=/(?:^|[^\p{L}\p{M}\p{N}_@#&\/:.])([@#][\p{L}\p{M}\p{N}\/_-]{0,16})$/u.exec(before||'');
  return m?m[1].toUpperCase():'';}
/* One line of text -> HTML. opts.img(ref, alt) and opts.file(ref, label) draw
 * the references; opts.mention(call) an @CALL (7.5.2), opts.group(name) a
 * #GROUP (7.5.3), given as written: the group is its uppercase. */
function mdInline(s,opts){
  var keep=[],put=function(h){keep.push(h);return '\u0000'+(keep.length-1)+'\u0000';};
  s=String(s).replace(/\u0000/g,'');
  s=s.replace(/`([^`]+)`/g,function(_,c){return put('<code>'+mdEsc(c)+'</code>');});
  s=s.replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g,function(all,alt,r){
    if(!isRef(r))return all;
    return put(isImageRef(r)&&opts.img?opts.img(r,alt):opts.file?opts.file(r,alt||r):mdEsc(all));});
  s=s.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g,function(all,label,u){
    if(isRef(u))return put(opts.file?opts.file(u,label):mdEsc(label));
    if(!/^https?:\/\/[^\s<>"']+$/i.test(u))return all;
    return put('<a href="'+mdEsc(u)+'" target="_blank" rel="noopener nofollow">'+mdEmph(mdEsc(label))+'</a>');});
  /* A bare link never ends in punctuation or an emphasis mark (GFM autolinks):
   * "**https://a.org**" is a bold link. */
  s=s.replace(/\bhttps?:\/\/[^\s<>"'()\u0000]+[^\s<>"'().,;:!?*_~\u0000]/gi,function(u){
    return put('<a href="'+mdEsc(u)+'" target="_blank" rel="noopener nofollow">'+mdEsc(u)+'</a>');});
  /* Meshtastic people name each other by node id, @!92550b8c (the node
   * MT92550B8C, XPRS.md 3.2), or by the default short name, its last four
   * digits: @0b8c, passed as written (only the room knows whose it is). */
  if(opts.mention)s=s.replace(/(^|[^A-Za-z0-9_@])@(?:!([0-9a-fA-F]{8})|((?=[a-fA-F]{0,3}[0-9])[0-9a-fA-F]{4}))(?![A-Za-z0-9_])/g,
    function(_,pre,id,sh){return pre+put(opts.mention(id?'MT'+id.toUpperCase():sh));});
  if(opts.mention)s=s.replace(/(^|[^A-Za-z0-9_@])@([A-Z0-9][A-Z0-9\/-]*[A-Z0-9]|[A-Z0-9])(?![a-z])/g,
    function(_,pre,c){return pre+put(opts.mention(c));});
  if(opts.group)s=s.replace(/(^|[^\p{L}\p{M}\p{N}_#&\/])#([\p{L}\p{N}](?:[\p{L}\p{M}\p{N}_-]*[\p{L}\p{M}\p{N}])?)(?![\p{L}\p{M}\p{N}])/gu,
    function(all,pre,g){return mdIsGroupName(g)?pre+put(opts.group(g)):all;});
  s=mdEmph(mdEsc(s));
  return s.replace(/\u0000(\d+)\u0000/g,function(_,i){return keep[+i];});
}
/* Emphasis on escaped text: **bold**, *italic*, _italic_ (not inside a word,
 * so snake_case stays), ~~strike~~. */
function mdEmph(s){
  return s.replace(/\*\*(?=\S)([^*]*?\S)\*\*/g,'<strong>$1</strong>')
    .replace(/~~(?=\S)([^~]*?\S)~~/g,'<del>$1</del>')
    .replace(/(^|[^*\w])\*(?=\S)([^*]*?\S)\*(?![*\w])/g,'$1<em>$2</em>')
    .replace(/(^|[^\w])_(?=\S)([^_]*?\S)_(?!\w)/g,'$1<em>$2</em>');
}
/* The whole text -> HTML blocks. */
function mdRender(text,opts){
  opts=opts||{};
  var lines=String(text||'').replace(/\r\n?/g,'\n').replace(/ ?\u2029 ?/g,'\n\n').replace(/ ?\u2028 ?/g,'\n').split('\n');
  var out=[],para=[],list=null,quote=[],i,l,m;
  var inl=function(t){return mdInline(t,opts);};
  function flush(){
    if(para.length){out.push('<p>'+para.map(inl).join('<br>')+'</p>');para=[];}
    if(list){out.push('<'+list.tag+'>'+list.items.map(function(x){return '<li>'+inl(x)+'</li>';}).join('')+'</'+list.tag+'>');list=null;}
    if(quote.length){out.push('<blockquote>'+quote.map(inl).join('<br>')+'</blockquote>');quote=[];}
  }
  for(i=0;i<lines.length;i++){
    l=lines[i].replace(/^\s+|\s+$/g,'');
    if(!l){flush();continue;}
    if((m=/^(#{1,3})\s+(.+)$/.exec(l))){flush();out.push('<h'+(m[1].length+2)+'>'+inl(m[2])+'</h'+(m[1].length+2)+'>');continue;}
    if(/^(?:-{3,}|\*{3,}|_{3,})$/.test(l)){flush();out.push('<hr>');continue;}
    if((m=/^>\s?(.*)$/.exec(l))){if(para.length||list)flush();quote.push(m[1]);continue;}
    if((m=/^[-*+]\s+(.+)$/.exec(l))||(m=/^\d{1,3}[.)]\s+(.+)$/.exec(l))){
      var tag=/^\d/.test(l)?'ol':'ul';
      if(para.length||quote.length||(list&&list.tag!==tag))flush();
      if(!list)list={tag:tag,items:[]};
      list.items.push(m[1]);continue;}
    if(list||quote.length)flush();
    para.push(l);
  }
  flush();
  return out.join('');
}
