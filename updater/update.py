"""Fetch the latest BF6 Weapon Analyzer data, rebuild the site's list, and refuse it if it looks broken.

    python updater/update.py                       normal run
    python updater/update.py --accept-big-change   allow a large but genuine change, such as a balance overhaul
    python updater/update.py --source FOLDER       read a local copy instead of downloading

Nothing in site/data is touched unless every check passes. Needs Python 3.10+ and no packages.
"""
import argparse
import datetime
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from collections import Counter
from pathlib import Path

SOURCE = 'https://codeload.github.com/raymdl/BF6-Weapon-Analyzer/tar.gz/HEAD'
HERE = Path(__file__).resolve().parent
DATA = HERE.parent / 'site' / 'data'
FILES = ['attachments', 'ammo', 'balance_tables', 'weapons', 'hit_zones', 'ballistics',
         'attachment-tooltips', 'attachment-names']
WANTED = {f'data/{f}.json' for f in FILES} | {'index.html'}
MAX_DOWNLOAD, MAX_FILE = 300_000_000, 30_000_000
SLOTS = {'Muzzle', 'Barrel', 'Underbarrel', 'Laser', 'Light', 'Magazine', 'Ammunition', 'Scope',
         'Ergonomics', 'Optic accessory'}


class Rejected(Exception):
    """The new data failed a check, so the published data stays as it is."""


def download(url=SOURCE, tries=3):
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'bf6-attachments-site'})
            with urllib.request.urlopen(req, timeout=120) as r:
                blob = r.read(MAX_DOWNLOAD + 1)
            if len(blob) > MAX_DOWNLOAD:
                raise Rejected('The download is far larger than expected.')
            return blob
        except OSError as e:
            if n == tries - 1:
                raise Rejected(f'Could not download the source data: {e}')
            time.sleep(10 * (n + 1))


def unpack(blob, dest):
    """Copy out only the files we read, by exact name, so nothing else in the archive reaches the disk."""
    found = set()
    try:
        with tarfile.open(fileobj=io.BytesIO(blob), mode='r:gz') as tar:
            for m in tar:
                rel = m.name.partition('/')[2]
                if rel in WANTED and m.isfile():
                    if m.size > MAX_FILE:
                        raise Rejected(f'{rel} is far larger than expected.')
                    out = Path(dest) / rel
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_bytes(tar.extractfile(m).read())
                    found.add(rel)
    except (tarfile.TarError, EOFError, OSError) as e:
        raise Rejected(f'The download could not be unpacked: {e}')
    if WANTED - {'index.html'} - found:
        raise Rejected(f'The source no longer has: {sorted(WANTED - {"index.html"} - found)}')


def patch_of(folder):
    """Game version named on the source's own page, or None, in which case the site shows no version."""
    p = Path(folder) / 'index.html'
    m = re.search(r'Frosty v(\d+(?:\.\d+){1,4})', p.read_text('utf-8', 'replace')) if p.exists() else None
    return m[1] if m else None


def convert(folder):
    with tempfile.TemporaryDirectory() as t:
        out = Path(t) / 'built.json'
        r = subprocess.run([sys.executable, '-I', str(HERE / 'build.py'), str(folder), str(out)],
                           capture_output=True, text=True, timeout=300)
        if r.returncode:
            raise Rejected('The source data changed shape and could not be read:\n' + r.stderr[-1500:])
        raw = json.loads(out.read_text('utf-8'))
    texts, index, guns = [], {}, []
    for w in raw['weapons']:
        rows = []
        for slot, name, pts, add, sub, info, desc, fitted, req, key in w['rows']:
            row = {'k': key, 's': slot, 'n': name, 'p': pts}
            # Iron sights are what a gun carries when no optic is fitted.
            if fitted or (slot, key) == ('Scope', 'iron'):
                row['f'] = 1
            info = info + ['Only with ' + x[0].lower() + x[1:] for x in req]
            for k, v in (('a', add), ('t', sub), ('i', info), ('q', w['needs'].get(f'{slot}/{key}'))):
                if v:
                    row[k] = v
            if desc:
                row['d'] = index.setdefault(desc, len(texts))
                if row['d'] == len(texts):
                    texts.append(desc)
            rows.append(row)
        guns.append({'id': w['id'], 'name': w['name'], 'cls': w['cls'], 'rails': w['rails'], 'rows': rows})
    return {'guns': guns, 'texts': texts}, raw['problems']


def rows_of(data):
    return [(g, r) for g in data['guns'] for r in g['rows']]


