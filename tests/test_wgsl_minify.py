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
        } fn state() { helper(); }'''
        out = m.minify(source)
        self.assertEqual(out, m.minify(source))
        self.assertIn('@must_use', out)
        for literal in ('1.e-3', '0x1Fu', '2.f', '0x1.fp+2'):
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
                         'ScSpritePixel', 'sc', 'time', 'position', 'x', 'clamp', 'vec4f'} <= ids)
        self.assertNotIn('Plugin', ids)
        self.assertNotIn('custom_field', ids)
        self.assertNotIn('custom_value', ids)

    def test_comparison_does_not_protect_local(self):
        out = m.minify('fn helper(long_counter: f32) -> bool { return long_counter < 2.0; } fn state(){helper(0.);}')
        self.assertNotIn('long_counter', out)
        self.assertIn('<2.', out)

    def test_member_names_cannot_become_swizzles(self):
        fields = ','.join(f'field_{i}: f32' for i in range(100))
        source = 'struct Record {' + fields + '} fn helper() { var record: Record;'
        source += ''.join(f'record.field_{i}=1.;' for i in range(100)) + '}'
        self.assertNotRegex(m.minify(source + 'fn state(){helper();}'), r'\.[xyzwrgba]{2,4}=')

    def test_short_names_never_grow(self):
        source = 'fn state(){let a=1.;let b=a;let aa=b;let long_name=aa;}'
        renames = {}
        m.minify(source, renames=renames)
        self.assertTrue(all(len(new) < len(old) for old, new in renames.items()))
        self.assertNotIn('a', renames)
        self.assertNotIn('b', renames)

    def test_entry_points_and_bindings(self):
        source = '@group(0) @binding(0) var<uniform> host_buffer: vec4f;'
        source += '@compute @workgroup_size(1) fn custom_entry(){let v=host_buffer;}'
        out = m.minify(source)
        self.assertIn('host_buffer', out)
        self.assertIn('custom_entry', out)

    def test_unused_declarations(self):
        source = 'const unused=2; fn leaf(){let x=1;} fn dead(){leaf();} fn state(){}'
        self.assertEqual(m.live_tokens(m.lex(source)), m.lex('fn state(){}'))
        source = '@compute @workgroup_size(1) fn main(){} const used=1; fn state(){let x=used;}'
        self.assertEqual(m.live_tokens(m.lex(source)), m.lex(source))
        source = 'const used=1; fn state(){let used=2;}'
        self.assertEqual(m.live_tokens(m.lex(source)), m.lex(source))

    def test_decimal_forms_preserve_type(self):
        source = '0.5 1.0 0.0 2.00f 0.50h 1.0e-3 10u 0x1.fp+2'
        self.assertEqual(m.canonical(m.lex(source)),
                         m.lex('.5 1. 0. 2.f .50h 1.e-3 10u 0x1.fp+2'))

    def test_vector_aliases(self):
        for scalar, suffix in [('f32', 'f'), ('i32', 'i'), ('u32', 'u'), ('f16', 'h')]:
            for width in (2, 3, 4):
                source = f'vec{width}<{scalar}>(0)'
                self.assertEqual(m.canonical(m.lex(source)), m.lex(f'vec{width}{suffix}(0)'))
        source = 'array<vec2<f32>,2> mat2x2<f32>'
        self.assertEqual(m.canonical(m.lex(source)), m.lex('array<vec2f,2> mat2x2<f32>'))

    def test_shadowed_vector_alias(self):
        source = 'alias vec2f = vec3<f32>; fn state(){let v=vec2<f32>(0.);}'
        self.assertEqual(m.canonical(m.lex(source)),
                         m.lex('alias vec2f=vec3f; fn state(){let v=vec2<f32>(0.);}'))

    def test_condition_parentheses(self):
        source = 'if ((a+b)*c) {} while (a(b)) {} switch (i) {} return (a+b);'
        self.assertEqual(m.canonical(m.lex(source)),
                         m.lex('if (a+b)*c {} while a(b) {} switch i {} return a+b;'))
        source = 'if (a+b)*c {} fn state(a:f32) {}'
        self.assertEqual(m.canonical(m.lex(source)), m.lex(source))

    def test_packaged_source_equivalence_and_headroom(self):
        import subprocess
        root = Path(__file__).resolve().parents[1]
        layout = subprocess.check_output(
            [sys.executable, str(root / 'src/make-placeholder-atlas.py'), '--wgsl'], text=True)
        shared = ['chonk-bounds', 'coat', 'cat-space']
        animated = ['cat-act', 'cat-ride', 'cat-hole', 'cat-climb', 'cat-idle',
                    'cat-tree', 'cat-yarn', 'pointer-cat']
        for files in (shared + animated, shared + ['cat-still']):
            source = layout + ''.join((root / 'src' / (name + '.wgsl')).read_text() for name in files)
            renames = {}
            out = m.minify(source, renames=renames)
            inverse = {v: k for k, v in renames.items()}
            restored = [(k, inverse.get(v, v) if k == 'id' else v) for k, v in m.lex(out)]
            self.assertEqual(restored, m.canonical(m.lex(source)))
            # The size gate's limit (scripts/shader-size.py), 4 KiB below the host's 64 KiB.
            self.assertLessEqual(len(out.encode()), 60 * 1024)

    def test_reject_unterminated_comment(self):
        with self.assertRaises(ValueError):
            m.lex('/*')


if __name__ == '__main__':
    unittest.main()
