#!/usr/bin/env python3
"""Lexer, namespace preservation, deterministic output, and packaging regressions."""
from collections import Counter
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
        self.assertTrue(all(len(new) <= len(old) for old, new in renames['names']))
        self.assertIn(('a', 'a'), renames['names'])
        self.assertIn(('b', 'b'), renames['names'])
        self.assertEqual([len(new) for old, new in renames['names'] if old == 'long_name'], [1])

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
            # Undo every rename, one declaration at a time, then compare the token streams.
            tokens = m.lex(out)
            names, meaning = m.resolve(tokens)
            self.assertEqual([new for _, new in renames['names']], [n.name for n in names])
            fields = {v: k for k, v in renames['fields'].items()}
            self.assertEqual(len(fields), len(renames['fields']))
            restored = [(k, renames['names'][w.order][0] if isinstance(w, m.Name) else
                         fields.get(v, v) if w == 'field' else v) for (k, v), w in zip(tokens, meaning)]
            packed = m.trailing_zeros(m.zero_vectors(m.canonical(m.lex(source))))
            self.assertEqual(restored, m.alias_vectors(m.inline_constants(packed)))
            self.assertEqual(m.inline_constants(m.expand_aliases(restored), always=True),
                             m.inline_constants(packed, always=True))
            # The host counts each call of a plugin function and each turn of a loop: none may come or go.
            count = lambda ts: Counter(w.name if isinstance(w, m.Name) else v for i, ((k, v), w) in
                                       enumerate(zip(ts, m.resolve(ts)[1])) if v in ('for', 'while', 'loop') or
                                       (isinstance(w, m.Name) and ts[i+1][1] == '(' and ts[w.uses[0]-1][1] == 'fn'))
            self.assertEqual(count(restored), count(packed))
            # The size gate's limit (scripts/shader-size.py), 4 KiB below the host's 64 KiB.
            self.assertLessEqual(len(out.encode()), 60 * 1024)

    def bindings(self, source):
        """What each identifier means, apart from its spelling."""
        return [w.order if isinstance(w, m.Name) else w for w in m.resolve(m.lex(source))[1]]

    def test_scopes(self):
        source = '''const depth = 1.; fn helper(depth: f32) -> f32 { return depth; }
        fn state() { let first = depth; { let depth = depth + 1.; let second = depth; }
          for (var depth = 0; depth < 2; depth++) { let third = depth; } let fourth = depth; }'''
        names, meaning = m.resolve(m.lex(source))
        uses = {n.order: len(n.uses) for n in names if n.name == 'depth'}
        # The constant: its declaration, `first`, the inner initializer, and `fourth`.
        self.assertEqual(sorted(uses.values()), [2, 2, 4, 4])
        self.assertEqual(uses[0], 4)
        with self.assertRaises(ValueError):
            m.resolve(m.lex('const a=1; fn a(){}'))

    def test_letters_are_shared_between_functions(self):
        source = '''fn one(first_value: f32) -> f32 { let result_value = first_value; return result_value; }
        fn two(other_value: f32) -> f32 { let different_value = other_value; return different_value; }
        fn state() { let total_value = one(1.) + two(2.); }'''
        renames = {}
        out = m.minify(source, renames=renames)
        new = dict(renames['names'])
        self.assertEqual({new['first_value'], new['result_value']}, {new['other_value'], new['different_value']})
        self.assertEqual(self.bindings(source), self.bindings(out))

    def test_no_name_hides_another_that_is_used(self):
        # More names than letters, every one of them in use where the others count.
        for count in (3, 30, 60, 130):
            source = ''.join(f'const outer_{i} = array<f32,1>({i}.);' for i in range(count))
            source += 'fn helper(value: f32) -> f32 { return value; } fn state() {'
            source += ''.join(f'let inner_{i} = outer_{i}[0];' for i in range(count))
            source += '{' + ''.join(f'let deep_{i} = helper(inner_{i} + outer_{i}[0]);' for i in range(count)) + '}}'
            out = m.minify(source)
            self.assertEqual(self.bindings(m.emit(m.canonical(m.lex(source)))), self.bindings(out))

    def test_structure_sees_a_captured_name(self):
        right = m.lex('const a=array<f32,1>(1.);fn state(){let b=2.;let c=a[0]+b;}')
        wrong = m.lex('const a=array<f32,1>(1.);fn state(){let a=2.;let c=a[0]+a;}')
        self.assertNotEqual(m.structure(right), m.structure(wrong))

    def test_fields_and_names_are_apart(self):
        source = '''struct Record { first_field: f32, show: bool, a: f32, }
        fn helper(first_field: f32) -> Record { return Record(first_field, true, 1.); }
        fn state() { let record = helper(1.); let sum = record.first_field + record.a + sc.unknown_host_field; }'''
        renames = {}
        out = m.minify(source, renames=renames)
        self.assertEqual(list(renames['fields']), ['first_field'])
        for kept in ('.a', '.unknown_host_field', 'show:bool'):
            self.assertIn(kept, out)
        self.assertEqual(self.bindings(source), self.bindings(out))

    def test_host_spellings_are_never_given_away(self):
        source = 'fn helper(value: f32) -> f32 { return a(value) + b.x; } fn state() { helper(1.); }'
        names = m.resolve(m.lex(m.minify(source)))[0]
        self.assertFalse({n.name for n in names} & ({'a', 'b'} | m.WORDS))

    def test_zero_vectors(self):
        for source, out in [('vec4f(0.)', 'vec4f()'), ('vec2i(0)', 'vec2i()'), ('vec3u(0u)', 'vec3u()'),
                            ('vec4f(1.)', 'vec4f(1.)'), ('vec2f(0.,0.)', 'vec2f(0.,0.)'), ('f32(0.)', 'f32(0.)'),
                            ('vec2f(-0.)', 'vec2f(-0.)')]:
            self.assertEqual(m.zero_vectors(m.lex(source)), m.lex(out))
        source = 'fn vec2f(value:f32){} fn state(){vec2f(0.);}'
        self.assertEqual(m.zero_vectors(m.lex(source)), m.lex(source))

    def test_trailing_zeros(self):
        self.assertEqual(m.trailing_zeros(m.lex('31.8180 .20 .50h 1.20e-3 100. 10 0x1.10p+2 .05')),
                         m.lex('31.818 .2 .5h 1.2e-3 100. 10 0x1.10p+2 .05'))

    def test_constants_in_place(self):
        def check(source, out, **how):
            self.assertEqual(m.emit(m.inline_constants(m.lex(source), **how)), m.emit(m.lex(out)))
        # Untyped scalars stay untyped, and an expression keeps its grouping.
        check('const speed=2.5;fn state(){let x=speed;}', 'fn state(){let x=2.5;}')
        check('const part=8./15.;fn state(){let x=2./part;let y=clamp(part,0.,1.);}',
              'fn state(){let x=2./(8./15.);let y=clamp(8./15.,0.,1.);}', always=True)
        # Two minus signs stay two operators.
        check('const back=-1.5;fn state(){let x=1.-back;}', 'fn state(){let x=1.- -1.5;}')
        self.assertIn('1.- -1.5', m.minify('const back=-1.5;fn state(){let x=1.-back;}'))
        # A vector's member is an f32, not an untyped number.
        check('const cell=vec3f(16.,.5,42.);fn state(){let x=cell.x;let y=cell.g;}',
              'fn state(){let x=16f;let y=.5f;}')
        check('const cell=vec3f(16.,8.,42.);fn state(){let x=cell;}', 'fn state(){let x=vec3f(16.,8.,42.);}')
        # A constant made of another one, and a local that hides the name.
        check('const one=2.;const two=one*3.;fn state(){let x=two;}', 'fn state(){let x=(2.*3.);}', always=True)
        check('const one=2.;fn state(){let x=one;let one=3.;let y=one;}', 'fn state(){let x=2.;let one=3.;let y=one;}')
        # Left alone: a declared type, a table, a swizzle, a value that's longer than its name, and the host's names.
        for source in ('const one:f32=2.;fn state(){let x=one;}',
                       'const list=array<f32,2>(1.,2.);fn state(){let x=list[1];}',
                       'const long=3.14159265;fn state(){let x=long+long+long;}',
                       'const sc_one=2.;fn state(){let x=sc_one;}'):
            check(source, source)
        check('const cell=vec3f(1.,2.,3.);fn state(){let x=cell.xy;}', 'fn state(){let x=vec3f(1.,2.,3.).xy;}')

    def test_vector_type_aliases(self):
        source = 'fn state(){' + ''.join(f'let v{i}=vec4f({i}.);' for i in range(20)) + 'let w=vec2f(1.);}'
        tokens = m.lex(source)
        short = m.alias_vectors(tokens)
        self.assertEqual(m.emit(short[:5]), 'alias alias_vec4f=vec4f;')
        self.assertEqual(sum(v == 'vec4f' for _, v in short), 1)
        self.assertEqual(sum(v == 'vec2f' for _, v in short), 1)
        self.assertEqual(m.expand_aliases(short), tokens)
        # Too few to pay for the declaration.
        self.assertEqual(m.alias_vectors(m.lex('fn state(){let v=vec4f(1.);}')), m.lex('fn state(){let v=vec4f(1.);}'))

    def test_reject_unterminated_comment(self):
        with self.assertRaises(ValueError):
            m.lex('/*')


if __name__ == '__main__':
    unittest.main()
