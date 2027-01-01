# Reusable pieces in the web chat

- **`stGet(k)` / `stSet(k, v)`**: the page's storage, `localStorage` first;
  a cookie only where `localStorage` cannot keep the value (captive WebViews),
  and a leftover cookie dropped, because a cookie goes to the server with every
  request and `xprs_nsec` is the secret key. Store anything the page keeps
  through them, never `document.cookie` directly.
- **`copyText(t, done)`**: puts text on the clipboard and calls `done(ok)`.
  A station page is plain http, where `navigator.clipboard` does not exist,
  so it falls back to a selected text field and `execCommand('copy')`. The
  npub, a group link and a person link all use it; `prompt()` only when both
  fail.
- **`keyHeld(call)`**: whether `fetchKey` will answer at once (the key is in
  `keys` or kept), so a lookup that will take a while can say so first.
- **Accounts (`accList` / `accEntry` / `accSet` / `accHold`)**: several
  identities kept in this browser (`xprs_accounts`), the one in use still in
  `xprs_nsec` / `xprs_ext`; each carries its archives (`hold`). Anything kept
  per person (not per browser) goes on the account entry through `accSet`.
- **`declareHold(list)`**: the signed `t:mailbox hold:<list> until:+30d`
  (XPRS.md 9.12), handed to this station and to each archive in the list.