def effects(data):
    """How often each kind of effect appears, with the numbers removed."""
    return Counter(re.sub(r'[\d.]+', '#', re.split(r' [+-]?\d', x)[0])
                   for _, r in rows_of(data) for x in r.get('a', []) + r.get('t', []))


def check(new, problems, old=None, accept_big_change=False):
    """Raise Rejected if the data is unusable, or has lost a suspicious amount since last time."""
    bad = []
    if len(new['guns']) < 40 or len(rows_of(new)) < 2000:
        bad.append(f"Only {len(new['guns'])} guns and {len(rows_of(new))} attachments were found.")
    if len({g['id'] for g in new['guns']}) != len(new['guns']):
        bad.append('Two guns share an id.')
    for g in new['guns']:
        if not re.fullmatch(r'[a-z0-9_-]+', g['id']) or not g['name'] or not g['cls']:
            bad.append(f"Bad gun entry: {g['id']!r}")
        keys = {(r['s'], r['k']) for r in g['rows']}
        if len(keys) != len(g['rows']):
            bad.append(f"{g['name']} lists the same attachment twice.")
        for slot in ('Barrel', 'Magazine', 'Ammunition'):
            if sum(r['s'] == slot and r.get('f', 0) for r in g['rows']) != 1:
                bad.append(f"{g['name']} has no single default {slot.lower()}.")
        for r in g['rows']:
            if r['s'] not in SLOTS or not r['n']:
                bad.append(f"{g['name']}: bad entry {r['s']} {r['k']}")
            if type(r['p']) not in (int, float) or not 0 <= r['p'] <= 100:
                bad.append(f"{g['name']} {r['n']}: point cost {r['p']!r}")
            if re.search(r'\b(nan|inf|None)\b', ' '.join(r.get('a', []) + r.get('t', []))):
                bad.append(f"{g['name']} {r['n']}: an effect has no usable number")
    if len(problems) > 25:
        bad.append(f'{len(problems)} values could not be worked out, for example: {problems[:3]}')
    if old and not accept_big_change:
        lost = {g['name'] for g in old['guns']} - {g['name'] for g in new['guns']}
        if len(lost) > 3:
            bad.append(f'{len(lost)} guns disappeared: {sorted(lost)[:8]}')
        for what, a, b in (('attachments', Counter(r['s'] for _, r in rows_of(old)), Counter(r['s'] for _, r in rows_of(new))),
                           ('effects', effects(old), effects(new))):
            for k, n in a.items():
                if n >= 20 and b[k] < n * .7:
                    bad.append(f'"{k}" {what} fell from {n} to {b[k]}.')
        was = {(g['id'], r['s'], r['k']): r['p'] for g, r in rows_of(old)}
        both = [(was[k], r['p']) for g, r in rows_of(new) if (k := (g['id'], r['s'], r['k'])) in was]
        moved = sum(a != b for a, b in both)
        if both and moved > len(both) * .4:
            bad.append(f'{moved} of {len(both)} point costs changed at once.')
    if bad:
        raise Rejected('\n'.join(bad[:20]))


def load(path):
    return json.loads(path.read_text('utf-8')) if path.exists() else None


def save(path, value, **kw):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, **kw) + '\n', 'utf-8')
    os.replace(tmp, path)


def run(folder, accept_big_change=False, now=None, data_dir=DATA):
    new, problems = convert(folder)
    old, meta = load(data_dir / 'attachments.json'), load(data_dir / 'meta.json') or {}
    check(new, problems, old, accept_big_change)
    now = (now or datetime.datetime.now(datetime.timezone.utc)).strftime('%Y-%m-%dT%H:%M:%SZ')
    changed = new != old
    data_dir.mkdir(parents=True, exist_ok=True)
    if changed:
        save(data_dir / 'attachments.json', new, separators=(',', ':'))
    save(data_dir / 'meta.json', {
        'patch': patch_of(folder), 'changed': now if changed else meta.get('changed', now), 'checked': now,
        'guns': len(new['guns']), 'attachments': len(rows_of(new))}, indent=1)
    return changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--accept-big-change', action='store_true')
    ap.add_argument('--source')
    a = ap.parse_args()
    try:
        with tempfile.TemporaryDirectory() as t:
            if not a.source:
                unpack(download(), t)
            changed = run(a.source or t, a.accept_big_change)
    except Rejected as e:
        print(f'UPDATE REFUSED. The site keeps its last good data.\n{e}', file=sys.stderr)
        return 1
    print('New data published.' if changed else 'Checked. Nothing has changed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
