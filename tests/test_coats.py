"""Shipped coats must fit the schema and the GPU palette without coercion.

This deliberately validates raw JSON: the user-file loader permits unknown
breeds for compatibility, but shipped presets must use supported breed IDs.
Only the standard library is needed (also runnable directly with Python).
"""
import json
import math
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / 'coats/coat.schema.json'
SCHEMA = json.loads(SCHEMA_PATH.read_text())
COATS = sorted(p for p in (ROOT / 'coats').glob('*.json') if p != SCHEMA_PATH)
COLOURS = ('fur', 'stripes', 'belly', 'paws', 'blaze', 'eyes', 'tail_tip', 'ear_inner')


def require(condition, field, message):
    if not condition:
        raise AssertionError(f'{field}: {message}')


def validate(value, schema, field):
    """Implement the subset of JSON Schema used by coat.schema.json."""
    supported = {'$schema', 'type', 'properties', 'additionalProperties',
                 'required', 'items', 'minItems', 'maxItems', 'minLength',
                 'maxLength', 'minimum', 'maximum', 'pattern', 'enum',
                 'const', 'anyOf'}
    require(not schema.keys() - supported, field,
            f'unsupported schema keywords: {schema.keys() - supported}')
    if 'anyOf' in schema:
        for option in schema['anyOf']:
            try:
                validate(value, option, field)
                return
            except AssertionError:
                pass
        require(False, field, 'does not match anyOf')
    kind = schema.get('type')
    types = {'object': type(value) is dict, 'array': type(value) is list,
             'string': type(value) is str, 'integer': type(value) is int,
             'number': type(value) in (int, float) and math.isfinite(value),
             'null': value is None}
    if kind:
        require(types.get(kind, False), field, f'expected {kind}')
    for key in ('enum', 'const'):
        if key in schema:
            choices = schema[key] if key == 'enum' else [schema[key]]
            require(any(type(value) is type(x) and value == x for x in choices),
                    field, f'expected {key} {schema[key]!r}')
    if kind == 'object':
        properties = schema.get('properties', {})
        for key in schema.get('required', []):
            require(key in value, f'{field}.{key}', 'required field missing')
        for key, item in value.items():
            if key not in properties:
                require(schema.get('additionalProperties', True) is not False,
                        f'{field}.{key}', 'unknown field')
            else:
                validate(item, properties[key], f'{field}.{key}')
    if kind in ('array', 'string'):
        lower, upper = ('minItems', 'maxItems') if kind == 'array' else ('minLength', 'maxLength')
        require(schema.get(lower, 0) <= len(value) <= schema.get(upper, math.inf),
                field, 'length outside schema limits')
    if kind == 'array':
        for i, item in enumerate(value):
            validate(item, schema['items'], f'{field}[{i}]')
    if kind == 'string' and 'pattern' in schema:
        require(re.search(schema['pattern'], value) is not None,
                field, f'does not match {schema["pattern"]}')
    if kind in ('number', 'integer'):
        require(schema.get('minimum', -math.inf) <= value <= schema.get('maximum', math.inf),
                field, 'outside schema range')


def shader_limits(coat, field):
    # coat.wgsl: slots 0..7 are RGBA, 8..10 marking inks, 11..13
    # geometry (u, v, size, region + 4 * band). Slot 15 holds host settings.
    for key in COLOURS:
        colour = coat[key]
        if colour is None and key in ('stripes', 'blaze', 'tail_tip'):
            continue
        require(type(colour) is str and re.fullmatch(r'#[0-9a-fA-F]{6}', colour),
                f'{field}.{key}', 'expected #rrggbb')
    require(len(coat['markings']) <= 3, f'{field}.markings', 'only three palette slots')
    for i, mark in enumerate(coat['markings']):
        path = f'{field}.markings[{i}]'
        require(mark['region'] in ('head', 'body', 'legs', 'tail'), path + '.region', 'expected region ID 0..3')
        require(mark['shape'] in ('patch', 'band'), path + '.shape', 'expected patch or band')
        require(len(mark['at']) == 2, path + '.at', 'expected u and v')
        for j, number in enumerate(mark['at']):
            require(type(number) in (int, float) and math.isfinite(number) and 0 <= number <= 1,
                    f'{path}.at[{j}]', 'expected normalized coordinate 0..1')
        number = mark['size']
        require(type(number) in (int, float) and math.isfinite(number) and .05 <= number <= 1,
                path + '.size', 'expected nonzero smoothstep width 0.05..1')
        require(type(mark['colour']) is str and re.fullmatch(r'#[0-9a-fA-F]{6}', mark['colour']),
                path + '.colour', 'expected #rrggbb')
    require(coat.get('breed', 'house') in ('house', 'persian', 'scottish-fold'),
            field + '.breed', 'expected palette breed ID 0..2')
    size = coat.get('size', 1)
    require(type(size) in (int, float) and math.isfinite(size) and .5 <= size <= 2,
            field + '.size', 'expected host size multiplier 0.5..2')


class CoatTests(unittest.TestCase):
    def test_all_coats(self):
        self.assertTrue(COATS, 'coats/*.json: no presets found')
        names = {}
        for path in COATS:
            field = path.relative_to(ROOT).as_posix()
            with self.subTest(file=field):
                try:
                    coat = json.loads(path.read_text())
                except ValueError as error:
                    self.fail(f'{field}: {error}')
                validate(coat, SCHEMA, field)
                shader_limits(coat, field)
                name = coat['name'].casefold()
                require(name not in names, field + '.name', f'duplicate of {names.get(name)}')
                names[name] = field

    def test_documented_coats(self):
        expected = {p.name for p in COATS}
        for document in ('README.md', 'docs/your-own-cat.md'):
            text = (ROOT / document).read_text()
            links = re.findall(r'\]\((?:\.\./)?coats/([^/)]+\.json)\)', text)
            with self.subTest(file=document):
                self.assertEqual(set(links), expected,
                                 f'{document}: coat links must match coats/*.json (excluding schema)')
                self.assertEqual(len(links), len(set(links)), f'{document}: duplicate coat links')

    def test_validator_rejects_invalid_fields(self):
        original = json.loads((ROOT / 'coats/calico.json').read_text())
        cases = [('fur', '#fff'), ('solidcat_coat', True), ('name', ''),
                 ('breed', 'unknown'), ('size', float('nan')), ('size', 2.1),
                 ('markings', original['markings'] * 2)]
        for key, value in cases:
            with self.subTest(field=key, value=value):
                with self.assertRaisesRegex(AssertionError, re.escape('probe.json.' + key)):
                    validate(dict(original, **{key: value}), SCHEMA, 'probe.json')
        for key, value in [('at', [-.1, 0]), ('at', [0, 1.1]), ('size', 0),
                           ('colour', '#12345g'), ('region', 'feet'), ('shape', 'spot')]:
            coat = dict(original, markings=[dict(original['markings'][0], **{key: value})])
            with self.subTest(field=key):
                for checker in (lambda c, f: validate(c, SCHEMA, f), shader_limits):
                    with self.assertRaisesRegex(AssertionError, re.escape('probe.json.markings[0].' + key)):
                        checker(coat, 'probe.json')


if __name__ == '__main__':
    unittest.main()