- **Other stations (`remote()`, `remoteSession(c)`, `remotePost(c, wire)`,
  `remoteEach(fn)`)**: where the page can reach more than its own station
  (xprs.dev's `window.XPRS_REMOTE`), a session on another station, a wire
  posted there with our identity first, and a loop over this account's
  archives. Anything that must reach every archive (mail, receipts) uses them.
- **Finding stations (`mapFilter`, `mapMatch`, `mapChips`, `mapTagsOf`)**:
  search, an area and filters built from what stations announce in
  `t:service` (`serve:`, `source:`), freshest first, 50 at a time. A new
  criterion is a new tag from the same announcement, not new code.
- **`mapMerge(rows)` / `mapBack(page, n)` / `mapLookup(call)`**: the map's rows
  as one newest-first set, older pages read with history's `until`, and a
  callsign asked for by name.
- **`mapPos(p)` / `mapStations(rows)`**: `pos:` as XPRS.md 15.1 reads it
  (redaction bars: the middle of the square, with `box` and `range`), and
  history rows folded into one entry per station (place, key, nick,
  `archive` from `t:service serve:`). The Map view draws them; anything that
  lists stations reuses them.
- **`groupFromAddress()` / `dmFromAddress()`**: what the address asks to open,
  `#g=<group>` or `#dm=<callsign>`. A link that should land on one
  conversation (the xprs.dev map's Message, a shared link) uses these forms.

- **`wireId(w)`** (`page/chat_page.html`): the XPRS.md 5 identifier in the
  browser, `via:` and `sig:` left out. Use it wherever two rows may be copies of
  one packet: chat bubbles and the Traffic merge both key on it.
- **`trafficGroups(rows)`**: folds history rows into one entry per packet with
  a tag per direction (`sent`/`heard`) and bearer, the loudest RSSI per tag and
  a copy count. Any list of archive rows that should read as packets rather
  than copies can reuse it.
- **`backfillRooms()`**: asks a list of `/api/xprs/history` questions one after
  another on the shared `getJSON`, never in parallel, because a board has one
  HTTP worker. Reuse the chained shape for any one-off series of reads.
- **`netTurn(go, first)` / `netSend(x, body, first, failed)`**: the one door
  every request to the station goes through. One at a time on a board page
  (`NOMAP`, its one HTTP worker keeps working on requests the page gave up
  on), six elsewhere; `first` puts a person's own action ahead of the
  page's background reads. A request's timeout starts when it is sent, not
  when it was asked. `getJSON` uses it and shares one request among callers
  of the same URL. Any new XHR goes through `netSend`, never a bare
  `x.send`; only `<img>` loads still bypass it.
- **`headField(w, key)`**: one value from a wire's head (before `m:`), or
  `''`. Use it instead of a fresh regex wherever the page reads a field off a
  packet.
- **`blogPosts(rows)`**: folds history rows of one type into publications:
  joins split parts keyed on `(f, ts)` (6.6), drops a set with a hole, keeps
  the newest edition per author and `title:` (18.1). Events (26) replace by
  title the same way, so an Events feed would reuse it with `t:event`.
- **`splitSigned(head, text, cb)`**: a long text as up to nine packets split
  at spaces (7.6), signed once over the whole with the signature on the last
  part (9.1.1), or one signed packet when it fits. The forum uses it for
  topics and comments; the chat composer could use it for a long message
  instead of refusing one. `postWires()` sends them one after another.
- **`slugOf(text)`**: a label (18.1) from free text.
- **`distCell(v)`**: the Distance cell for a devices row -- the sum when the
  station could add the legs up, the first leg as a floor (`>~12 m`) when the
  relay has not said, the relay's name beside it. Anything that prints a
  device's distance (a map popup, the station panel) should call it.
- **`park()` with the `html`/`body` rule**: keeps the document scrolled one
  pixel so Android's captive-portal WebView (a swipe-to-refresh layout round
  it) does not reload the page on a scroll-up inside a panel. Any page of ours
  that scrolls in panels rather than the document, served to a phone over a
  hotspot, needs the same three lines.
- **`fit()` with the `--sa*`, `--lay-h` and `--cut` properties**: a full-height
  page that never scrolls has to end where the visitor can see, and on
  Android that is not `100%`. It asks for safe-area insets
  (`viewport-fit=cover`), cuts off what a toolbar lying over the page covers
  (window height minus the visual viewport), and guesses the Android bars for
  a WebView drawn under them that reports no inset (page as tall as the
  screen). Goes with `park()`; any phone-sized page of ours wants both.
- **`Cdp` in `test/cdp.py`**: headless Chrome driven over the DevTools
  protocol on a pipe (fds 3 and 4), no websocket module: `attach()` a page,
  `load(url)`, `eval(js)`, `wait(js, seconds)` polls until truthy. Used by
  `layout_smoke.py` (device emulation) and `feed_smoke.py` (clicking through
  the feeds); any browser test that runs script in the page starts here.
- **`test/shots.py`**: screenshots of every feed and panel (desktop, phone,
  landscape) against the mock, claimed as administrator, into a directory:
  the way to look at a change before deciding it looks right.
- **The palette on `:root`** (`--panel`, `--field`, `--line`, `--dim`,
  `--on-accent`, `--own`, `--banner`, `--hover`, `--accent-soft`, `--radius`
  beside the five colours): no grey is written twice in the stylesheet, so a
  theme is one `:root` block. New CSS uses these, never a literal grey.
- **`THEMES` with `themeChips()` / `pickTheme()`**: a named CSS preset is a
  chip with a three-colour swatch; picking previews and fills the stylesheet.
  A seventh theme is one more entry.
- **`page_<name>` settings** (`applyCss()`, `applyLogo()`, `drawBanner()`):
  anything the page lets the administrator set about itself is a string the
  station stores under `page_<name>` and reports as `page.<name>`, with no
  station-side meaning. A new one is a textarea in Administration, a line in
  `applyServices()` and a line in `adminSet()`; nothing on the server.
- **`fabSet(mode)` / `fabClick()` / `closeComposer()`**: the round + of a
  feed and the panel it opens at the top of the conversation column. A feed's
  loader redraws only while no `#composer` is open, so a new feed with
  something to add gets a mode, a form function, and that one guard.
- **`roomCreateFrom(prefix, kind, done)`**: creates a station room from any
  form whose fields are `prefix+name/about/vis/post`: the admin's New room
  and the Forum's category panel share it; a third form would too.
- **`splitSigned(head, text, cb)` and `postWires(wires, i, cb)`**: a long
  packet as parts (7.6) signed once over the whole (9.1.1), posted one after
  another. A forum topic, a reply and a post to everybody all go through them;
  so would anything else the page lets a visitor write at length.
- **`pick(name)` in `test/traffic_test.js` and `test/devices_test.js`**: lifts
  one function out of the page source by brace matching, so a page function is
  unit-tested in Node without a browser.
- **`meshPanel()` with `meshRoom()`**: a closed group's roster run from the
  page through `/api/rooms` (create, mirror, add, appoint, remove, accept,
  unmirror). Anything else whose membership is a set of stations, signed and
  spread, can be the same: a room of its own kind and this panel's actions.
- **`page/xprs_md.js`**: formatted text (XPRS.md 4.11) with no dependency
  but `sha256`/`b64uEnc`. `mdRender(text, {img, file, mention})` escapes first
  and reads the subset; the hooks draw references and callsigns, so any feed
  (a status, an event's description) can render it the same way.
  `mdToWire`/`mdFromWire` turn composer newlines into U+2028/U+2029 and back;
  `isRef`/`isImageRef`/`mdRefs` check and list content references;
  `refOf(bytes, ext)` is a file's reference in the browser.
- **`splitParts(head, text)`**: the arithmetic of `splitSigned` alone,
  `{parts|null, count, per, why}`. A composer's live "N of 9 packets" counter
  calls it so it can never disagree with what is sent.
- **`pendingPost(post, head, wires)`** with `pendFor`/`pendPrune`/`pendPills`:
  the visitor's own publication shown at once, sending, published or refused
  with Retry, until history returns the same section 5 identifier. Kept in
  localStorage only (never the cookie). Anything else that is posted and then
  read back from the archive (an alert, an event) should use it rather than
  waiting for the archive's next write.
- **`mdEditor(prefix, placeholder)`** with `mdLive`/`mdWrap`/`mdInsert`/
  `mdAttach`/`mdBusy`: the raw text beside its preview, a toolbar, the packet
  counter and the image button (shrunk to 1600 px, hashed, shown from a blob
  URL, stored with `mdUpload`). Used by the Blog and the forum's topic form;
  the ids it makes are `<prefix>-text`, `-prev`, `-count`, `-file`, and the
  form supplies `<prefix>-title`, `<prefix>-go` and a head function.
- **`mdImgHtml`/`mdFileHtml`/`mdPh`**: a reference drawn from the station
  (`/api/xprs/file/<ref>`) with a placeholder when it is not held, tap to try
  again.

## Collections: Gallery, Music, Library (page/chat_page.html, `GAL_KINDS`)

One module serves the three. Everything a kind changes is one entry of
`GAL_KINDS` (names, accepted files, grid or list, whether items carry a
preview); the data path is shared: `galTree` builds folders/items/files/likes
from the room's history, `galUpload` does preview → streamed file → item →
`t:file` for any kind, `galPut`/`galRefOf` upload and hash a file of any size
without holding it (`sha256Init/Update/Final` in xprs_crypto.js),
`galHeart`/`galLike` the likes, `fileIcon(ref)` a typed file icon (SVG, by
extension in `GAL_ICONS`), `galCover(name,glyph)` a deterministic cover where
there is no picture, `galView` the full-screen viewer, `galPlayerBar`/`galPlay`
the music player. A fourth kind is one `GAL_KINDS` entry plus its view branch.

A torrent (`torDraw`, XPRS.md 10.11) reuses the same pieces when most of its
files are pictures (`torPhotos`; `torPic` is the Gallery's notion of a
picture or a film): its folders are event cards (`galcard`/`galover`, the
first picture the cover, `galCover` when none, `torCount` the Gallery's
"N photos · N films"), the pictures a `galphotos` grid, and `torView(k)`
opens `galView` on them by handing it a one-folder `galRows` marked
`torrent` (no likes, no author: a torrent's files are not posts). Other
files stay the list below.

`tool/seed_collections.py` fills a station's collections from a manifest
through the page itself (headless Chromium), signing with a given signer
(`xprs-server sign`): demo content, or a migration.

## Groups with a callsign (2026-11-22)

- `noteSubs(g, subs)` / `groupUp` / `groupTree(g, depth)`: the folders of a
  group (XPRS.md 10.2) from the station's `group.subs`, drawn on the list of
  rooms and inside the group. A folder is a room `o:<callsign>` and needs no
  following.
- `askToJoin(g)` / `joinAsked(g)`: a non-member's one request a day; the
  message box of a group with a callsign opens only for a member
  (`drawGroupNote`). Use the same pair wherever writing needs admission.
- `joinAsk(dest, label, done)`: the request itself (dialog that says who reads
  it, signed message, remembered a day), shared by `askToJoin` (groups with a
  callsign) and `askToJoinRoom(call)` (rooms this station keeps).
  `roomJoinBar(hr)` is the shut message box of a members-only room: shut
  BEFORE typing, never a typed message turned into a request after Send.
- The message's own **Reply** button (`.msg .reply`, beside the like) calls
  `startReply(id)`; it hides itself wherever `#txt` is disabled
  (`#chatcol:has(#txt:disabled)`), so a shut room offers nothing to reply with.

## A room's head and the message box (2026-11-23)

- `IC.share` / `IC.open` / `IC.star` / `IC.staron` / `IC.folder`: inline SVG
  icons, drawn in the text colour. Use these (and add to the set) instead of
  emoji, which come out as empty boxes on a device without the font.
- `.icb`: a square icon button (38 px, `.on` when active); `.grpsec`: a small
  section heading with a rule; `.grpfolds` / `.grpfold`: a grid of rows that
  each open something. The group head (`drawGroupNote`) is built from them
  and any other "title, actions, list of places" head should be too.
- The message box hides itself wherever it is disabled: setting
  `el('txt').disabled` is the one switch (hooked once, beside `snack`). Never
  leave a disabled box on the page with an explanation in its placeholder.
- `shutBar(html)`: what stands where the box would be when nobody may write
  but there is something to do instead (Ask to join, Join an invitation).
  `switchRoom` clears it; an empty string hides it.
- `roomGate()`: whenever the station says again what this visitor may do in
  the chat rooms (`roomAccess`), call this, never `shutBar(roomBar(r))` alone:
  it sets the bar and `txt.disabled` together. A room where everyone writes
  stays open to a newcomer whose session is still on its way.
- `roomTitle(r)` / `groupUpOf(r)`: a room's name in its header ("General" for
  a group's own conversation) and the level above it (General to the group's
  list, a folder to its group). Use them for any header or back arrow.
- `groupOpenHere(g)`: is the room being read inside group `g`? The list of
  rooms shows a group's folders only then.
- `groupCount(g)` / `groupNew(g)` / `groupSeenSet(g, n)`: a room's held
  message count from the station (`n` in the group record and in each of its
  `subs`) and what is new since this browser last had it open, shown as
  "1276 (+24)" with the addition in green (`.gcnt b`, `.gnew`). The "seen"
  number lives in the browser (`xprs_gseen`); the station keeps nothing per
  visitor. Reuse for any list of rooms that should show unread counts.
- `nostrQueue(fn)` (`page/xprs_nostr.js`): every call to a NOSTR extension
  (`signEvent`, `nip04`) goes through it, one at a time; `fn(done)` calls
  `done()` when the extension answered. nos2x shows a popup per request and
  can deny a queued one when the previous popup closes. Any new `window.nostr`
  call belongs in it.
- `noticed{}` + `openedAt` (beep): a message beeps only the first time this
  page sees it and only if sent after the page opened; rooms drawn again on
  switching stay quiet. Reuse for any "new since you came" signal.
- `daysStuck()`: among sticky separators that share one scroll box, only the
  newest stuck one shows. Reuse for any other sticky headers in a list.
- `navHere()` / `navCheck()` / `navRestore(s)` (Back goes back a section):
  every place a tap leads to is one history entry (address unchanged), open
  overlays (menu, side list, picture viewer) included so Back closes them
  first. A new place or overlay only needs its state added to `navHere()` and
  its way back to `navRestore()`; taps are picked up on their own.
- **`look(what)` / `lookDone()` / `lookState(room)` / `roomAnswered(room)`**
  with the `.messages[data-look]` and `[data-none]` rules: what a section
  says while it has nothing to show. `look('posts')` writes "Looking for
  posts…" until the answer is drawn (`lookDone()`); a conversation says "No
  messages here yet" only once its own history came (`roomAnswered()`).
  Anything new that fills `#msgs` from a request calls `look()` when it
  clears the column and `lookDone()` where it draws, and never prints an
  empty note before the station answered. `svcKnown`, `roomsLoaded`,
  `alertsLoaded` and `blogLoaded` say which first answers have come.
- **Held answers in `test/look_smoke.py`**: `getJSON` wrapped in the page so
  every answer waits for `release()`. A slow link made exact, for testing
  what the page shows between asking and being answered.
- **`posBarred(lat, lon, rangeM)` with `mapPos(pos)`**: a place written as
  a station airs it (XPRS.md 6.2.1, the core's `xprsPosAuthored`): the
  digits past the range barred, `49█████,8█████` at 100 km; `mapPos` reads
  it back to the middle of its square. `test/place_test.js` holds both to
  the core's worked values. Anything in the page that shows or previews a
  station's place uses these, never a rounding of its own.
- **`canSwitch()` / `useBtn(c)` / `mapUse(s)` / `baseSwitch(c)`**: another
  archive as the page's base, where the shell can make one
  (`XPRS_REMOTE.use`, xprs.dev only): `useBtn` is the Visit button for any
  list of archives, `mapUse` the popup's, `baseSwitch` keeps the map's view
  (`mapViewKept()` reads it back once, in `mapInit`) and opens the portal on
  it. `test/base_switch_test.js`; the page half end to end in
  `test/accounts_smoke.py`.
- **`profileArchivers(j, done)` / `holdersOf(j)` / `profileAround(done)`**:
  the person's archives as the network knows them (their signed
  `t:mailbox hold:`, XPRS.md 9.12, passed between archives 12.9.5), like a
  NOSTR relay list: a session reply's `holders` is the account's list, this
  browser's copy only a cache; where the station knows none, the other
  archives in reach are asked before anything is declared. `done(list,
  adopted)`: an adopted list is never re-signed by the page.
  `test/profile_test.js`; a new browser end to end in
  `test/accounts_smoke.py` (`/__mailbox` on the mock seeds what a station
  learned from its peers).
- **`mapTagOne(t)` / `mapTagName(t)`**: what a station announces
  (`serve:archive`...), named for ONE station (a popup: "Archive") or for
  a group of them (a filter chip: "Archives").
- **`mapCluster(pts, project, near)`**: points into groups whose members lie
  within `near` screen pixels at the zoom drawn, one pass over a grid; any
  map that draws many markers merges them with it (`test/map_cluster_test.js`).
  **`mapKind(s)` / `mapShows(s)`**: archive (`serve:archive`, any machine),
  person (`X1`) or other station, and whether the filter over the map shows
  it; the map and the Stations list both read it.
- **`mapMercator(z)`**: a `[lat,lon]` to Web Mercator pixels at zoom `z`,
  the same as Leaflet's `project()` without its objects (tens of thousands
  of points in milliseconds); use it for any per-point work over many.
- **`mapFanOut(n)`**: `n` places around a centre in pixels, a ring for up to
  nine, a spiral beyond, a finger apart: fanning out anything stacked on one
  spot (with `mapSpiderOpen` drawing legs from the centre).
- **`mapDiscSize(n, top)`**: a circle's diameter whose area grows with `n`
  against the largest `top` in view (square root), with a floor so a quiet
  view stays small; any proportional symbol on the map.
- **`feedRead(name, url, limit, cb, opt)`** (with `feedPut`, `feedAnswer`,
  `keepGet`/`keepPut`): a listing of `/api/xprs/history` read again and
  again. On a station's own network it is `getJSON`, unchanged. Thrifty
  (`THRIFTY`: over a Reticulum link, or `?thrifty=1`) the rows read stay in
  IndexedDB (`xprs-keep`, one record per station and listing, the 120 used
  last), are handed to `cb` at once at the next visit, and a repeated read
  asks only `since=` the last ask (five minutes of overlap) and `after=`
  the station's `cursor` (API-HTTP.md: of those minutes, only what it filed
  since its last answer), the whole window again every half hour. `opt`: `cap`, `ms`, `full`, `sess` (rows
  depend on the session), `draw`, `grow` (never replace: stations seen).
  ANY new listing the page polls goes through it, never a bare `getJSON`
  on a clock. `every(ms)` is the period of a throttle, four times longer
  when thrifty; `tabMs(t)` a tab's clock. `test/thrift_smoke.py`.
