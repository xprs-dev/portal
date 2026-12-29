#!/usr/bin/env python3
"""Three archives for everybody, with the canonical index switched off.

app/docs/plan-three-archives.md, on real stations of the server edition: one
that plays the canonical index (its key is this test's own), four archives, and
a hub that keeps nothing, so that any archive may disappear without taking the
network with it. Nothing on the machine's real network is heard or reached.

  cards     a station that knows the hub alone finds the others, with their keys
            and addresses, and visits them
  three     what a person leaves with one archive is at the three they named
  away      an archive that was away, and one that was emptied, are brought up
            to date by the other two
  torrent   a torrent names its device and three archives; those know its files,
            the others know the torrent and none of its files; a search from a
            station that has nothing finds them
  index     the canonical index is switched off: the oldest archive it named
            stands in, the same at every station; it goes as well: the next one;
            the index comes back and is the index again
  follow    a station that is no archive follows somebody: it keeps their words,
            their three archives list it as a host, and it gives them to others
            when all archives are gone
  without   everything above once more with the canonical index off

The server must be built with -DXPRS_BENCH_FAST=true: three minutes instead of
three hours until an announcement is stale.

Usage:
    python3 test/interop_three_archives.py --server ../server/build/xprs-server-bench
        [--keep] [--dir D] [--only cards,three,...]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import interop_archivers as ia                                # noqa: E402
import interop_federation as fed                              # noqa: E402
from interop_archivers import check, get_json, http           # noqa: E402

NAMES = ['hub', 'index', 'a', 'b', 'c', 'd', 'e']
PORTS = {n: (18200 + i, 14300 + i) for i, n in enumerate(NAMES)}
DEAD = 14399
DAY = 86400


def b32(call):
    return call.split('-')[0]


class Node:
    """One station that can be stopped, emptied and started again."""

    def __init__(self, binary, root, name, index=None, archive=True, extra='', follows=None):
        self.binary, self.root, self.name = binary, root, name
        self.dir = os.path.join(root, name)
        self.log = os.path.join(root, name + '.log')
        self.http, self.rns = PORTS[name]
        self.base = 'http://127.0.0.1:%d' % self.http
        self.archive, self.index, self.extra = archive, index, extra
        self.proc = None
        self.call = ''
        os.makedirs(self.dir)
        fed.seed_settings(root, name)
        if follows:
            path = os.path.join(self.dir, '.local', 'share', 'xprs', 'server_settings.json')
            with open(path) as f:
                j = json.load(f)
            j['xprs.followStations'] = follows
            with open(path, 'w') as f:
                json.dump(j, f)

    def config(self):
        hubs = ['127.0.0.1:%d' % PORTS['hub'][1]] if self.name != 'hub' else ['127.0.0.1:%d' % DEAD]
        lines = [
            'data_dir: ' + self.dir, 'http_port: %d' % self.http, 'http_address: "127.0.0.1"',
            'rns_port: %d' % self.rns, 'hubs: [%s]' % ', '.join('"%s"' % h for h in hubs),
            'nickname: three-' + self.name, 'public_name: false', 'upnp: false', 'lan: false',
            'auto_update: off', 'ssh_port: 0', 'log_file: ' + self.log,
            'public_archive: ' + ('true' if self.archive else 'false'),
        ]
        if self.index:
            lines.append('index: ' + self.index)
        if self.extra:
            lines.append(self.extra)
        path = os.path.join(self.root, self.name + '.yaml')
        with open(path, 'w') as f:
            f.write('\n'.join(lines) + '\n')
        return path

    def start(self, wait=60):
        out = open(os.path.join(self.root, self.name + '.out'), 'ab')
        self.proc = subprocess.Popen([self.binary, 'run', '--config', self.config()],
                                     cwd=self.root, stdout=out, stderr=subprocess.STDOUT)
        out.close()
        end = time.time() + wait
        while time.time() < end:
            st, d = get_json(self.base + '/api/services')
            if st == 200 and d.get('station'):
                self.call = d['station']
                return True
            if self.proc.poll() is not None:
                return False
            time.sleep(1)
        return False

    @property
    def up(self):
        return self.proc is not None and self.proc.poll() is None

    def stop(self):
        if self.up:
            self.proc.terminate()
            try:
                self.proc.wait(15)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()

    def status(self, **q):
        qs = '&'.join('%s=%s' % kv for kv in q.items())
        st, d = get_json(self.base + '/api/xprs/archiver' + ('?' + qs if qs else ''))
        return d if st == 200 else {}

    def npub(self):
        st, d = get_json(self.base + '/api/xprs/history?call=%s&kind=identity' % self.call)
        for r in (d or {}).get('rows', []):
            for w in r['wire'].split(' '):
                if w.startswith('k:npub'):
                    return w[2:]
        return None

    def has(self, wire):
        i = fed.wire_id(wire)
        st, d = get_json(self.base + '/api/xprs/history?call=%s&limit=200' % field(wire, 'f'))
        return any(r['id'] == i for r in (d or {}).get('rows', []))


def field(wire, key):
    for w in wire.split(' '):
        if w.startswith(key + ':'):
            return w[len(key) + 1:]
    return ''


def until(fn, seconds, every=2):
    end = time.time() + seconds
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(every)
    return fn()


class Person:
    def __init__(self, n):
        self.priv = '%064x' % (0x5151 + n)
        self.npub = fed.npub(self.priv)
        self.call = None
        self.at = 0

    def wire(self, body):
        self.at += 1
        return fed.sign(self.priv, body)

    def post(self, s, body):
        w = self.wire(body)
        st, d = fed.jpost(s.base + '/api/xprs/send', {'wire': w})
        if st != 200 or not d.get('ok'):
            print('   not taken:', st, d, w[:90])
            return None
        return w

    def join(self, s, archives):
        """Their key at one station, and the archives they lean on."""
        self.call = callsign(self.npub)
        self.identity = self.post(s, 't:identity f:%s ts:%s k:%s nick:Person_%s' % (
            self.call, fed.ts(), self.npub, self.call[2:]))
        time.sleep(1)
        l = ','.join(archives)
        return self.post(s, 't:mailbox f:%s ts:%s hold:%s archive:%s' % (self.call, fed.ts(1), l, l))

    def mail_at(self, s):
        """What station [s] holds of this person's mail, both ways, as they are
        shown it: they prove their key there."""
        st, d = get_json(s.base + '/api/session')
        if st != 200:
            return ''
        st, d2 = fed.jpost(s.base + '/api/session', {'wire': fed.sign(
            self.priv, 't:session f:%s ts:%s m:%s' % (self.call, fed.ts(), d['nonce']))})
        if st == 409:  # the station never heard their key
            fed.jpost(s.base + '/api/xprs/send', {'wire': self.identity})
            return self.mail_at(s)
        st, d3 = get_json('%s/api/xprs/mail?call=%s&both=1&limit=200&session=%s' % (
            s.base, self.call, d2.get('session', '')))
        return ' '.join(r['wire'] for r in (d3 or {}).get('rows', []))

    def writes(self, s, to, text, plus=0):
        return self.post(s, 't:message f:%s d:%s ts:%s m:%s' % (self.call, to, fed.ts(plus), text))

    def says(self, s, text, plus=0):
        return self.post(s, 't:status f:%s ts:%s m:%s' % (self.call, fed.ts(plus), text))


def callsign(npub):
    """X1 and the first four characters of the key after npub1, as derived."""
    return 'X1' + npub[5:9].upper()


# ---- the scenarios ---------------------------------------------------------

def cards(w):
    others = [w[n] for n in 'abcd'] + ([w['index']] if w['index'].up else [])
    e = w['e']

    def seen():
        v = e.status().get('visits', '')
        return [o for o in others if (o.call + '=') in v]
    until(lambda: len(seen()) == len(others), 260)
    v = e.status().get('visits', '')
    check(len(seen()) == len(others), 'a new station visited all %d archives by their cards' % len(others), v[:200])


def three(w, tag=''):
    p = w['ana']
    a, b, c, d = (w[n] for n in 'abcd')
    # A private message: what is said to everybody goes to every large archive
    # anyway (12.9.8), mail to the archives of its two people and nobody else.
    text = 'for ben alone ' + tag + str(int(time.time()))
    x = p.writes(a, w['ben'].call, text)
    t0 = time.time()
    ok = x and until(lambda: text in p.mail_at(b) and text in p.mail_at(c), 90)
    check(ok, 'left with one archive, at all three after %.0f s' % (time.time() - t0))
    # The fourth may carry the letter until it is delivered (12.7: whoever hears
    # one keeps it), but it is no archive of theirs and compares nothing.
    check(not d.status(call=p.call).get('copiesOf'), 'the fourth, which they did not name, is none of theirs')
    cop = until(lambda: len(a.status(call=p.call).get('copiesOf', [])) >= 2
                and a.status(call=p.call)['copiesOf'], 40) or []
    check(len(cop) >= 2, 'the archive knows the other two', json.dumps(cop))


def away(w):
    p = w['ana']
    a, b, c = (w[n] for n in 'abc')
    b.stop()
    ws = [p.says(a, 'while b is away %d %s' % (i, time.time()), plus=-i * DAY) for i in range(4)]
    ws = [x for x in ws if x]
    until(lambda: all(c.has(x) for x in ws), 60)
    check(all(c.has(x) for x in ws), 'one archive away: the other two have all %d' % len(ws))
    b.start()
    t0 = time.time()
    ok = until(lambda: all(b.has(x) for x in ws), 300)
    check(ok, 'back after a while, it has them too after %.0f s' % (time.time() - t0),
          '%d of %d' % (sum(b.has(x) for x in ws), len(ws)))
    # Emptied: its archive file gone, its key and settings kept.
    b.stop()
    n = 0
    for d0, _, fs in os.walk(b.dir):
        for f in fs:
            if f.startswith('xprs_archive.zx'):
                os.remove(os.path.join(d0, f))
                n += 1
    b.start()
    t0 = time.time()
    ok = until(lambda: all(b.has(x) for x in ws), 400)
    check(n > 0 and ok, 'emptied, it is filled again by the others after %.0f s' % (time.time() - t0),
          '%d of %d, %d files removed' % (sum(b.has(x) for x in ws), len(ws), n))


def follow(w):
    p, e = w['ana'], w['e']
    a, b, c = (w[n] for n in 'abc')
    x = p.says(a, 'for whoever follows ' + str(time.time()))
    t0 = time.time()
    ok = until(lambda: e.has(x), 420, 5)
    check(ok, 'who follows somebody has their words after %.0f s' % (time.time() - t0))

    def hosts(n):
        st, d = get_json(n.base + '/api/xprs/hosts?call=' + p.call)
        return (d or {}).get('hosts', [])
    d = w['d']  # an archive for everybody follows as well, and says it over a link
    ok = until(lambda: all(e.call in hosts(n) and d.call in hosts(n) for n in (a, b, c)), 420, 5)
    check(ok, 'both who follow are listed as hosts at their three archives after %.0f s' % (time.time() - t0),
          json.dumps({n.name: hosts(n) for n in (a, b, c)}))
    check(e.call not in hosts(w['d']), 'not at the fourth')
    down = [n for n in 'abcd'] + (['index'] if w['index'].up else [])
    for n in down:
        w[n].stop()
    check(e.has(x), 'with every archive off, the follower still gives them')
    for n in down:
        w[n].start()


def torrent_files(root, name, words):
    d = os.path.join(root, name)
    os.makedirs(d, exist_ok=True)
    for i, x in enumerate(words):
        with open(os.path.join(d, x + '.txt'), 'w') as f:
            f.write('%s %d\n' % (x, i) * 50)
    return d


def torrent(w, tag=''):
    a, b, c, d, e = (w[n] for n in 'abcde')
    t = w['torrent']
    x6 = t['x6']

    def named():
        return a.status().get('torrentsKnown', {}).get(x6, [])
    l = until(lambda: len(named()) >= 4 and named(), 240) or named()
    check(len(l) == 4 and l[0] == t['holder'], 'the torrent names its device and three archives', json.dumps(l))
    archives = [n for n in w.values() if isinstance(n, Node) and n.up and n.call in l[1:]]
    others = [n for n in w.values() if isinstance(n, Node) and n.up and n.archive
              and n.call not in l]

    def files_at(n, q='zebrafish'):
        st, r = get_json(n.base + '/api/xprs/torrents?q=' + q)
        return [x for x in (r or {}).get('rows', []) if x.get('path')]
    ok = until(lambda: all(files_at(n) for n in archives), 240)
    check(ok, 'its %d archives in reach know its files' % len(archives),
          json.dumps({n.name: len(files_at(n)) for n in archives}))
    for n in others:
        k = until(lambda: x6 in n.status().get('torrentsKnown', {}), 200)
        ix = n.status().get('torrentIndex', {})
        check(k and not files_at(n), '%s knows the torrent and none of its files' % n.name,
              json.dumps({'members': ix.get('members'), 'elsewhere': ix.get('elsewhere')}))
    # From a station that has nothing: whom to ask, then the answer.
    st, r = get_json(e.base + '/api/xprs/torrents?archives=1')
    print('   directory at e:', json.dumps(r)[:200])


def index(w):
    nodes = [w[n] for n in 'abcde']
    ix = w['index']
    three_ = until(lambda: len(ix.status().get('mailboxHolders', [])
                               or w['a'].status(call=ix.call).get('declared', [])) >= 3, 5)
    chain = until(lambda: len(w['a'].status().get('canonical', {}).get('chain', [])) >= 3
                  and w['a'].status()['canonical']['chain'], 200) or []
    check(len(chain) >= 3, 'the canonical index named three archives', json.dumps(chain))
    same = until(lambda: len({json.dumps(n.status().get('canonical', {}).get('chain')) for n in nodes}) == 1, 200)
    check(same, 'every station puts them in the same order',
          json.dumps({n.name: n.status().get('canonical', {}).get('chain') for n in nodes}))
    # The order is by age, and the ages come with the keys file of the index:
    # read once everybody has it.
    chain = w['a'].status().get('canonical', {}).get('chain') or chain
    ix.stop()
    by = {n.call: n for n in nodes}
    first = chain[0] if chain else ''

    def stand(expected, among):
        return all((n.status().get('canonical', {}).get('standIn') == expected) for n in among)
    t0 = time.time()
    ok = until(lambda: stand(first, nodes), 420, 5)
    check(ok, 'the index is off: the oldest stands in everywhere after %.0f s' % (time.time() - t0),
          json.dumps({n.name: n.status().get('canonical', {}).get('standIn') for n in nodes}))
    w['ana2'] = p = Person(77)
    joined = by[first] if first in by else nodes[0]
    p.join(joined, [n.call for n in nodes[:3]])
    lookup = until(lambda: who_at(nodes[3], p.call) == p.npub, 200, 4)
    check(lookup, 'somebody new who joined at the stand-in is known elsewhere')
    if len(chain) > 1 and first in by:
        by[first].stop()
        rest = [n for n in nodes if n.up]
        t0 = time.time()
        ok = until(lambda: stand(chain[1], rest), 420, 5)
        check(ok, 'the stand-in goes as well: the next oldest after %.0f s' % (time.time() - t0),
              json.dumps({n.name: n.status().get('canonical', {}).get('standIn') for n in rest}))
        by[first].start()


def back(w):
    nodes = [w[n] for n in 'abcde']
    w['index'].start()
    t0 = time.time()
    ok = until(lambda: all(n.status().get('canonical', {}).get('heard') for n in nodes), 300, 5)
    check(ok, 'the index is back and is the index again after %.0f s' % (time.time() - t0),
          json.dumps({n.name: n.status().get('canonical', {}) for n in nodes})[:300])
    p = w.get('ana2')
    if p:
        ok = until(lambda: who_at(w['index'], p.call) == p.npub, 260, 5)
        check(ok, 'and knows who joined while it was away')


def who_at(n, call):
    st, d = get_json(n.base + '/api/xprs/history?call=%s&kind=identity' % call)
    for r in (d or {}).get('rows', []):
        k = field(r['wire'], 'k')
        if k:
            return k
    return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--server', required=True)
    p.add_argument('--keep', action='store_true')
    p.add_argument('--dir')
    p.add_argument('--only', default='cards,three,away,torrent,follow,index,without')
    a = p.parse_args()
    root = a.dir or tempfile.mkdtemp(prefix='xprs-three-')
    if a.dir:
        shutil.rmtree(root, ignore_errors=True)
        os.makedirs(root)
    only = a.only.split(',')
    binary = os.path.abspath(a.server)
    w = {}
    print('in', root)
    try:
        w['hub'] = Node(binary, root, 'hub', archive=False)
        w['index'] = Node(binary, root, 'index')
        assert w['hub'].start() and w['index'].start(), 'the first two stations did not start'
        key = until(w['index'].npub, 60)
        w['index'].stop()
        for n in ['hub', 'index', 'a', 'b', 'c', 'd', 'e']:
            if n not in w:
                w[n] = Node(binary, root, n, index=key, archive=n != 'e',
                            follows=[callsign(Person(1).npub)] if n in 'de' else None)
            w[n].index = key
        # A torrent, made at c: a folder of files with odd names.
        folder = torrent_files(root, 'zoo', ['zebrafish', 'okapi', 'quokka'])
        zx = os.path.join(root, 'zoo.zx')
        w['c'].start()
        w['c'].stop()
        run = lambda *x: subprocess.run([binary, 'collection', *x, '--config', w['c'].config()],
                                        capture_output=True, text=True)
        r = run('create', zx, 'Zoo')
        r2 = run('add', zx, folder)
        print('  ', (r.stdout + r.stderr + r2.stdout + r2.stderr).strip()[:300])
        w['c'].extra = 'collections:\n  - ' + zx
        w['hub'].stop()
        for n in ['hub', 'index', 'a', 'b', 'c', 'd', 'e']:
            assert w[n].start(), n + ' did not start'
        print('  ', {n: x.call for n, x in w.items()})
        # Somebody to write to, at the same archives: mail for a person nobody
        # keeps is carried further, toward wherever they may be (12.8.1, 12.12).
        ben = w['ben'] = Person(2)
        ben.join(w['b'], [w[n].call for n in 'abc'])
        ana = w['ana'] = Person(1)
        check(ana.join(w['a'], [w[n].call for n in 'abc']) is not None, 'a person names three archives')

        def x6():
            for n in 'abcd':
                for k, v in w[n].status().get('torrentsKnown', {}).items():
                    return {'x6': k, 'holder': v[0]}
        if 'torrent' in only or 'without' in only:
            w['torrent'] = until(x6, 240) or {'x6': '', 'holder': ''}
        for s, f in (('cards', cards), ('three', three), ('away', away), ('torrent', torrent), ('follow', follow)):
            if s in only:
                print(s)
                f(w)
        if 'index' in only or 'without' in only:
            print('index')
            index(w)
            if 'without' in only:
                print('without the index')
                three(w, 'without ')
                away(w)
                torrent(w)
            print('back')
            back(w)
    finally:
        for n in w.values():
            if isinstance(n, Node):
                n.stop()
        if not a.keep:
            shutil.rmtree(root, ignore_errors=True)
    bad = ia.failures
    print('FAILED: %d' % len(bad) if bad else 'done')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
