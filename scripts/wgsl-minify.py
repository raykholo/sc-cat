#!/usr/bin/env python3
"""Deterministic WGSL minifier with verified token normalization.

A single injective spelling map preserves shadowing. Host members, swizzles,
attributes, external calls, and types are excluded, even when locally declared.
Every invocation verifies the complete live token stream after emitting it,
normalizing only equivalent literals, vector aliases, and enclosing parentheses.
"""
import itertools
from collections import Counter
import re
import sys
from pathlib import Path

# Load the shared word list without executing its command-line checker.
WORDS = set(re.search(r'WORDS = set\("""(.*?)"""',
                     Path(__file__).with_name('wgsl-reserved.py').read_text(), re.S)[1].split())
HOST = set('''sc background tint panel screen place overlay state sprites idle_turn
size time scale right up forward top bottom accent text dark frame state_size settings
uv position ray rect show clicks index kind edge_count pointer reduced_motion activity unsaved unsaved_minutes buttons sc_edges sc_edge_kinds base enabled corners info local normal radius edge hovered focused floating blur frame_size texel'''.split())
# WGSL numeric literals (signs belong to operators except in exponents).
NUM = r'(?:0[xX](?:(?:[0-9a-fA-F]+\.[0-9a-fA-F]*|\.[0-9a-fA-F]+|[0-9a-fA-F]+)[pP][+-]?[0-9]+[fh]?|[0-9a-fA-F]+[iu]?)|(?:(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?[fh]?|[0-9]+[eE][+-]?[0-9]+[fh]?|[0-9]+[iufh]?))'
TOKEN = re.compile(r'(?P<number>'+NUM+r')|(?P<id>[A-Za-z_][A-Za-z_0-9]*)|(?P<op><<=|>>=|<<|>>|->|&&|\|\||==|!=|<=|>=|\+\+|--|\+=|-=|\*=|/=|%=|&=|\|=|\^=|[{}()\[\],;:.@+*/%<>=!&|^~?\-])')


def lex(source):
    result = []
    i = 0
    while i < len(source):
        if source[i].isspace():
            i += 1
        elif source.startswith('//', i):
            end = source.find('\n', i)
            i = len(source) if end < 0 else end
        elif source.startswith('/*', i):
            depth = 1
            i += 2
            while depth:
                if i == len(source):
                    raise ValueError('unterminated block comment')
                if source.startswith('/*', i):
                    depth += 1
                    i += 2
                elif source.startswith('*/', i):
                    depth -= 1
                    i += 2
                else:
                    i += 1
        else:
            m = TOKEN.match(source, i)
            if not m:
                raise ValueError(f'unknown WGSL token at byte {i}')
            result.append((m.lastgroup, m[0]))
            i = m.end()
    return result


def live_tokens(tokens):
    """Drop unreferenced top-level functions and constants without attributes."""
    while True:
        counts = Counter(v for k, v in tokens if k == 'id')
        remove = set()
        depth = 0
        start = 0
        i = 0
        while i < len(tokens):
            value = tokens[i][1]
            if depth == 0 and value in ('fn', 'const'):
                name = tokens[i+1][1]
                end = i+2
                if value == 'fn':
                    while tokens[end][1] != '{':
                        end += 1
                    balance = 1
                    end += 1
                    while balance:
                        balance += (tokens[end][1] == '{') - (tokens[end][1] == '}')
                        end += 1
                else:
                    while tokens[end][1] != ';':
                        end += 1
                    end += 1
                if (counts[name] == 1 and name not in HOST and
                        not name.startswith(('sc_', 'Sc')) and
                        not any(v == '@' for _, v in tokens[start:i])):
                    remove.update(range(i, end))
                i = end
                start = i
                continue
            depth += (value == '{') - (value == '}')
            if depth == 0 and value in ('}', ';'):
                start = i+1
            i += 1
        if not remove:
            return tokens
        tokens = [t for i, t in enumerate(tokens) if i not in remove]