- **`likeBtn(id)` / `sendLike(id)` / `applyReaction(row)` / `loadLikes(name, q)`**:
  likes (XPRS.md 7.5) for anything with an identifier: `likeBtn` is the
  heart of a card, a bubble's is `.likes`; `applyReaction` takes reaction
  rows in any order (the newest word per callsign wins); `sendLike` signs
  `add:like` or `remove:like`, with `d:` when the post lives in a room.
  A new kind of post gets its heart by calling `likeBtn(p.id)` and
  `loadLikes`. `test/likes_smoke.py`.
- **`keyKept(c)` / `keyKeep(c, k)`**: a person's key, kept in the browser
  once it derives to the callsign asked for, so it is asked of no station
  twice.
- **`installOffer()` / `installApp()`**: the menu's "Install as an app",
  shown when the shell that carries the page can install it
  (`XPRS_REMOTE.install`: `state()` is `ask`, `ios`, `menu` or `no`).
- **`test/cdp.py` `Cdp.watch` / `Cdp.events`**: protocol events kept for a
  test (WebSocket frames, to count the bytes a page costs).
  `test/app_bench.py` counts them against a live station;
  `test/shell_smoke.py` runs the real shell and worker with Reticulum
  stood in for (`FAKE_RNS`), for anything in `in/shell.js` or `in/sw.js`.
