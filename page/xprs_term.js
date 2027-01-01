/* What a terminal shows, drawn by the page: the text games of a station
   (POST /api/text) in their own colours. The same rules as the core's
   term_screen.dart, which the app draws them with: text in through write(),
   rows of characters with their colours out. It knows what the shell of a
   station writes and no more: letters, CR, LF, backspace, tab, the cursor
   moved by rows and columns, a line or the rest of the screen cleared, a new
   page, and colours (bold, dim, inverse, the 16 and the 256). Every
   character takes one column. Pure: no page, no station.

     var t=new XprsTerm(cols,rows); t.write(text);
     t.rows[i]                {c:[characters], s:[styles]}
     t.runs(i)                [{t,fg,bg,b,d}], one for each style in a row
     t.html(i)                the row as HTML
     t.text(i)                the row as it reads
     t.choices(from)          the keys a page offers ({key,row}), see below */
function XprsTerm(cols,rows){
  this.cols=cols||80;this.high=rows||24;this.keep=600;
  /* Rows cut off the top so far: a row's number plus this never changes. */
  this.gone=0;
  this.clear();}
XprsTerm.prototype={
  clear:function(){
    this.rows=[{c:[],s:[]}];this.cy=this.cx=this.top=0;
    this.wrap=false;this.style=0;this.esc='';},
  resize:function(c,r){
    this.cols=Math.max(1,c);this.high=Math.max(1,r);
    if(this.cx>=this.cols)this.cx=this.cols-1;},
  page:function(){return Math.max(this.top,this.rows.length-this.high,0);},
  need:function(y){
    while(this.rows.length<=y)this.rows.push({c:[],s:[]});
    var over=this.rows.length-(this.keep+this.high);
    if(over>0){
      this.rows.splice(0,over);this.gone+=over;
      this.cy=Math.max(0,this.cy-over);this.top=Math.max(0,this.top-over);}},
  put:function(ch){
    if(this.wrap){this.wrap=false;this.cx=0;this.cy++;}
    this.need(this.cy);
    var r=this.rows[this.cy];
    while(r.c.length<this.cx){r.c.push(' ');r.s.push(0);}
    r.c[this.cx]=ch;r.s[this.cx]=this.style;
    if(this.cx+1>=this.cols)this.wrap=true;else this.cx++;},
  write:function(text){
    var a=Array.from(String(text||''));
    for(var i=0;i<a.length;i++){
      var ch=a[i],n=ch.codePointAt(0);
      if(this.esc){this.inEsc(ch,n);continue;}
      if(n===0x1b)this.esc='\x1b';
      else if(n===13){this.cx=0;this.wrap=false;}
      else if(n===10){this.wrap=false;this.cy++;this.need(this.cy);}
      else if(n===8){this.wrap=false;if(this.cx>0)this.cx--;}
      else if(n===9)this.cx=Math.min(this.cols-1,(Math.floor(this.cx/8)+1)*8);
      else if(n>=32&&n!==127)this.put(ch);}},
  inEsc:function(ch,n){
    if(this.esc==='\x1b'){
      if(ch==='['||ch===']')this.esc+=ch;else this.esc='';
      return;}
    if(this.esc.charAt(1)===']'){
      /* A title or the like: to its end (BEL, or ESC \). */
      if(n===7||(ch==='\\'&&this.esc.slice(-1)==='\x1b'))this.esc='';
      else this.esc=this.esc.length<256?this.esc+ch:'';
      return;}
    if(n>=0x40&&n<=0x7e){var p=this.esc.slice(2);this.esc='';this.csi(ch,p);}
    else this.esc=this.esc.length<64?this.esc+ch:'';},
  csi:function(what,params){
    if(params.charAt(0)==='?')return;
    var p=params.split(';').map(function(x){return parseInt(x,10)||0;}),n=p[0]||1,r,i;
    this.wrap=false;
    if(what==='A')this.cy=Math.max(0,this.cy-n);
    else if(what==='B'){this.cy+=Math.min(n,500);this.need(this.cy);}
    else if(what==='C')this.cx=Math.min(this.cols-1,this.cx+n);
    else if(what==='D')this.cx=Math.max(0,this.cx-n);
    else if(what==='G')this.cx=Math.min(this.cols-1,n-1);
    else if(what==='H'||what==='f'){
      this.cy=this.page()+Math.min(n,500)-1;
      this.cx=Math.min(this.cols-1,(p[1]||1)-1);this.need(this.cy);}
    else if(what==='J'){
      if(p[0]===2||p[0]===3){
        /* A new page under what was written, which stays to scroll back to. */
        while(this.rows.length>1&&!this.rows[this.rows.length-1].c.length)this.rows.pop();
        this.top=this.cy=this.rows.length;this.cx=0;this.need(this.cy);}
      else if(p[0]===0){this.need(this.cy);this.cut(this.cy,this.cx);this.rows.length=this.cy+1;}}
    else if(what==='K'){
      this.need(this.cy);r=this.rows[this.cy];
      if(p[0]===0)this.cut(this.cy,this.cx);
      else if(p[0]===2)this.cut(this.cy,0);
      else for(i=0;i<=this.cx&&i<r.c.length;i++){r.c[i]=' ';r.s[i]=0;}}
    else if(what==='m')this.sgr(p);},
  cut:function(y,from){
    var r=this.rows[y];
    if(from<r.c.length){r.c.length=from;r.s.length=from;}},
  /* A style is one number: 9 bits each for the colour of the letter and of
     its ground (0: the screen's own, else colour+1), then bold, dim, inverse. */
  sgr:function(p){
    var F=0x1ff,B=0x1ff<<9,BOLD=1<<18,DIM=1<<19,INV=1<<20,s=this.style,i,v,c;
    for(i=0;i<p.length;i++){
      v=p[i];
      if(v===0)s=0;
      else if(v===1)s|=BOLD;
      else if(v===2)s|=DIM;
      else if(v===7)s|=INV;
      else if(v===22)s&=~(BOLD|DIM);
      else if(v===27)s&=~INV;
      else if(v>=30&&v<=37)s=(s&~F)|(v-29);
      else if(v>=90&&v<=97)s=(s&~F)|(v-81);
      else if(v===39)s&=~F;
      else if(v>=40&&v<=47)s=(s&~B)|((v-39)<<9);
      else if(v>=100&&v<=107)s=(s&~B)|((v-91)<<9);
      else if(v===49)s&=~B;
      else if((v===38||v===48)&&p[i+1]===5&&i+2<p.length){
        c=Math.min(255,p[i+2])+1;
        s=v===38?(s&~F)|c:(s&~B)|(c<<9);i+=2;}
      else if((v===38||v===48)&&p[i+1]===2)i+=4;}
    this.style=s;},
  text:function(y){return this.rows[y]?this.rows[y].c.join(''):'';},
  runs:function(y){
    var r=this.rows[y],out=[],from=0,i,st,fg,bg;
    if(!r)return out;
    for(i=1;i<=r.c.length;i++){
      if(i<r.c.length&&r.s[i]===r.s[from])continue;
      st=r.s[from];fg=(st&0x1ff)-1;bg=((st>>9)&0x1ff)-1;
      if(st&(1<<20)){var was=fg;fg=bg;bg=was<0?7:was;if(fg<0)fg=0;}
      out.push({t:r.c.slice(from,i).join(''),fg:fg,bg:bg,b:!!(st&(1<<18)),d:!!(st&(1<<19))});
      from=i;}
    return out;},
  html:function(y){
    return this.runs(y).map(function(r){
      var t=r.t.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'),
        s=(r.fg>=0?'color:'+termRgb(r.fg)+';':'')+(r.bg>=0?'background:'+termRgb(r.bg)+';':'')+
          (r.b?'font-weight:700;':'')+(r.d?'opacity:.6;':'');
      return s?'<span style="'+s+'">'+t+'</span>':t;}).join('');},
  /* What the page that is open offers, one key for each choice: the rows
     that begin with a key and a full stop in the colour of a choice
     ("  1. Deal the cards"), from row [from] on. A list of players has
     numbers too, but not in that colour. */
  choices:function(from){
    var out=[],y,m,r;
    for(y=Math.max(0,from||0);y<this.rows.length;y++){
      m=/^ {1,3}([0-9a-z])\. \S/.exec(this.text(y));
      r=m&&this.runs(y)[0];
      if(r&&r.fg===11)out.push({key:m[1],row:y});}
    return out;}
};
/* One of the 256 colours of a terminal as '#rrggbb'. */
function termRgb(i){
  var base=['000000','cd3131','0dbc79','e5e510','2472c8','bc3fbc','11a8cd','e5e5e5',
    '666666','f14c4c','23d18b','f5f543','3b8eea','d670d6','29b8db','ffffff'];
  function h(v){return ('0'+v.toString(16)).slice(-2);}
  if(i<16)return '#'+base[Math.max(0,i)];
  if(i>=232){var g=h(8+(Math.min(i,255)-232)*10);return '#'+g+g+g;}
  var n=i-16,part=function(x){return h(x?55+x*40:0);};
  return '#'+part(Math.floor(n/36))+part(Math.floor(n/6)%6)+part(n%6);}
