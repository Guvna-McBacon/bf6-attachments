"""Checks that the safety net refuses broken data. Run: python -m unittest discover updater"""
import copy
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

import update

GOOD = json.loads((update.DATA / 'attachments.json').read_text('utf-8'))


class SafetyNet(unittest.TestCase):
    def setUp(self):
        self.new = copy.deepcopy(GOOD)

    def refused(self, text, **kw):
        with self.assertRaisesRegex(update.Rejected, text):
            update.check(self.new, kw.pop('problems', []), GOOD, **kw)

    def test_same_data_passes(self):
        update.check(self.new, [], GOOD)

    def test_normal_patch_passes(self):
        self.new['guns'][0]['rows'][0]['p'] += 5
        self.new['guns'].append({**copy.deepcopy(self.new['guns'][0]), 'id': 'newgun', 'name': 'New gun'})
        update.check(self.new, [], GOOD)

    def test_missing_guns(self):
        del self.new['guns'][:10]
        self.refused('10 guns disappeared')
        update.check(self.new, [], GOOD, accept_big_change=True)

    def test_nearly_empty_is_refused_even_when_accepting(self):
        del self.new['guns'][5:]
        self.refused('Only 5 guns', accept_big_change=True)

    def test_an_effect_vanishing(self):
        for _, r in update.rows_of(self.new):
            r['a'] = [x for x in r.get('a', []) if not x.startswith('Vertical recoil')]
        self.refused('"Vertical recoil" effects fell')

    def test_bad_point_cost(self):
        self.new['guns'][0]['rows'][0]['p'] = None
        self.refused('point cost None')

    def test_many_unknown_values(self):
        self.refused('could not be worked out', problems=['x'] * 26)

    def test_refused_run_leaves_files_alone(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as out:
            (Path(src) / 'data').mkdir()
            for f in update.FILES:
                (Path(src) / 'data' / f'{f}.json').write_text('{}')
            (Path(out) / 'attachments.json').write_text('untouched')
            with self.assertRaisesRegex(update.Rejected, 'changed shape'):
                update.run(src, data_dir=Path(out))
            self.assertEqual((Path(out) / 'attachments.json').read_text(), 'untouched')

    def test_archive_missing_files_or_corrupt(self):
        b = io.BytesIO()
        with tarfile.open(fileobj=b, mode='w:gz') as t:
            i = tarfile.TarInfo('repo/data/weapons.json')
            i.size = 2
            t.addfile(i, io.BytesIO(b'[]'))
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(update.Rejected, 'no longer has'):
                update.unpack(b.getvalue(), d)
            with self.assertRaisesRegex(update.Rejected, 'could not be unpacked'):
                update.unpack(b'not an archive', d)


if __name__ == '__main__':
    unittest.main()