- **`contract/mock_station.py`**: `since=` on the history, `/__asks` (what
  was asked, with how many rows came back), `/__row` (a packet heard from
  elsewhere).
- **`mdUpcaseRefs` / `mdTypingRef` / `mdIsGroupName`** (`page/xprs_md.js`):
  a composer's `@` / `#` words uppercase on send, the word being typed, and
  what `#NAME` is (XPRS.md 7.5.3); the app's Dart reader has the same three
  and `test/blog_test.js` checks both against the app's cases.
- **`refWords(box, text)`** (chat page): a bubble's words with `@CALL` and
  `#GROUP` as links (a private conversation, a group) and the rest as text
  nodes; `refSuggest()` / `refPick()` the message box's completions;
  `noteMention(row, room)` tells the visitor they were named, unless muted.

## A part of the page only some stations carry (2026-11-29)

`/*MAP{*/ ... /*}MAP*/` around code or CSS the full page needs and a board
does not; `tool/build.py` cuts it from the board page (`lite_of`) and sets
`NOMAP`. Reuse the markers' mechanism (`MAP_PART`, `lite_of`) for the next
part a small station cannot carry, rather than a second page. Guard it in
`test/offline_test.py` (what the board page must not hold, what it must keep).

`test/offline_smoke.py`: Chromium with `--host-resolver-rules=MAP * ~NOTFOUND
, EXCLUDE 127.0.0.1` (Cdp's `args`) and `Network.requestWillBeSent` events
proves a page asks nothing of another origin. The mock serves the board page
with `MOCK_PAGE=lite`.

## The packet codec: page/xprs_packet.js (2026-12-08)

The page's ONLY packet codec, twin of the core's XprsPacket: `xpParse(w)`
(wire -> JSON form, XPRS.md 4.10), `xpEncode(o)` (JSON form -> wire, t first,
m/sig/via last), `xpCanon(w)` (what is signed and identified), `xpGet(w,k)`,
`xpWithout(o,keys)`. Signing (`signAny`, `signP`, `galSign`, `nostrSignWire`)
takes the JSON-form object. Never glue `'t:x f:'+...` or split on `' m:'`;
test/packet_test.js holds the codec to every packet in the spec corpus.

## A person's page (2026-12-11)

`personOf(call, rows)` turns one callsign's history rows (`kind=identity,status,blog`,
`call=`) into `{nick, pic, statuses, posts, home}`; `personHome(text)` reads
the layout lines a home text starts with (`sections:`, `recommend:`), ending
a line at U+2028/U+2029 as XPRS.md 4.11 writes it; `personHtml(p)` draws
them with `blogCard` and `mdHtml`. Opened as the room `p:<X1>`, from
`#p=<X1>` or the shell's `XPRS_REMOTE.person` (`personFromAddress`). Any view
of "what this archive keeps of one person" reuses `personOf` rather than
filtering rows again. The shell's `ownedBy(proof, x3, nonce)` is the check
that an X3 answering for an X1 is that person's (its proof, then `admin`).

