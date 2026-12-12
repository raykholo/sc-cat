#!/usr/bin/env python3
"""Lexer, namespace preservation, deterministic output, and packaging regressions."""
import importlib.util
from pathlib import Path
import unittest
import sys

sys.dont_write_bytecode = True

spec = importlib.util.spec_from_file_location('minifier', Path(__file__).resolve().parents[1] / 'scripts/wgsl-minify.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class MinifierTests(unittest.TestCase):
    def test_literals_comments_attributes(self):
        source = '''/* outer /* nested */ done */
        @must_use fn helper(value: f32) -> f32 {
          let amount = 1.0e-3 + 0x1Fu + 2.0f + 0x1.fp+2;
          return value / /* gap */ * amount; // comment
        }'''
        out = m.minify(source)
        self.assertEqual(out, m.minify(source))
        self.assertIn('@must_use', out)
        for literal in ('1.0e-3', '0x1Fu', '2.0f', '0x1.fp+2'):
            self.assertIn(('number', literal), m.lex(out))
        self.assertIn('/ *', out)

    def test_host_and_builtins(self):
        source = '''struct Plugin { custom_field: f32, }
        fn place(i: u32) -> ScSprite {
          let custom_value = Plugin(1.0);
          return ScSprite(vec4<f32>(clamp(custom_value.custom_field,0.0,1.0)),1u,0u);
        }
        fn overlay(px: ScSpritePixel) -> vec4<f32> { return vec4<f32>(sc.time+px.position.x); }
        fn state() {} fn sprites() {} fn idle_turn() {}'''
        out = m.minify(source)
        ids = {v for k, v in m.lex(out) if k == 'id'}
        self.assertTrue({'place', 'overlay', 'state', 'sprites', 'idle_turn', 'ScSprite',
                         'ScSpritePixel', 'sc', 'time', 'position', 'x', 'clamp', 'vec4'} <= ids)
        self.assertNotIn('Plugin', ids)
        self.assertNotIn('custom_field', ids)
        self.assertNotIn('custom_value', ids)

    def test_comparison_does_not_protect_local(self):
        out = m.minify('fn helper(long_counter: f32) -> bool { return long_counter < 2.0; }')
        self.assertNotIn('long_counter', out)
        self.assertIn('<2.0', out)

    def test_member_names_cannot_become_swizzles(self):
        fields = ','.join(f'field_{i}: f32' for i in range(100))
        source = 'struct Record {' + fields + '} fn helper() { var record: Record;'
        source += ''.join(f'record.field_{i}=1.;' for i in range(100)) + '}'
        self.assertNotRegex(m.minify(source), r'\.[xyzwrgba]{2,4}=')

    def test_reject_unterminated_comment(self):
        with self.assertRaises(ValueError):
            m.lex('/*')


if __name__ == '__main__':
    unittest.main()
