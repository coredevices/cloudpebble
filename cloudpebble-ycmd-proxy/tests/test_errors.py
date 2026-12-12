import os
import shutil
import tempfile
import unittest
from types import SimpleNamespace

from filesync import FileSync
from ycm_helpers import get_errors


class FakeYCM(object):
    def __init__(self, diagnostics):
        self.diagnostics = diagnostics

    def parse(self, filepath, line, ch):
        return self.diagnostics


def diag(filepath, line, text):
    return {'kind': 'ERROR', 'text': text, 'location': {'filepath': filepath, 'line_num': line, 'column_num': 10}}


class TestGetErrors(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.fs = FileSync(self.root)
        self.fs.create_file('src/c/main.c', '#include <pebble.h>\n')
        self.main = os.path.join(self.root, 'src', 'c', 'main.c')

    def tearDown(self):
        shutil.rmtree(self.root)

    def errors(self, per_platform):
        ycms = SimpleNamespace(filesync=self.fs, ycms={p: FakeYCM(d) for p, d in per_platform.items()})
        return get_errors(ycms, {'file': 'src/c/main.c', 'line': 0, 'ch': 0})['errors']

    def test_header_error_pinned_to_line_1_with_header_name(self):
        errors = self.errors({'gabbro': [diag('/sdk/pebble/gabbro/include/xsffi.h', 4, "'stdlib.h' file not found")]})
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]['location']['line_num'], 1)
        self.assertEqual(errors[0]['text'], "xsffi.h:4: 'stdlib.h' file not found")

    def test_same_header_error_merges_across_platforms(self):
        errors = self.errors({p: [diag('/sdk/pebble/%s/include/pebble.h' % p, 16, "'locale.h' file not found")]
                              for p in ('basalt', 'flint')})
        self.assertEqual([e['platforms'] for e in errors], [['flint', 'basalt']])

    def test_error_in_open_file_keeps_its_line(self):
        errors = self.errors({'basalt': [diag(self.main, 7, "use of undeclared identifier 'x'")]})
        self.assertEqual(errors[0]['location']['line_num'], 7)
        self.assertEqual(errors[0]['text'], "use of undeclared identifier 'x'")


if __name__ == '__main__':
    unittest.main()