When the person's devices are off (phase 2): the shell's `keptBy(gatewayX3, g)`
finds an archive that keeps a callsign (the gateway's own when it holds their
posts, else the history answer's `try`, raced with `race`), and
`preferMine(own, other)` gives a promise a head start (`MINE_FIRST_MS`) before
a second one is started, the first proven winning. Any "this one, else
whoever keeps it" reach reuses the two; `personOf`'s `newest` is the age a
page shows for what an archive holds.

Several devices (2026-12-12): the shell's `theirs(v, g)` runs after the
person's own device won. When that device hosts no rooms, it asks it for the
person (`try`) and opens the first station that proves to be theirs
(`/api/admin`) and hosts rooms, over its named link (`NAMED`). `roomsAt(c)`
counts the rooms a station lists, and `json(r)` parses a link answer.
`hersAmong(cs, g, rooms)` is the one check that a station is the person's
own device (its `/api/admin` is the person, optionally hosting rooms), and
`x3sIn(d, not)` takes the X3s an answer's `try` names. `keptBy` asks them
before settling on an archive's copy: the gateway can resolve a person to
an install they no longer run.

Files from any holder: on a file 404 the shell's `elsewhere(a, h, r)` reads
the same reference from each station named in `try`, keeping a 206/413 or a
200 whose hash checks (`sameHash`). `byParts(path)` reads a file larger than
`fileMax` by `Range:` and checks the whole. In the page, `galRead(call, cb)`
and `galTopics(call, cb)` read a collection room's items and folder names,
for Gallery, Music, Library and the person page alike.

## A person's place (`chat_page.html`, the `pp*` functions)

- `ppWords(s, file)`: a protocol label or a file name as a person writes it
  (`what-i-carry-on-a-hike` → "What I carry on a hike", `hike-to-the-ridge.gpx`
  → "Hike to the ridge"). Titles on the wire are lowercase labels (XPRS.md
  18.1), so anything that shows one uses this, not `galName` (which title-cases
  album names).
- `personShow()`: the one way the person page is drawn. It also asks for the
  person's photos, music and documents at most once a minute. A new path that
  redraws the page calls it, never `personHtml` directly.
- `ppWhoLoad(calls, done)` / `ppWho`: names and pictures for a list of
  callsigns, from each one's newest identity, asked once per visit and only
  while the list is on screen. Reuse it for any list of people.
- `personTitle()` + `roomSub()` + `sheetBack()` → `ppBack()`: an inner view of
  a room named in the drawer's own header, whose back arrow walks the inner
  views first. That's the shape for any room with sub-screens.
- `body.visit`: a room that should read as a page on a wide screen gets a
  wider panel (`sheetDraw`).
- `ppCoverMap(pos)`: a still, faded piece of the station's own hosted map
  (`mapWorld`, `mapLibs`, `mapRanges`, as the Map view) around a `mapPos`
  place, one Leaflet map moved into each redraw (`#ppcovermap` placeholder).
  A blurred square fills the width; an exact place is zoom 13. Reuse it for
  any backdrop that shows where somebody is; map-only, so it sits between
  the MAP markers and does nothing with NOMAP.
- `mapWorldKept()` / `mapWorldKeep(w)`: the world map drawn last, whichever
  station named it. `mapWorld` hands it over before the station is known
  (xprs.dev reaches it meanwhile). A reference names its bytes, and the
  parts already read are in IndexedDB (`mapKeepGet`), so a return visit draws
  at once. Any map that must show before the network answers starts from it.
- `mapToPerson(call, pos)`: the whole-page map turned to a person, about
  500 km across, once per opening of their page. The place comes from their
  profile, else the map's own rows, else the place kept from the last visit
  (`xprs.in.mappeople`). The panel's side is left out of the view
  (fitBounds padding from `#content`). Reuse it to show where anyone is.
- `personOf` keeps a person's own announcements only: a `t:status` with `r:`
  or `root:` is a reply or a quote (XPRS.md 7.4, 7.5.1), not an update.

## Drawn pictures (`page/xprs_faces.js`)

`faceSvg(seed, name)` / `faceUrl(seed, name)`: the face, animal, bot,
antenna or balloon the app draws for a callsign (a port of the app's
`generated_avatar.dart`, checked SVG for SVG by `test/faces_test.js`).
Anywhere the page shows somebody without a picture of their own, it uses
this, never initials or a colour of its own. Show it with
`image-rendering:pixelated`, since it's pixel art with no background.

## Telegram Mini Apps (`page/xprs_tg.js`, 2026-12-16)

`XprsTg`: what every XPRS page opened inside Telegram shares. Each Mini App
lives at its own path of the hub (`hub1.xprs.dev/map/`; the station serves
the page at any one-word path, core `StationWebServer.isAppPath`), so a new
app needs no new name or certificate. `XprsTg.app()` says which app the
address names.

- In the head: a script holding the file (the `/*TG*/` marker, inlined by
  `tool/build.py`), then `XprsTg.tidy()`. Telegram's own script is asked for
  only inside Telegram, reads its launch data, and the address goes back to
  the page (a `startapp=p_X1ABCD` / `dm_X1ABCD` becomes `#p=` / `#dm=`).
- `XprsTg.start({back: fn})`: ready, full height, swipe-to-close off (a
  map pans), links to other sites handed to Telegram, Back calls `fn`.
- `XprsTg.paint(header, bar, back)`: Telegram's header and bottom bar in the
  page's colours (`XprsTg.hex` reads a computed colour), its Back button
  shown while there is something to go back from.
- `XprsTg.initData()`: Telegram's signed launch data. The station believes it
  only after core `telegramInitDataCheck` (the server half).

The chat page's own part is three small functions (`tgStart`, `tgDraw`,
`tgBack`); a new Mini App writes its own three, nothing more. Map-only: the
head scripts and the page's part sit between the MAP markers, so the board
page stays as it was.

