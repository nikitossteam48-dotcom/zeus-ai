import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree
import lead_io as io
from zeus import build


class Reports(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name) / 'reports'
        self.demo = Path(__file__).parent / 'examples/demo.csv'

    def test_summary(self):
        self.assertEqual(build(self.demo, self.out), {'exported': 2, 'review': 1})

    def test_opt_out(self):
        build(self.demo, self.out)
        md = (self.out / 'report.md').read_text(encoding='utf8')
        self.assertNotIn('Sample Studio', md.split('## В работе')[0])
        self.assertIn('Do not contact', md)
        self.assertNotIn('Test Works', md)

    def test_workbook(self):
        build(self.demo, self.out)
        with ZipFile(self.out / 'report.xlsx') as z:
            self.assertIsNone(z.testzip())
            for name in z.namelist():
                root = ElementTree.fromstring(z.read(name))
                self.assertEqual(root.findall('.//{%s}f' % io.NS), [])

    def test_no_overwrite(self):
        self.out.mkdir()
        with self.assertRaises(FileExistsError):
            build(self.demo, self.out)

    def test_invalid_archive(self):
        self.assertTrue(io.preview_import(b'bad', 'x.xlsx')['issues'])

    def test_manual_sheet_selection(self):
        data = io.export_xlsx([dict(name='Demo')], [])
        self.assertTrue(io.preview_import(data, 'x.xlsx')['issues'])
        preview = io.preview_import(data, 'x.xlsx', sheet='Клиенты')
        self.assertEqual(preview['rows'][0]['name'], 'Demo')

    def test_russian_tsv(self):
        data = 'Компания\tГород\nПример\tГородок\n'.encode()
        row = io.preview_import(data, 'x.tsv')['rows'][0]
        self.assertEqual(row['city'], 'Городок')

    def test_markdown(self):
        self.assertNotIn('[[', io._mdcell('![[file]]'))

    def test_unsupported_format(self):
        self.assertTrue(io.preview_import(b'abc', 'test.xlsm')['issues'])
