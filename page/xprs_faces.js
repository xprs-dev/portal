/* The drawn pictures: what anything wears until it shows its own, drawn from
   its callsign, the same on every install. A line-for-line port of the app's
   lib/wapp/geoui/widgets/generated_avatar.dart, so a person has the same face
   in the app and on this page (test/faces_test.js compares the two).
   faceSvg(seed, name) -> an SVG string. */
var faceSvg = (function () {
  var CALL = /^X[1-6][A-Z0-9]{2,5}$/;
  function classify(seed) {
    var s = String(seed || '').trim();
    if (s.charAt(0) === '#') {
      var rest = s.slice(1).split(' ')[0], up = rest.toUpperCase();
      if (CALL.test(up) && up.charAt(1) === '5') return {kind: 'group', key: up};
      return {kind: 'openGroup', key: '#' + rest.toLowerCase()};
    }
    var base = s.toUpperCase().split('-')[0];
    if (CALL.test(base)) return {kind: ['', 'person', 'bot', 'station', 'device', 'group', 'collection'][+base.charAt(1)], key: base};
    return {kind: 'person', key: s};
  }
  /* FNV-1a, 32 bits. */
  function hash(s) {
    var h = 0x811c9dc5;
    for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
    return h >>> 0;
  }
  /* xorshift32, numbers in [0, 1). */
  function Rng(seed) { var h = hash(seed); this.x = h === 0 ? 1 : h; }
  Rng.prototype.next = function () {
    var x = this.x;
    x = (x ^ (x << 13)) >>> 0; x = (x ^ (x >>> 17)) >>> 0; x = (x ^ (x << 5)) >>> 0;
    this.x = x; return x / 4294967296;
  };
  Rng.prototype.pick = function (a) { return a[Math.floor(this.next() * a.length)]; };
  Rng.prototype.weighted = function (a) {
    var t = 0, i; for (i = 0; i < a.length; i++) t += a[i][1];
    var v = this.next() * t;
    for (i = 0; i < a.length; i++) { v -= a[i][1]; if (v < 0) return a[i][0]; }
    return a[0][0];
  };
  /* Dart prints a double with its point: 10.0, 4.5. */
  function dbl(n) { return n === Math.floor(n) ? n + '.0' : String(n); }

  function Grid(w, h) {
    this.w = w; this.h = h; this.c = [];
    for (var y = 0; y < h; y++) { var row = []; for (var x = 0; x < w; x++) row.push('.'); this.c.push(row); }
  }
  Grid.prototype.put = function (x, y, k) { if (y >= 0 && y < this.h && x >= 0 && x < this.w) this.c[y][x] = k; };
  Grid.prototype.fill = function (x0, x1, y, k) { for (var x = x0; x <= x1; x++) this.put(x, y, k); };
  Grid.prototype.rect = function (x0, y0, x1, y1, k) { for (var y = y0; y <= y1; y++) this.fill(x0, x1, y, k); };
  Grid.prototype.sprite = function (rows, x0, y0, as) {
    for (var y = 0; y < rows.length; y++) for (var x = 0; x < rows[y].length; x++) {
      var ch = rows[y].charAt(x);
      if (ch !== '.') this.put(x0 + x, y0 + y, as && as[ch] != null ? as[ch] : ch);
    }
  };
  Grid.prototype.outline = function () {
    var o = [], D = [[1, 0], [-1, 0], [0, 1], [0, -1]];
    for (var y = 0; y < this.h; y++) for (var x = 0; x < this.w; x++) {
      if (this.c[y][x] !== '.') continue;
      for (var d = 0; d < 4; d++) {
        var xx = x + D[d][0], yy = y + D[d][1];
        if (yy < 0 || yy >= this.h || xx < 0 || xx >= this.w) continue;
        var k = this.c[yy][xx];
        if (k !== '.' && k !== 'O') { o.push([x, y]); break; }
      }
    }
    for (var i = 0; i < o.length; i++) this.c[o[i][1]][o[i][0]] = 'O';
  };
  Grid.prototype.svg = function (colours, under) {
    var self = this, b = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + this.w + ' ' + this.h + '" shape-rendering="crispEdges">';
    function runs(m) {
      for (var y = 0; y < self.h; y++) {
        var x = 0;
        while (x < self.w) {
          var k = self.c[y][x], e = x + 1;
          while (e < self.w && self.c[y][e] === k) e++;
          var col = Object.prototype.hasOwnProperty.call(m, k) ? m[k] : null;
          if (col != null) {
            var parts = col.split('/');
            b += '<rect x="' + x + '" y="' + y + '" width="' + (e - x) + '.04" height="1.04" fill="' + parts[0] + '"' +
              (parts.length > 1 ? ' fill-opacity="' + parts[1] + '"' : '') + '/>';
          }
          x = e;
        }
      }
    }
    if (under && Object.keys(under).length) runs(under);
    runs(colours);
    return b + '</svg>';
  };

  var OUT = '#151515';
  var SKIN = [[['#ffe4cf', '#f2c9ab'], 3], [['#f8d6b8', '#e8b995'], 3], [['#f1c7a1', '#dcaa80'], 3], [['#e6b48a', '#cf986b'], 2], [['#d5a275', '#bb8657'], 1]];
  var HAIR = [['#24180f', 2], ['#4a2e18', 3], ['#7a4520', 2], ['#b8692e', 2], ['#e0b665', 2],
    ['#f0e0b0', 1], ['#9aa0a6', 1], ['#c23a2b', 1], ['#6a4aa8', .5], ['#2e9a94', .5]];
  var CLOTH = ['#3f6b3a', '#5b7a2f', '#8a5a2e', '#2f5a78', '#7a2f45', '#4d4d5a', '#9a7a2f', '#2d6f86', '#a13d2d'];

  function look(key) { var n = hash(key) % 10; return n < 7 ? 'him' : n < 8 ? 'her' : 'animal'; }

  function person(key) {
    var lk = look(key);
    if (lk === 'animal') return animal(key);
    var her = lk === 'her', r = new Rng(key + 'face');
    var sk = r.weighted(SKIN), hair = r.weighted(HAIR), cl = r.pick(CLOTH);
    var g = new Grid(18, 18), y, style;
    g.rect(2, 15, 15, 16, 'C'); g.fill(4, 13, 14, 'C'); g.fill(7, 10, 13, 'S'); g.fill(7, 10, 14, 's');
    g.fill(6, 11, 3, 'S'); g.rect(5, 4, 12, 11, 'S'); g.fill(6, 11, 12, 'S');
    g.put(4, 7, 'S'); g.put(13, 7, 'S'); g.put(4, 8, 's'); g.put(13, 8, 's');
    g.put(7, 8, 'E'); g.put(10, 8, 'E');
    if (her) { g.put(6, 8, 'e'); g.put(11, 8, 'e'); }
    else if (r.next() < .6) { g.fill(6, 7, 6, 'H'); g.fill(10, 11, 6, 'H'); }
    g.put(8, 9, 's'); g.put(9, 10, 's');
    if (her) { g.fill(8, 9, 11, 'L'); g.put(7, 10, 'l'); g.put(10, 10, 'l'); }
    else { g.fill(7, 10, 11, 'M'); g.put(6, 10, 'm'); g.put(11, 10, 'm'); }
    if (her) {
      style = r.pick(['long', 'long', 'long', 'bob', 'pony', 'bangs', 'bun']);
      g.fill(6, 11, 1, 'H'); g.rect(5, 2, 12, 3, 'H'); g.put(5, 4, 'H'); g.put(12, 4, 'H'); g.put(4, 3, 'H'); g.put(13, 3, 'H');
      if (style === 'bangs' || style === 'bun' || r.next() < .35) g.fill(6, 11, 4, 'H');
      if (style === 'long' || style === 'bangs') for (y = 4; y <= 15; y++) {
        g.put(4, y, 'H'); g.put(13, y, 'H'); if (y > 7) { g.put(3, y, 'H'); g.put(14, y, 'H'); }
      }
      if (style === 'bob') { for (y = 4; y <= 11; y++) { g.put(4, y, 'H'); g.put(13, y, 'H'); } g.fill(3, 5, 12, 'H'); g.fill(12, 14, 12, 'H'); }
      if (style === 'pony') {
        for (y = 4; y <= 9; y++) { g.put(4, y, 'H'); g.put(13, y, 'H'); }
        g.fill(13, 14, 3, 'H'); for (y = 4; y <= 12; y++) g.put(15, y, 'H'); g.put(14, 12, 'H');
      }
      if (style === 'bun') { g.rect(7, 0, 10, 1, 'H'); for (y = 4; y <= 10; y++) { g.put(4, y, 'H'); g.put(13, y, 'H'); } }
      if (r.next() < .45) { g.put(4, 10, 'G'); g.put(13, 10, 'G'); }
    } else {
      style = r.pick(['short', 'short', 'short', 'buzz', 'cap', 'beanie', 'long']);
      if (style === 'buzz') { g.fill(6, 11, 3, 'H'); g.rect(5, 4, 12, 4, 'H'); }
      else { g.fill(6, 11, 2, 'H'); g.rect(5, 3, 12, 4, 'H'); g.put(5, 5, 'H'); g.put(12, 5, 'H'); g.put(4, 4, 'H'); g.put(13, 4, 'H'); }
      if (style === 'long') for (y = 5; y <= 12; y++) { g.put(4, y, 'H'); g.put(13, y, 'H'); }
      if (style === 'cap') { g.fill(6, 11, 1, 'T'); g.rect(5, 2, 12, 3, 'T'); g.fill(4, 10, 4, 't'); }
      if (style === 'beanie') { g.fill(6, 11, 0, 'T'); g.rect(5, 1, 12, 3, 'T'); g.fill(5, 12, 4, 't'); }
      var bd = r.next();
      if (bd < .28) {
        for (y = 10; y <= 12; y++) g.fill(y === 12 ? 6 : 5, y === 12 ? 11 : 12, y, 'H');
        g.fill(7, 10, 11, 'M'); g.put(6, 10, 'm'); g.put(11, 10, 'm');
      } else if (bd < .45) g.fill(7, 10, 10, 'H');
    }
    var gear = r.next();
    if (her) gear = .35 + gear * .65;
    if (gear < .18) {
      g.fill(6, 11, 1, 'K'); g.put(5, 2, 'K'); g.put(12, 2, 'K');
      for (y = 6; y <= 9; y++) { g.put(3, y, 'K'); g.put(14, y, 'K'); }
      g.fill(12, 13, 11, 'K');
    } else if (gear < .33) { g.fill(5, 12, 8, 'K'); g.put(6, 8, 'k'); g.put(10, 8, 'k'); }
    else if (gear < .5) [[5, 8], [8, 8], [9, 8], [12, 8], [6, 9], [7, 9], [10, 9], [11, 9]].forEach(function (p) { g.put(p[0], p[1], 'F'); });
    g.outline();
    var m = {S: sk[0], s: sk[1], E: '#2a1d18', e: '#5a3a30', H: hair, M: '#9a4a40', m: '#9a4a40/.45', l: '#c83c5a/.4'};
    m.L = r.pick(['#d2405a', '#c0365a', '#e0607a', '#a03060']);
    m.C = cl; m.G = '#f5c542';
    m.F = r.pick(['#4a86c5', '#b5562a', '#7a4ab0', '#2a9a8a', '#c0392b']);
    m.T = r.pick(['#d0402e', '#e8832a', '#2f4a66', '#1fa088', '#d8b21a', '#7a3fa0']);
    m.t = '#222222'; m.K = '#1b1b1b'; m.k = '#4a86c5'; m.O = OUT;
    return g.svg(m);
  }

  var ANIMALS = {
    cat: ['.A............A.', '.AA..........AA.', '.APA........APA.', '.AAAAAAAAAAAAAA.', '.AAAAAAAAAAAAAA.', '.AAYEAAAAAAYEAA.', '.AAAAAAAAAAAAAA.', 'AAAAAAAPPAAAAAAA', '.AAWWAAAAAAWWAA.', '..AAAAWWWWAAAA..', '....AAAAAAAA....'],
    dog: ['....AAAAAAAA....', '...AAAAAAAAAA...', '..aaAAAAAAAAaa..', '.aaaAEAAAAEAaaa.', '.aaaAAAAAAAAaaa.', '.aaaAAWWWWAAaaa.', '.aa.AWWNNWWA.aa.', '....AWWWWWWA....', '.....WWPPWW.....', '......WWWW......'],
    wolf: ['..A..........A..', '..AA........AA..', '..AAA......AAA..', '..AAAAAAAAAAAA..', '.AAAAAAAAAAAAAA.', '.AAYEAAAAAAEYAA.', '.AAAAAWWWWAAAAA.', '..AAAWWWWWWAAA..', '...AAWWNNWWAA...', '....AWWWWWWA....', '.....AWWWWA.....', '......AAAA......'],
    fox: ['..A..........A..', '..AA........AA..', '..AAA......AAA..', '..AAAAAAAAAAAA..', '.AAAAAAAAAAAAAA.', '.AAEEAAAAAAEEAA.', '.AAAAAAAAAAAAAA.', '..WWWAAAAAAWWW..', '...WWWWWWWWWW...', '....WWWNNWWW....', '.....WWWWWW.....', '.......WW.......'],
    owl: ['..A..........A..', '..AA........AA..', '..AAAAAAAAAAAA..', '.AWWWWAAAAWWWWA.', '.AWYYWAAAAWYYWA.', '.AWYEWAAAAWYEWA.', '.AWWWWAGGAWWWWA.', '.AAAAAAGGAAAAAA.', '.AaAaAAAAAAaAaA.', '.AAaAaAAAAaAaAA.', '..AAAAAAAAAAAA..', '...GG......GG...'],
    raven: ['................', '.....AAAA.......', '....AAAAAA......', '...AAWAAAAA.....', 'GGGGAAAAAAA.....', '.GGGAAAaAAAA....', '....AAAaaAAAA...', '.....AAAaaAAAA..', '......AAAaaAAAA.', '.......AAAAAAAAA', '........GG.GG...'],
    bear: ['.AA..........AA.', 'AaAA........AAaA', 'AAAAAAAAAAAAAAAA', '.AAAAAAAAAAAAAA.', '.AAAEAAAAAAEAAA.', '.AAAAAAAAAAAAAA.', '.AAAAAWWWWAAAAA.', '..AAAWWNNWWAAA..', '...AAWWWWWWAA...', '....AAAAAAAA....'],
    lion: ['....MMMMMMMM....', '..MMMMMMMMMMMM..', '.MMMAAAAAAAAMMM.', 'MMMAAAAAAAAAAMMM', 'MMAAEAAAAAAEAAMM', 'MMAAAAAAAAAAAAMM', 'MMMAAAAWWAAAAMMM', '.MMAAAWNNWAAAMM.', '.MMMAAWWWWAAMMM.', '..MMMAAAAAAMMM..', '....MMMMMMMM....'],
    stag: ['G.G.G......G.G.G', '.GGG........GGG.', '..G..........G..', '..GG........GG..', '...AAAAAAAAAA...', '..aAAAAAAAAAAa..', '...AEAAAAAAEA...', '....AAAAAAAA....', '.....AAWWAA.....', '.....AWNNWA.....', '......AWWA......'],
    eagle: ['......WWWW......', '....WWWWWWWW....', '...WWWWEWWWYY...', '...WWWWWWWWYYY..', '..WWWWWWWWWWYY..', '..WWWWWWWW..Y...', '.AAWWWWWWW......', 'AAAAAWWWW.......', 'AAAAAAAA........', 'AAAAAAAA........']
  };
  var FUR = {
    cat: [['#e8a04a', '#c47d2f'], ['#3a3a40', '#26262a'], ['#e8e2d4', '#c9c0ad'], ['#9a9aa2', '#77777f']],
    dog: [['#c98a4a', '#7a4a26'], ['#e8d6b0', '#a07040'], ['#3a3a40', '#9a6a3a']],
    wolf: [['#8f979e', '#6b7278'], ['#5a5f66', '#44484e']],
    fox: [['#e8742a', '#c45a1a']],
    owl: [['#a87a4a', '#7a5530'], ['#c9c0ad', '#9a8f7a']],
    raven: [['#2e3350', '#5a6a9a']],
    bear: [['#7a5030', '#5a3a20'], ['#3a2a20', '#5a4030']],
    lion: [['#e0b060', '#c08a3a']],
    stag: [['#b07a45', '#8a5a30']],
    eagle: [['#6a4528', '#4a3018']]
  };
  function animal(key) {
    var r = new Rng(key + 'ani'), k = r.pick(Object.keys(ANIMALS)), fur = r.pick(FUR[k]), rows = ANIMALS[k];
    var g = new Grid(18, 18); g.sprite(rows, 1, Math.floor((18 - rows.length) / 2)); g.outline();
    var yellow = k === 'owl' || k === 'wolf' || k === 'eagle';
    return g.svg({O: OUT, A: fur[0], a: fur[1], W: '#f4efe6', E: '#1a1a1a', N: '#2a1d18', P: '#e58a9a',
      Y: yellow ? '#ffc83a' : '#9be564', G: k === 'stag' ? '#e8d6a8' : k === 'eagle' ? '#ffc83a' : '#d8a03a',
      M: r.pick(['#8a4a1e', '#a0602a', '#6a3a1a'])});
  }

  function bot(key) {
    var r = new Rng(key);
    var body = r.pick(['#9aa5ad', '#c7a26a', '#7d8e95', '#b5523b', '#5a7fa0', '#8a6ab0']);
    var glow = r.pick(['#5ff27a', '#ffb000', '#3fe0ff', '#ff5ad9']);
    var ant = Math.floor(r.next() * 3), eye = Math.floor(r.next() * 3), mouth = Math.floor(r.next() * 2);
    var g = new Grid(18, 18);
    if (ant === 0) { g.put(8, 0, 'C'); g.put(9, 0, 'C'); g.rect(8, 1, 9, 2, 'D'); }
    else if (ant === 1) { g.put(4, 0, 'C'); g.put(5, 1, 'D'); g.put(6, 2, 'D'); g.put(13, 0, 'C'); g.put(12, 1, 'D'); g.put(11, 2, 'D'); }
    else { g.fill(7, 10, 1, 'D'); g.put(8, 2, 'D'); g.put(9, 2, 'D'); g.put(6, 0, 'C'); g.put(11, 0, 'C'); }
    g.rect(3, 3, 14, 12, 'M'); g.rect(4, 4, 13, 11, 'K');
    if (eye === 0) { g.rect(5, 6, 6, 7, 'C'); g.rect(11, 6, 12, 7, 'C'); }
    else if (eye === 1) g.fill(5, 12, 6, 'C');
    else { g.put(5, 6, 'C'); g.put(6, 7, 'C'); g.put(12, 6, 'C'); g.put(11, 7, 'C'); }
    if (mouth === 0) { g.put(6, 9, 'C'); g.put(8, 9, 'C'); g.put(10, 9, 'C'); } else g.fill(7, 10, 9, 'C');
    g.rect(2, 7, 2, 8, 'D'); g.rect(15, 7, 15, 8, 'D'); g.fill(7, 10, 13, 'D'); g.rect(4, 14, 13, 16, 'M'); g.put(6, 15, 'C');
    g.outline();
    return g.svg({O: OUT, M: body, K: '#1c2226', C: glow, D: '#5c6268'});
  }

  function arc(cx, cy, rr, a0, a1) {
    function p(a) { return (cx + rr * Math.cos(a * Math.PI / 180)).toFixed(1) + ' ' + (cy + rr * Math.sin(a * Math.PI / 180)).toFixed(1); }
    return 'M' + p(a0) + ' A' + dbl(rr) + ' ' + dbl(rr) + ' 0 0 1 ' + p(a1);
  }
  function station(key) {
    var r = new Rng(key);
    var kind = r.pick(['yagi', 'whip', 'dish', 'dipole', 'discone']);
    var metal = r.pick(['#d4dbe0', '#e3c46e', '#b9c9d6']), wave = r.pick(['#5ce1ff', '#7dffb0', '#ffd23f', '#ff9ad5']);
    function line(d, col, w) {
      return '<path d="' + d + '" fill="none" stroke="' + OUT + '" stroke-width="' + dbl(w + 4) + '" stroke-linecap="round" stroke-linejoin="round"/>' +
        '<path d="' + d + '" fill="none" stroke="' + col + '" stroke-width="' + dbl(w) + '" stroke-linecap="round" stroke-linejoin="round"/>';
    }
    function dot(x, y, rr, fill) { return '<circle cx="' + dbl(x) + '" cy="' + dbl(y) + '" r="' + dbl(rr) + '" fill="' + fill + '" stroke="' + OUT + '" stroke-width="2"/>'; }
    var metalD, mastD, waves = [], extra = '', dish = false;
    if (kind === 'yagi') {
      metalD = 'M8 40 H76 M14 20 V60 M28 23 V57 M42 25 V55 M56 27 V53 M70 29 V51'; mastD = 'M42 40 V88 M30 88 H54';
      waves = [arc(78, 40, 10, -50, 50), arc(78, 40, 19, -45, 45)];
    } else if (kind === 'whip') {
      metalD = 'M50 16 V62 M50 62 L24 78 M50 62 L76 78 M50 62 L37 75 M50 62 L63 75'; mastD = 'M50 62 V90 M38 90 H62';
      waves = [arc(50, 16, 11, 135, 225), arc(50, 16, 20, 140, 220), arc(50, 16, 11, -45, 45), arc(50, 16, 20, -40, 40)];
      extra += dot(50, 14, 5, '#ff3b30');
    } else if (kind === 'dish') {
      dish = true; metalD = 'M42 48 L64 26'; mastD = 'M42 52 V80 M42 80 L28 92 M42 80 L56 92';
      waves = [arc(66, 24, 10, -95, 5), arc(66, 24, 19, -90, 0)];
      extra += dot(65, 25, 5, '#ff3b30');
    } else if (kind === 'dipole') {
      metalD = 'M8 50 L50 34 L92 50'; mastD = 'M50 34 V90 M38 90 H62';
      waves = [arc(50, 30, 10, -140, -40), arc(50, 30, 19, -135, -45)];
      extra += dot(8, 50, 4, '#ffb000') + dot(92, 50, 4, '#ffb000') +
        '<rect x="45" y="30" width="10" height="8" rx="2" fill="#ffb000" stroke="' + OUT + '" stroke-width="2"/>';
    } else {
      metalD = 'M30 32 H70 M50 34 L26 72 M50 34 L38 72 M50 34 L62 72 M50 34 L74 72 M50 32 V16'; mastD = 'M50 34 V90 M38 90 H62';
      waves = [arc(50, 16, 11, 140, 220), arc(50, 16, 20, 145, 215), arc(50, 16, 11, -40, 40), arc(50, 16, 20, -35, 35)];
      extra += dot(50, 14, 5, '#ff3b30');
    }
    var b = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">';
    waves.forEach(function (w) { b += line(w, wave, 4); });
    b += line(mastD, '#7a8288', 6);
    if (dish) b += '<ellipse cx="40" cy="50" rx="26" ry="11" transform="rotate(-40 40 50)" fill="' + metal + '" stroke="' + OUT + '" stroke-width="3"/>' +
      '<ellipse cx="42" cy="48" rx="17" ry="5" transform="rotate(-40 42 48)" fill="#ffffff" fill-opacity=".35"/>';
    b += line(metalD, metal, 4.5) + extra + '</svg>';
    return b;
  }

  function device(key) {
    var r = new Rng(key), g = new Grid(18, 18), y = 6;
    g.rect(14, 2, 14, 3, 'D'); g.put(14, 1, 'R'); g.rect(2, 4, 15, 13, 'M'); g.rect(3, 5, 14, 10, 'K');
    for (var x = 4; x <= 13; x++) { y = Math.max(6, Math.min(9, y + Math.floor(r.next() * 3) - 1)); g.put(x, y, 'C'); }
    [4, 6, 8].forEach(function (x) { g.put(x, 12, 'D'); });
    g.put(13, 12, 'R'); g.outline();
    var m = {O: OUT, K: '#101410', D: '#3a3f44', R: '#ff3b30'};
    m.M = r.pick(['#c9b27a', '#8a9aa0', '#6a7a5a', '#b5823b']);
    m.C = r.pick(['#ffb000', '#7dff9b', '#5ce1ff']);
    return g.svg(m);
  }

  var RETRO = {
    amber: ['#f2a531', '#b26d14', '#5c3406'], orange: ['#e8752e', '#a84c16', '#4c1e06'], coral: ['#e9694f', '#a8402c', '#4e1a10'],
    mustard: ['#d8a93c', '#93701d', '#47350a'], rust: ['#bf5330', '#7f3018', '#f3dfc4'], sand: ['#eadbb8', '#b39f74', '#5e4a28'],
    cream: ['#f5ecd8', '#c4b48f', '#6a5532'], teal: ['#2f9c8f', '#1d675e', '#e6f4f1'], slate: ['#4d6b88', '#30475e', '#e4ecf3'],
    dusk: ['#7d5a96', '#523966', '#f1e4f6']
  };
  var COMBOS = [['amber', 'teal', 'cream'], ['orange', 'cream', 'slate'], ['coral', 'slate', 'amber'], ['mustard', 'rust', 'sand'],
    ['rust', 'sand', 'teal'], ['teal', 'amber', 'orange'], ['cream', 'orange', 'slate'], ['amber', 'dusk', 'coral'],
    ['orange', 'slate', 'sand'], ['coral', 'sand', 'teal'], ['sand', 'rust', 'amber'], ['slate', 'amber', 'cream']];
  var GLYPHS = [['.KKK.', 'K...K', '...K.', '..K..', '.....', '..K..'], ['..K..', '..K..', '..K..', '..K..', '.....', '..K..'],
    ['.K.K.', 'KKKKK', 'KKKKK', '.KKK.', '..K..', '.....'], ['.K.K.', 'KKKKK', '.K.K.', 'KKKKK', '.K.K.', '.....']];
  function balloon(g, x, y, w, h, k, shade, tailLeft) {
    g.rect(x + 1, y, x + w - 2, y + h - 1, k); g.rect(x, y + 1, x + w - 1, y + h - 2, k);
    g.fill(x + 2, x + w - 3, y + 1, k.toUpperCase()); g.fill(x + 1, x + w - 2, y + h - 2, shade);
    var tail = tailLeft ? [[x + 2, y + h], [x + 3, y + h], [x + 2, y + h + 1], [x + 1, y + h + 2]]
      : [[x + w - 3, y + h], [x + w - 4, y + h], [x + w - 3, y + h + 1], [x + w - 2, y + h + 2]];
    tail.forEach(function (p) { g.put(p[0], p[1], shade); });
  }
  function inside(r, g, x, y, w, h, ink) {
    var t = r.next();
    if (t < .34) { var cx = x + Math.floor(w / 2) - 3, cy = y + Math.floor(h / 2); [0, 3, 6].forEach(function (dx) { g.put(cx + dx, cy, ink); }); }
    else if (t < .67) { for (var i = 0; i < (h > 8 ? 3 : 2); i++) g.fill(x + 3, x + 3 + Math.max(3, Math.floor((w - 7) * (.45 + r.next() * .55))), y + 2 + i * 2, ink); }
    else g.sprite(r.pick(GLYPHS), x + Math.floor((w - 5) / 2), y + Math.floor((h - 6) / 2), {K: ink});
  }
  function balloonColours(keys) {
    var m = {O: '#101010'};
    Object.keys(keys).forEach(function (k) { m[k] = keys[k][0]; m[k.toUpperCase()] = '#ffffff/.32'; });
    return m;
  }
  function group(key) {
    var r = new Rng(key), cb = r.pick(COMBOS), a = RETRO[cb[0]], b = RETRO[cb[1]], c = RETRO[cb[2]];
    var g = new Grid(22, 22), lay = Math.floor(r.next() * 3);
    if (lay === 0) { balloon(g, 1, 2, 14, 9, 'a', '1', true); inside(r, g, 1, 2, 14, 9, '4'); balloon(g, 7, 11, 14, 8, 'b', '2', false); inside(r, g, 7, 11, 14, 8, '5'); }
    else if (lay === 1) {
      balloon(g, 1, 1, 13, 7, 'a', '1', true); inside(r, g, 1, 1, 13, 7, '4');
      balloon(g, 8, 8, 13, 7, 'b', '2', false); inside(r, g, 8, 8, 13, 7, '5'); balloon(g, 2, 15, 9, 5, 'c', '3', true);
    } else { balloon(g, 7, 1, 14, 8, 'b', '2', false); balloon(g, 1, 6, 15, 10, 'a', '1', true); inside(r, g, 1, 6, 15, 10, '4'); }
    g.outline();
    var m = balloonColours({a: a, b: b, c: c});
    m['1'] = a[1]; m['2'] = b[1]; m['3'] = c[1]; m['4'] = a[2]; m['5'] = b[2];
    return g.svg(m, {A: a[0], B: b[0], C: c[0]});
  }
  function openGroup(key) {
    var r = new Rng(key), a = RETRO[r.pick(['amber', 'orange', 'coral', 'mustard', 'rust', 'sand', 'teal', 'slate', 'amber', 'orange'])];
    var g = new Grid(22, 22);
    balloon(g, 2, 3, 18, 13, 'a', '1', true);
    g.sprite(['.K..K.', 'KKKKKK', '.K..K.', '.K..K.', 'KKKKKK', '.K..K.'], 8, 6, {K: '4'});
    g.outline();
    var m = balloonColours({a: a}); m['1'] = a[1]; m['4'] = a[2];
    return g.svg(m, {A: a[0]});
  }
  function collection(key, name) {
    var r = new Rng(key);
    var disk = r.pick(['#2f4a7a', '#7a2f45', '#2f6a4a', '#3a3a40', '#6a4aa0', '#b5523b', '#1f5f6a']);
    var stripe = r.pick(['#f2a531', '#e9694f', '#2f9c8f', '#d8a93c', '#e8752e']);
    var own = String(name || '').split(' (')[0].trim(), t = own || key;
    if (t.length > 9) t = t.slice(0, 9);
    t = t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    var fs = t.length > 7 ? 9 : 11;
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">' +
      '<path d="M14 10 H78 L90 22 V86 Q90 90 86 90 H14 Q10 90 10 86 V14 Q10 10 14 10Z" fill="' + disk + '" stroke="' + OUT + '" stroke-width="3" stroke-linejoin="round"/>' +
      '<rect x="28" y="10" width="44" height="26" fill="#c9ced2" stroke="' + OUT + '" stroke-width="2.5"/>' +
      '<rect x="56" y="14" width="10" height="18" rx="1" fill="' + disk + '"/>' +
      '<rect x="20" y="48" width="60" height="38" rx="3" fill="#f4efe1" stroke="' + OUT + '" stroke-width="2.5"/>' +
      '<rect x="21.3" y="49.3" width="57.4" height="7" fill="' + stripe + '"/>' +
      '<text x="50" y="75" text-anchor="middle" font-family="monospace" font-weight="700" font-size="' + fs + '" fill="#222222">' + t + '</text>' +
      '</svg>';
  }

  var cache = {}, size = 0;
  return function (seed, name) {
    var c = classify(seed), ck = c.key + '|' + (name || '');
    if (cache[ck]) return cache[ck];
    var s = c.kind === 'person' ? person(c.key) : c.kind === 'bot' ? bot(c.key) : c.kind === 'station' ? station(c.key) :
      c.kind === 'device' ? device(c.key) : c.kind === 'group' ? group(c.key) : c.kind === 'collection' ? collection(c.key, name || '') : openGroup(c.key);
    if (++size > 600) { cache = {}; size = 1; }
    return (cache[ck] = s);
  };
})();
/* The picture as an <img> source. */
function faceUrl(seed, name) { return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(faceSvg(seed, name)); }
