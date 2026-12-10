#!/usr/bin/env python3
"""A link to a group, in a browser against a real station.

    python3 tool/build.py && python3 test/group_link_smoke.py http://127.0.0.1:8099/

The page opened with a group in its address (#g=<name or X5 callsign>), or
named by xprs.dev/in/<name> (in/shell.js passes it as XPRS_REMOTE.group and
leaves the address as it was shared), starts on that group, followed. Checks:
  - an open group by name: opened, followed, and a visitor can write in it;
  - a group by its X5 callsign: opened, with the note that what a non-member
    writes asks to join (XPRS.md 10.3);
  - the address changing while the page is open switches the group;
  - Share link gives xprs.dev/<x5> for a callsign and xprs.dev/<name>
    for a name, lowercase;
  - where the page is the map, the drawer comes up full on the group, not
    folded over the map (it was: the group opened behind the map);
  - a group named by XPRS_REMOTE.group with no #g= opens the same way;
  - no "Open in XPRS" on a station's own page (it is for xprs.dev), and one
    when the page was reached through xprs.dev;
  - an address that names no group opens the usual room.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdp import Cdp  # noqa: E402

URL = (sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8099/').rstrip('/') + '/'
SHOTS = os.environ.get('SHOTS', '')
fails = 0


def check(ok, what, got=None):
    global fails
    print(('  [PASS] ' if ok else '  [FAIL] ') + what + ('' if ok or got is None else f'  [{got}]'))
    fails += 0 if ok else 1


def shot(c, name):
    if not SHOTS:
        return
    import base64
    d = c.send('Page.captureScreenshot', {'format': 'png'})['data']
    with open(os.path.join(SHOTS, name + '.png'), 'wb') as f:
        f.write(base64.b64decode(d))


# The room's header, wherever the layout puts it: the drawer's head on the
# map page, the room bar without one. One name, one line, its buttons.
HEAD = ("(function(){var h=mapui?document.getElementById('shead'):document.getElementById('roombar');"
        "return h?h.innerText:''})()")
NAME_ON_SCREEN = ("(function(n){var t=document.getElementById('msgs').innerText+'\\n'+%s;"
                  "return t.split(n).length-1})" % HEAD)


def main():
    c = Cdp('chromium', os.path.expanduser('~/snap/chromium/common/group-link-smoke'))
    try:
        c.attach()
        c.send('Emulation.setDeviceMetricsOverride',
               {'width': 412, 'height': 860, 'deviceScaleFactor': 1, 'mobile': True})

        # An open group by name.
        c.load(URL + '#g=lisboa')
        time.sleep(4)  # past the look for an extension: the page makes a key
        check(c.eval('curRoom') == 'o:LISBOA', 'a named group in the address opens it', c.eval('curRoom'))
        check('LISBOA' in (c.eval('JSON.stringify(myGroups)') or ''), 'and follows it')
        head = c.eval(HEAD) or ''
        check('open group' in head.lower(), 'its header says it is an open group', head[:80])
        check(c.eval(NAME_ON_SCREEN + "('LISBOA')") == 1, 'and names it once, nowhere else',
              c.eval(NAME_ON_SCREEN + "('LISBOA')"))
        check(c.eval("!document.getElementById('txt').disabled") is True, 'a visitor can write in it')
        check(c.eval("!!document.querySelector((mapui?'#sacts':'#rb-acts')+' [aria-label=\"Share link\"]')") is True,
              'Share link is offered, in the header')
        check(c.eval("!document.querySelector('[aria-label=\"Open in XPRS\"]')") is True,
              "no 'Open in XPRS' on a station's own page")
        check(c.eval("groupLink('LISBOA')") == 'https://xprs.dev/lisboa',
              'its link is xprs.dev/<name>', c.eval("groupLink('LISBOA')"))
        check(c.eval("groupLink('SERVER')") == 'https://xprs.dev/in/server',
              'a group named like a page of the site keeps /in/', c.eval("groupLink('SERVER')"))
        if c.eval('mapui'):
            check(c.eval("document.body.getAttribute('data-sh')") == 'full',
                  'the map page: the drawer is up full on the group', c.eval("document.body.getAttribute('data-sh')"))
            check(c.eval("document.body.classList.contains('sindex')") is False, 'showing the group, not a list')
        else:
            print('  [NOTE] no map on this station: the drawer is not checked')
        shot(c, 'group-open')

        # The address changes while the page is open: a group by its callsign.
        c.eval("location.hash='#g=X5ABCD'")
        time.sleep(1.5)
        check(c.eval('curRoom') == 'o:X5ABCD', 'the address changing switches the group', c.eval('curRoom'))
        head = c.eval(HEAD) or ''
        check('members write' in head, 'a group with a callsign: its members write', head[:90])
        check(c.eval(NAME_ON_SCREEN + "('X5ABCD')") == 1, 'named once', c.eval(NAME_ON_SCREEN + "('X5ABCD')"))
        check(c.eval("document.getElementById('txt').disabled") is True,
              'a non-member has no message box there')
        check(c.eval("document.querySelector('.input-area').offsetHeight") == 0,
              'and the box is not on the page at all')
        check('Ask to join' in (c.eval("document.getElementById('shutbar').innerText") or ''),
              'and is offered Ask to join, where the box would be')
        # Its folders (10.2), as the station lists them with the group.
        c.eval("groupInfo.X5ABCD=groupInfo.X5ABCD||{};groupInfo.X5ABCD.subs=[{g:'X5SUB1',name:'Recipes'}];"
               "noteSubs('X5ABCD',groupInfo.X5ABCD.subs);renderSide();drawGroupNote('X5ABCD')")
        time.sleep(0.3)
        side = c.eval("document.getElementById('side').innerText") or ''
        check('Recipes' in side, 'a folder of the group is on the list of rooms', side[-120:])
        note = c.eval("document.getElementById('msgs').innerText") or ''
        check('Recipes' in note, 'and offered inside the group')
        c.eval("switchRoom('o:X5SUB1')")
        time.sleep(1.5)
        check(c.eval('curRoom') == 'o:X5SUB1', 'a folder opens as a room of its own', c.eval('curRoom'))
        head = c.eval(HEAD) or ''
        check('X5ABCD' in head, 'with the way back up to its group, in the header', head[:120])

        # What the page signs and sends, whatever the station makes of it.
        c.eval("window.__w=[];window.__post=postWire;postWire=function(w,cb){__w.push(w);cb(true)}")
        def sent():
            return c.eval("__w") or []
        # Asking to join from a folder asks the WHOLE group, once.
        c.eval("window.prompt=function(){return 'Ana from the club'};"
               "localStorage.removeItem('xprs_joinreq_X5ABCD');askToJoin('X5SUB1')")
        check(c.wait("true") and any(w.startswith('t:message ') and ' d:X5ABCD ' in w and 'Ana from the club' in w
                                     for w in sent()), 'Ask to join in a folder asks its group')
        check(not any(' d:X5SUB1 ' in w and 'Ana from the club' in w for w in sent()), 'and not the folder')
        c.eval("drawGroupNote('X5SUB1')")
        check('You asked to join' in (c.eval("document.getElementById('shutbar').innerText") or ''),
              'the folder then says the request is on its way')
        # The admin's yes invited her to the group and its folder: one Join takes both.
        c.eval("groupInfo.X5ABCD.role='invited';groupInfo.X5ABCD.offer='aaaaaa';groupInfo.X5ABCD.loaded=true;"
               "groupInfo.X5SUB1.role='invited';groupInfo.X5SUB1.offer='bbbbbb';groupInfo.X5SUB1.loaded=true;"
               "acceptGroup('X5SUB1')")
        check(c.wait("groupInfo.X5ABCD.role==='member'&&groupInfo.X5SUB1.role==='member'", 8),
              'one Join accepts the group and its folder')
        ws = sent()
        check(any(' d:X5ABCD ' in w and 'r:aaaaaa accept:member' in w for w in ws)
              and any(' d:X5SUB1 ' in w and 'r:bbbbbb accept:member' in w for w in ws), 'both acceptances signed')
        c.eval("groupInfo.X5ABCD.role='none';groupInfo.X5SUB1.role='none';postWire=__post")

        # Back from a folder reached through the side list: its group, then out.
        # A fresh page: the steps above changed the address, and their browser
        # entries are not the page's to walk.
        c.load(URL + '?fresh=1#g=x5abcd')   # a new document, through its link: the drawer comes up full
        time.sleep(3)
        c.eval("groupInfo.X5ABCD={subs:[{g:'X5SUB1',name:'Recipes'}],loaded:true};"
               "noteSubs('X5ABCD',groupInfo.X5ABCD.subs);groupInfo.X5SUB1=groupInfo.X5SUB1||{}")
        c.eval("followGroup('X5ABCD',true);switchRoom('o:X5ABCD');renderSide()")
        time.sleep(0.5)
        c.eval("switchRoom('global');document.body.click()")   # a click records where the page is
        time.sleep(0.5)
        c.eval("toggleSide()")
        time.sleep(0.3)
        c.eval("var e=document.querySelector('#side [data-r=\"o:X5SUB1\"]')||document.querySelector('#side [data-r=\"o:X5ABCD\"]');e.click()")
        time.sleep(0.5)
        if c.eval('curRoom') != 'o:X5SUB1':   # the folder shows under its group once the group is open
            c.eval("toggleSide()"); time.sleep(0.3)
            c.eval("document.querySelector('#side [data-r=\"o:X5SUB1\"]').click()"); time.sleep(0.5)
        check(c.eval('curRoom') == 'o:X5SUB1', 'the folder opens from the side list', c.eval('curRoom'))
        c.eval("history.back()")
        time.sleep(0.8)
        check(c.eval('curRoom') == 'o:X5ABCD' and c.eval('grpGeneral') == '', 'Back: from the folder to its group\'s list',
              c.eval('curRoom'))
        # General, then Back: the group's list.
        c.eval("switchRoom('o:X5ABCD')"); time.sleep(0.5)
        c.eval("document.querySelector('#grpnote .grpfold.gen').click()"); time.sleep(0.5)
        check(c.eval('grpGeneral') == 'X5ABCD', 'General opens')
        c.eval("history.back()"); time.sleep(0.8)
        check(c.eval('curRoom') == 'o:X5ABCD' and c.eval('grpGeneral') == '', 'Back from General: the group\'s list')
        c.eval("switchRoom('o:X5ABCD')")
        time.sleep(1)
        # A member writes, in the group's General: a group with folders opens
        # on its list (General first, then the folders), as in the app, with
        # no conversation and no message box on it.
        c.eval("groupInfo.X5ABCD.role='member';drawGroupNote('X5ABCD')")
        rows = c.eval("[].map.call(document.querySelectorAll('#grpnote .grpfold span'),function(e){return e.textContent}).join('|')") or ''
        check(rows.startswith('General|') and 'Recipes' in rows, 'the group opens on its list: General, then its folders', rows)
        check(c.eval("document.querySelector('.input-area').offsetHeight") == 0, 'no message box on the list')
        check(c.eval("[].every.call(document.querySelectorAll('#msgs .msg'),function(e){return !e.offsetHeight})") is True,
              'and no conversation under the folders')
        shot(c, 'group-list')
        c.eval("document.querySelector('#grpnote .grpfold.gen').click()")
        time.sleep(0.5)
        check(c.eval('curRoom') == 'o:X5ABCD' and c.eval('grpGeneral') == 'X5ABCD', 'General is the group\'s own conversation')
        check(c.eval("document.getElementById('txt').disabled") is False
              and (c.eval("document.querySelector('.input-area').offsetHeight") or 0) > 0, 'a member has the message box there')
        head = c.eval(HEAD) or ''
        check(head.startswith('General') and 'X5ABCD' in head, 'its header: General, under the group', head[:120])
        check(c.eval("document.querySelectorAll('#grpnote .grpfold').length") == 0, 'no folders inside General')
        shot(c, 'group-general')
        c.eval("document.querySelector((mapui?'#ssub':'#rb-sub')+' button').click()")
        time.sleep(0.5)
        check(c.eval("grpGeneral") == '' and c.eval("document.querySelector('.input-area').offsetHeight") == 0,
              'the group in the header goes back to its list')
        if c.eval('mapui'):
            c.eval("openGeneral('X5ABCD');sheetBack()")
            check(c.eval('curRoom') == 'o:X5ABCD' and c.eval('grpGeneral') == '', 'the back arrow: General to its group\'s list')
            c.eval("switchRoom('o:X5SUB1');sheetBack()")
            check(c.eval('curRoom') == 'o:X5ABCD', 'and a folder back to its group', c.eval('curRoom'))
        c.eval("openGeneral('X5ABCD')")
        check(c.eval("groupLink('X5ABCD')") == 'https://xprs.dev/x5abcd',
              'its link is xprs.dev/<x5 callsign>', c.eval("groupLink('X5ABCD')"))
        shot(c, 'group-x5')

        # Reached through xprs.dev: the same group in the installed app.
        c.eval("window.XPRS_REMOTE={station:'X3TEST',gateway:'wss://x',group:'X5ABCD'};switchRoom(curRoom)")
        time.sleep(0.5)
        href = c.eval("(document.querySelector('a[href^=\"xprs://\"]')||{}).href") or ''
        check(href == 'xprs://in/x5abcd', "through xprs.dev: 'Open in XPRS' goes to xprs://in/<group>", href)

        # Named by xprs.dev/in/<name>: XPRS_REMOTE.group, no #g=, any case.
        c.load('about:blank', ready='true')
        ident = c.send('Page.addScriptToEvaluateOnNewDocument',
                       {'source': "window.XPRS_REMOTE={station:'X3TEST',gateway:'wss://x',group:'Lisboa'}"})['identifier']
        c.load(URL)
        time.sleep(4)
        check(c.eval('curRoom') == 'o:LISBOA', 'a group named by xprs.dev/in/<name> opens it', c.eval('curRoom'))
        check('#' not in (c.eval('location.href') or ''), 'and the address is left as it was', c.eval('location.href'))
        if c.eval('mapui'):
            check(c.eval("document.body.getAttribute('data-sh')") == 'full', 'with the drawer up full')
        c.eval("location.hash='#dm=X1ABCD'")
        time.sleep(1)
        check(c.eval('curRoom') == 'dm:X1ABCD', 'a later #dm= opens that conversation', c.eval('curRoom'))
        c.load('about:blank', ready='true')
        c.send('Page.removeScriptToEvaluateOnNewDocument', {'identifier': ident})

        # Not a group name: the usual room. From a fresh load each time (a
        # change after the # alone does not reload the page).
        c.load('about:blank', ready='true')
        c.load(URL + '#g=' + 'a' * 40)
        time.sleep(3)
        check(c.eval('curRoom') == 'global', 'an address that names no group opens the usual room', c.eval('curRoom'))
        c.load('about:blank', ready='true')
        c.load(URL)
        time.sleep(3)
        check(c.eval('curRoom') == 'global', 'no group in the address: the usual room', c.eval('curRoom'))
    finally:
        c.close()
    print('\n%d failure(s)' % fails if fails else '\nall passed')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
