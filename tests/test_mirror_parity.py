"""Literal tripwire for the reviewed WGSL/CPU mirror, without importing either."""
import ast
from collections import Counter
from decimal import Decimal
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
PAIRS = (
    ('coat', 'coat'), ('chonk_uv', 'chonk_source'),
    ('breed_uv', 'breed_source'), ('art_region', 'art_region'),
    ('body_source', 'body_source_uncached'), ('fur', 'fur_at'),
    ('persian', 'persian'),
)
NUMBER = r'(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?'
WGSL_NUMBER = re.compile(r'(?<![\w.])(' + NUMBER + r')[ufih]?(?![\w.])')


def canonical(value):
    return format(Decimal(str(value)).normalize(), 'f')


def shader_body(source, name):
    start = re.search(r'\bfn\s+' + re.escape(name) + r'\s*\(', source).end()
    start = source.index('{', start)
    depth = 1
    end = start + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start + 1:end - 1]


def shader_literals(source, name):
    source = re.sub(r'/\*.*?\*/|//[^\n]*', '', source, flags=re.S)
    body = shader_body(source, name)
    result = Counter(canonical(m[1]) for m in WGSL_NUMBER.finditer(body))
    # Track operators as well: changing a mask into a shift must also fail.
    for op, value in re.findall(r'(&|>>|<<)\s*(' + NUMBER + r')[uifh]?', body):
        result[op + canonical(value)] += 1
    return result


def python_literals(source, name):
    tree = ast.parse(source)
    function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    result = Counter()
    for node in ast.walk(function):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            result[canonical(node.value)] += 1
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.BitAnd, ast.RShift, ast.LShift)):
            if isinstance(node.right, ast.Constant):
                op = {ast.BitAnd: '&', ast.RShift: '>>', ast.LShift: '<<'}[type(node.op)]
                result[op + canonical(node.right.value)] += 1
        if isinstance(node, ast.AugAssign) and isinstance(node.op, ast.BitAnd):
            result['&' + canonical(node.value.value)] += 1
    return result


# Exact, directional allowances, not ignored values: any new occurrence fails.
# Each row records excess WGSL literals, then excess Python literals.
EXCEPTIONS = {
    # Palette slots and fallback RGB are inline in WGSL; Python reads JSON.
    # Python also expands smoothstep (.5-.4 = .1) and byte conversion/indexing.
    'coat': (
        {'14': 1, '1': 1, '15': 1, '0': 1, '8': 2, '0.9529': 1,
         '0.6275': 1, '0.3216': 1, '0.7608': 1, '0.3725': 1,
         '0.1333': 1, '4': 3, '0.9647': 1, '0.9176': 1, '6': 3,
         '0.5608': 1, '0.8157': 1, '0.4157': 1, '0.949': 1,
         '0.6392': 2, '11': 1, '0.5': 1},
        {'3': 2, '255': 4, '2': 1, '0.1': 1}),
    # WGSL unpacks bounds and uses GROUND*1.5 and approximate pi. Python
    # receives unpacked bounds, uses floor 156 (cap 155), math.pi, **2,
    # and scalar defaults (including four zero bounds and default amount).
    'chonk_uv': (
        {'15': 1, '1': 1, '255': 3, '8': 1, '16': 1, '24': 1,
         '3.14159': 2, '1.5': 1, '&255': 3, '>>8': 1, '>>16': 1, '>>24': 1},
        {'0.3': 1, '0': 4, '155': 1, '2': 1, '156': 3}),
    # Fold anchors are fetched from mask cell 215 in WGSL; Python receives
    # the bytes as a mask-reader attribute. WGSL uses radians per byte,
    # whereas Python uses tau/256. Palette breed IDs become strings.
    'breed_uv': ({'15': 1, '0': 3, '2': 1, '215': 1, '0.5': 2, '0.02454369': 1}, {'3': 1, '256': 2}),
    # Python uses truthiness, byte indices, and exclusive range(-4,5).
    'art_region': ({'0': 1, '4': 2}, {'5': 2, '1': 4}),
    # Palette lookups become amount/breed attributes; truthiness replaces
    # zero tests, and Python spells the invalid vec2(-1) twice per return.
    # Walk breed guards add two palette lookups; CPU getattr defaults add
    # two frame-limit literals. Breed IDs add two WGSL ones.
    'body_source': ({'15': 5, '0': 1}, {'16': 2}),
    # WGSL inlines reserved-cell addressing; Python's fur_field helper does
    # that unpacking outside fur_at. Python indexes G and clamps scalar axes.
    # The explicit WGSL field > 0 balances Python's extra scalar clamp zeros.
    'fur': ({'55': 1, '110': 1, '255': 3, '168300': 2, '4': 3,
             '211': 1, '0.5': 1}, {'1': 3}),
    # WGSL unpacks head bits; Python receives JSON tuples and uses tau/64.
    # CPU bilinear sampling, RGBA byte indices/conversions and explicit
    # ink (74,38,20) replace vector operations, INK, and atlas sampling.
    # CPU spells walking (<24) at each use; WGSL saves it once. CPU
    # clears with bytes(4), and separately indexes/composites each RGBA value.
    'persian': (
        {'16': 1, '8': 1, '63': 1, '0.0981748': 1, '22': 1, '30': 1,
         '&255': 3, '>>8': 1, '>>16': 1, '&63': 1, '>>22': 1, '>>30': 1},
        {'74': 1, '255': 7, '38': 1, '20': 1, '4': 7, '3': 11,
         '24': 2, '2': 1, '1': 10, '64': 2, '128': 1}),
}


class MirrorParityTests(unittest.TestCase):
    def test_extractors(self):
        shader = '// 999\nfn probe() { let a = 15u & 3u; /* 777 */ let b = a>>3u; }'
        cpu = 'def probe():\n "999"\n a = 15 & 3\n return a >> 3\n'
        expected = Counter({'15': 1, '3': 2, '&3': 1, '>>3': 1})
        self.assertEqual(shader_literals(shader, 'probe'), expected)
        self.assertEqual(python_literals(cpu, 'probe'), expected)
        for old, new, literal in [('15u', '127u', '127'), ('>>3u', '>>4u', '>>4')]:
            changed = shader_literals(shader.replace(old, new), 'probe')
            self.assertNotEqual(changed, expected)
            self.assertEqual(changed[literal], 1)

    def test_function_literals(self):
        shader = (ROOT / 'src/coat.wgsl').read_text()
        preview = (ROOT / 'scripts/coat-preview.py').read_text()
        for gpu, cpu in PAIRS:
            with self.subTest(function=f'{gpu}/{cpu}'):
                actual_gpu = shader_literals(shader, gpu)
                actual_cpu = python_literals(preview, cpu)
                extra_gpu, extra_cpu = EXCEPTIONS[gpu]
                expected = Counter(extra_gpu)
                expected.subtract(extra_cpu)
                actual = actual_gpu.copy()
                actual.subtract(actual_cpu)
                for literal in sorted(actual.keys() | expected.keys()):
                    self.assertEqual(actual[literal], expected[literal],
                                     f'{gpu}/{cpu}: literal {literal}: WGSL count '
                                     f'{actual_gpu[literal]}, CPU count {actual_cpu[literal]}; '
                                     f'reviewed WGSL-minus-CPU allowance {expected[literal]}')


if __name__ == '__main__':
    unittest.main()
