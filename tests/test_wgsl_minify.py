"""Token preservation checks for the packaging minifier."""
import importlib.util
from pathlib import Path
import unittest
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('wgsl_minify', ROOT / 'scripts/wgsl-minify.py')
MIN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MIN)


class MinifyTests(unittest.TestCase):
    def check(self, source, expected=None):
        result = MIN.minify(source)
        self.assertEqual(MIN.tokens(source), MIN.tokens(result))
        self.assertEqual(result, MIN.minify(result))
        if expected is not None:
            self.assertEqual(result, expected + '\n')

    def test_whitespace(self):
        self.check('fn main() -> f32 { return 0.5 + 1.0; }',
                   'fn main()->f32{return 0.5+1.0;}')

    def test_comments(self):
        self.check('let/* outer /* nested */ end */x = 1; // last\n', 'let x=1;')
        self.check('a / /* comment */ / b', 'a/ /b')
        self.check('a / /* comment */ * b', 'a/ *b')
        with self.assertRaises(ValueError):
            MIN.minify('/* unfinished')

    def test_operator_boundaries(self):
        for source in ('a - -b', 'a + +b', 'a & & b', 'a < < b',
                       'a > > b', 'a ! = b', 'a / = b', 'a < <= b'):
            self.check(source)

    def test_numeric_boundaries(self):
        for source in ('1 .0', '0 x1', '1 e2', '1 f', '0x1p-2f + .5h',
                       '1.0e-5f - 0xFFu', '0x1.fp+3', '1. + 2u'):
            self.check(source)

    def test_identifiers(self):
        self.check('let alpha = beta + gamma;', 'let alpha=beta+gamma;')
        self.check('let café = 1.0;')

    def test_shipped_shaders(self):
        for path in sorted((ROOT / 'src').glob('*.wgsl')):
            with self.subTest(path=path.name):
                self.check(path.read_text())

    def test_animated_package_budget(self):
        layout = subprocess.check_output(
            ['python3', str(ROOT / 'src/make-placeholder-atlas.py'), '--wgsl'],
            text=True,
        )
        parts = ('cat-space', 'cat-act', 'cat-ride', 'cat-hole', 'cat-climb',
                 'cat-idle', 'cat-tree', 'pointer-cat')
        source = layout + ''.join(
            (ROOT / 'src' / (name + '.wgsl')).read_text() for name in parts
        )
        self.check(source)
        old = '\n'.join(
            stripped for line in source.splitlines()
            if (stripped := re.sub(r'\s*//.*$', '', line).lstrip())
        ) + '\n'
        packaged = MIN.minify(source)
        self.assertGreaterEqual(len(old.encode()) - len(packaged.encode()), 2000)
        self.assertLessEqual(len(packaged.encode()), 61440)


if __name__ == '__main__':
    unittest.main()