def canonical(tokens):
    """Normalize live code using equivalent spellings and expression grouping."""
    tokens = live_tokens(tokens)
    declared = {v for i, (k, v) in enumerate(tokens) if k == 'id' and
                ((i and tokens[i-1][1] in ('fn', 'struct', 'alias', 'var', 'let', 'const')) or
                 (i+1 < len(tokens) and tokens[i+1][1] == ':'))}
    suffixes = {'f32': 'f', 'i32': 'i', 'u32': 'u', 'f16': 'h'}
    out = []
    i = 0
    while i < len(tokens):
        kind, value = tokens[i]
        if (re.fullmatch(r'vec[234]', value) and
                [v for _, v in tokens[i+1:i+4]] in
                [['<', t, '>'] for t in suffixes] and
                value + suffixes[tokens[i+2][1]] not in declared):
            out.append(('id', value + suffixes[tokens[i+2][1]]))
            i += 4
            continue
        if kind == 'number' and not value.lower().startswith('0x'):
            # Keep the decimal point, exponent, and suffix: the WGSL type is unchanged.
            value = re.sub(r'^(0)(?=\.)', '', value)
            value = re.sub(r'(?<=\.)0+(?=[eEfh]|$)', '', value)
            if value.startswith('.') and (len(value) == 1 or value[1] in 'eEfh'):
                value = '0' + value
        out.append((kind, value))
        i += 1
    # WGSL conditions allow an expression without enclosing parentheses.
    remove = set()
    for i, (_, value) in enumerate(out[:-1]):
        if value not in ('if', 'while', 'switch', 'return') or out[i+1][1] != '(':
            continue
        depth = 0
        for j in range(i+1, len(out)):
            if out[j][1] == '(':
                depth += 1
            elif out[j][1] == ')':
                depth -= 1
                if depth == 0:
                    # Only strip the complete expression, never a leading subexpression.
                    if j+1 < len(out) and out[j+1][1] == (';' if value == 'return' else '{'):
                        remove.update((i+1, j))
                    break
    return [t for i, t in enumerate(out) if i not in remove]


def minify(source, *, renames=None):
    original = lex(source)
    tokens = canonical(original)
    values = [v for _, v in tokens]
    declared = set()
    functions = set()
    structures = set()
    for i, (kind, value) in enumerate(tokens):
        if kind != 'id':
            continue
        if i and values[i-1] in ('fn', 'struct', 'const', 'let', 'var', 'override', 'alias'):
            declared.add(value)
            if values[i-1] == 'struct':
                structures.add(value)
            if values[i-1] == 'fn':
                functions.add(value)
        if i+1 < len(values) and values[i+1] == ':':
            declared.add(value)  # parameters and struct members
    # Address-space-qualified vars.
    for m in re.finditer(r'\bvar\s*<[^>]*>\s*([A-Za-z_]\w*)', ' '.join(values)):
        declared.add(m[1])
    protected = WORDS | HOST
    spelling = ' '.join(values)
    protected.update(re.findall(r'@ (?:compute|vertex|fragment)\b[^{};]*?\bfn (\w+)', spelling))
    protected.update(re.findall(r'@ binding\b[^;{}]*?\bvar(?: <[^>]*>)? (\w+)', spelling))
    for i, (kind, value) in enumerate(tokens):
        if kind != 'id':
            continue
        if value.startswith(('sc_', 'Sc')) or (i and values[i-1] == '@'):
            protected.add(value)
        # External functions/types and vector member selectors stay untouched.
        if i+1 < len(values) and ((values[i+1] == '(' and value not in functions | structures) or (values[i+1] == '<' and value not in declared)):
            protected.add(value)
        if i and values[i-1] == '.' and re.fullmatch(r'[xyzwrgba]{1,4}', value):
            protected.add(value)
    occupied = set(values) | protected
    names = (''.join(chars) for n in itertools.count(1)
             for chars in itertools.product('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ', repeat=n))
    mapping = {}
    counts = Counter(values)
    short = None
    for value in sorted(declared - protected, key=lambda v: (-counts[v], v)):
        if short is None:
            short = next(n for n in names if n not in occupied and not re.fullmatch(r'[xyzwrgba]{2,4}', n))
        if len(short) >= len(value):
            continue  # Existing short locals already occupy their safest spelling.
        occupied.add(short)
        mapping[value] = short
        short = None
    expected = [(k, mapping.get(v, v) if k == 'id' else v) for k, v in tokens]
    out = ''
    previous = None
    for token in expected:
        value = token[1]
        if previous:
            try:
                joined = lex(previous[1] + value)
            except ValueError:
                joined = []
            if joined != [previous, token]:
                out += ' '
        out += value
        previous = token
    assert lex(out) == expected, 'token round trip failed'
    inverse = {v: k for k, v in mapping.items()}
    restored = [(k, inverse.get(v, v) if k == 'id' else v) for k, v in lex(out)]
    assert restored == canonical(original), 'source equivalence failed'
    if renames is not None:
        renames.update(mapping)
    assert len(set(mapping.values())) == len(mapping)
    for kind, value in tokens:
        if kind == 'id' and (value in protected or value.startswith(('sc_', 'Sc'))):
            assert mapping.get(value, value) == value
    return out + '\n'


if __name__ == '__main__':
    sys.stdout.write(minify(sys.stdin.read()))