- `XprsTg.user()` (who opened the app, unchecked) and `XprsTg.initData()`
  (Telegram's signed word for it, checked by a station or the person's
  phone).
- `XprsTg.keep(k, v)` / `XprsTg.kept(k, cb)`: Telegram's SecureStorage
  (DeviceStorage where there is none), Bot API 9.0+.
- The person's own key inside Telegram (`tgKeyAsk`, `tgKeySend`,
  `tgKeyTake`, `tgKeyUse`, `tgBar`, `tgLinkButton` in `chat_page.html`, map
  build only): asks the station who states `TG<id>`, then that person's
  phone with a split message (`idtype:telegram`, the launch sealed once, the
  signature only on the last part, so the other parts carry the most). The
  phone answers with a sealed message: the key (it must match the person's
  callsign) or a reason. A bar at the top shows "Getting your identity...",
  the reason or "did not answer" with Retry; Accounts has "Get my identity
  from my phone". The page's own key is dropped once the person's is in.
- `partWords(row, po)` (`chat_page.html`): the words of one part of a split
  message. That is its `m:`, or its sealed `x:` opened with the peer's key
  (fetching the key, or asking the NOSTR extension, and drawing again when
  that answers). It returns `undefined` while waiting and `null` when the
  part cannot be opened. `joinPart` uses it, so plain and sealed parts make
  one message the same way, and the whole carries `partIds`, which
  `ackOnce` receipts one by one.
- **`XprsTerm(cols, rows)`** (`page/xprs_term.js`, full page only): what a
  terminal shows, in JavaScript: `write(text)`, then `html(row)`, `runs(row)`,
  `text(row)` and `choices(from)` (the keys a page of a game offers). The rules
  of the core's `term_screen.dart`. For any text with terminal colours.
- **`gmAsk(q, cb)`**: one call to a wapp a station runs as text (`POST
  /api/text`), on this station or, where the page reaches others, on the main
  hub; strictly one after another, with the session and `gmLock()` (what opens
  a person's own things there, as over SSH). Another text wapp in the page
  needs only its name instead of `games`.
