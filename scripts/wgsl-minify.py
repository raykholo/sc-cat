#!/usr/bin/env python3
"""Deterministic WGSL minifier with verified token normalization.

Names are resolved by WGSL's scope rules, so one letter can serve in many functions. Host members,
swizzles, attributes, external calls, and types are excluded, even when locally declared.
Every invocation reads its own output again, resolves its names from nothing, and compares the complete
live token stream with the source, normalizing only equivalent literals, vector aliases, zero vectors,
zeros at the end of a fraction, inlined constants, and enclosing parentheses. No step adds or removes a call: the host counts them.
"""
import bisect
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


class Name:
    """One declaration: where it is, how far it reaches, and which tokens mean it."""
    def __init__(self, name, scope, start, order):
        self.name, self.scope, self.start, self.order = name, scope, start, order
        self.end = None      # the token after its scope; None for the whole module
        self.uses = []       # token indices, the declaration included


def resolve(tokens):
    """Give each identifier its meaning by WGSL's scope rules.

    Returns (names, meaning). meaning[i] is a Name, 'field' for a struct member, or None for a word
    that's not declared here (keywords, attributes, built-ins, and the host's own names).
    """
    values = [v for _, v in tokens]
    meaning = [None] * len(tokens)
    names = []
    module = {}

    def declare(i, scope, start):
        name = Name(values[i], scope, start, len(names))
        names.append(name)
        name.uses.append(i)
        meaning[i] = name
        return name

    def after_template(i):
        if values[i] == '<':
            while values[i] != '>':
                i += 1
            i += 1
        return i

    # The module's own names count everywhere, before their declaration too.
    depth = 0
    for i, value in enumerate(values):
        depth += (value in '{(') - (value in '})')
        if depth == 0 and value in ('fn', 'struct', 'alias', 'const', 'override', 'var'):
            at = after_template(i+1)
            if values[at] in module:
                raise ValueError(f'`{values[at]}` is declared twice')
            module[values[at]] = declare(at, 0, 0)

    scopes = []              # [id, names, ends with the block inside it]
    count = 0
    pending = []             # declarations that count from the end of their statement
    in_struct = False
    skip = -1
    parameters = None        # parenthesis depth inside a function's parameter list

    def leave(i):
        for name in scopes.pop()[1].values():
            name.end = i

    for i, (kind, value) in enumerate(tokens):
        if i < skip:
            continue
        if value == 'struct':
            in_struct = True
        elif value == 'fn':
            count += 1
            scopes.append([count, {}, True])
            parameters = 0
        elif value == 'for':
            count += 1
            scopes.append([count, {}, True])
        elif value == '{' and not in_struct:
            # A function's parameters and body are one scope. A loop's header and body are kept apart
            # from one another by name too, so they count as one here.
            if scopes and scopes[-1][2] is True:
                scopes[-1][2] = 'open'
            else:
                count += 1
                scopes.append([count, {}, 'open'])
        elif value == '}':
            if in_struct:
                in_struct = False
            else:
                leave(i)
        elif value == ';':
            for name in pending:
                name.start = i
                scopes[-1][1][name.name] = name
            pending = []
        elif value in ('let', 'var', 'const') and scopes:
            at = after_template(i+1)
            pending.append(declare(at, scopes[-1][0], None))
            skip = at + 1    # the words in `var<...>` are WGSL's own
        elif value == 'var':
            skip = after_template(i+1)
        elif parameters is not None and value in '()':
            parameters += 1 if value == '(' else -1
            if parameters == 0:
                parameters = None
                for name in pending:
                    name.start = i
                    scopes[-1][1][name.name] = name
                pending = []
        elif kind == 'id' and meaning[i] is None:
            before = values[i-1] if i else ''
            if before == '@' or (before == '(' and values[i-2] in ('builtin', 'interpolate') and values[i-3] == '@'):
                continue
            if before == '.' or (in_struct and values[i+1] == ':'):
                meaning[i] = 'field'
            elif parameters == 1 and i+1 < len(values) and values[i+1] == ':':
                pending.append(declare(i, scopes[-1][0], None))
            else:
                name = next((s[1][value] for s in reversed(scopes) if value in s[1]), module.get(value))
                if name:
                    meaning[i] = name
                    name.uses.append(i)
    if scopes or pending:
        raise ValueError('unbalanced WGSL')
    return names, meaning


VECTOR = re.compile(r'vec[234][fiu]')


def zero_vectors(tokens):
    """vec4f(0.) is the zero value, which WGSL also writes vec4f()."""
    declared = {n.name for n in resolve(tokens)[0]}
    out = []
    for i, (kind, value) in enumerate(tokens):
        if (kind == 'number' and value in ('0', '0.', '0f', '0.f', '0i', '0u') and i > 1 and
                tokens[i-1][1] == '(' and tokens[i+1][1] == ')' and
                VECTOR.fullmatch(tokens[i-2][1]) and tokens[i-2][1] not in declared):
            continue
        out.append((kind, value))
    return out


def trailing_zeros(tokens):
    """31.8180 is 31.818: zeros at the end of a fraction don't change a decimal number."""
    return [(k, re.sub(r'^([0-9]*\.[0-9]*[1-9])0+(?=[eEfh]|$)', r'\1', v) if k == 'number' else v) for k, v in tokens]


def alias_vectors(tokens):
    """Give a vector type that's written often a short second name. An alias is the same type, not a copy."""
    declared = {n.name for n in resolve(tokens)[0]}
    counts = Counter(v for k, v in tokens if k == 'id' and VECTOR.fullmatch(v) and v not in declared)
    chosen = {}
    head = []
    for value, count in sorted(counts.items(), key=lambda c: (-c[1], c[0])):
        name = 'alias_' + value
        # Two letters at worst for the name.
        if name not in declared and count * (len(value)-2) > len(f'alias xx={value};'):
            chosen[value] = name
            head += [('id', 'alias'), ('id', name), ('op', '='), ('id', value), ('op', ';')]
    return head + [(k, chosen.get(v, v) if k == 'id' else v) for k, v in tokens]


def expand_aliases(tokens):
    """The reverse of alias_vectors: each alias of a built-in vector type is written out again."""
    names, meaning = resolve(tokens)
    declared = {n.name for n in names}
    types = {}
    drop = set()
    for name in names:
        at = name.uses[0]
        if tokens[at-1][1] == 'alias' and VECTOR.fullmatch(tokens[at+2][1]) and tokens[at+3][1] == ';' and (
                tokens[at+2][1] not in declared):
            types[name] = tokens[at+2]
            drop.update(range(at-1, at+4))
    return [types.get(what, token) if isinstance(what, Name) else token
            for i, (token, what) in enumerate(zip(tokens, meaning)) if i not in drop]


def inline_constants(tokens, *, always=False):
    """Write a module constant's value where it's used, when that takes fewer bytes (or always).

    Only values made of numbers: a scalar expression, or a vector of plain numbers. The value keeps its
    type: an untyped scalar constant is an abstract number, and so is the expression; a member of a
    vecNf is an f32, and so it gets the suffix f.
    """
    while True:
        names, meaning = resolve(tokens)
        declared = {n.name for n in names}
        replace = {}         # token index -> tokens
        drop = set()
        for name in names:
            at = name.uses[0]
            if name.scope or tokens[at-1][1] != 'const' or tokens[at+1][1] != '=' or keep(name):
                continue
            end = next(i for i in range(at, len(tokens)) if tokens[i][1] == ';')
            body = tokens[at+2:end]
            members = None
            if body[0][1] in ('vec2f', 'vec3f', 'vec4f') and body[0][1] not in declared:
                parts = body[2:-1:2]
                if len(parts) != int(body[0][1][3]) or any(
                        k != 'number' or not re.fullmatch(r'[0-9]*\.?[0-9]*', v) for k, v in parts) or any(
                        v != ',' for _, v in body[3:-1:2]):
                    continue
                members = {}
                for letters in ('xyzw', 'rgba'):
                    for letter, (_, number) in zip(letters, parts):
                        whole = number.endswith('.') and len(number) > 1
                        members[letter] = [('number', (number[:-1] if whole else number) + 'f')]
            elif any(k == 'id' or v in '{}[],' for k, v in body):
                continue
            simple = members is not None or len(body) == 1 or (
                len(body) == 2 and body[0][1] == '-' and body[1][0] == 'number')
            here = {}
            removed = set()
            for use in name.uses[1:]:
                if members and tokens[use+1][1] == '.' and tokens[use+2][1] in members:
                    here[use] = members[tokens[use+2][1]]
                    removed.update((use+1, use+2))
                elif simple or (tokens[use-1][1] in '(,' and tokens[use+1][1] in '),'):
                    here[use] = body
                else:
                    here[use] = [('op', '('), *body, ('op', ')')]
            size = sum(len(v) for _, v in body)
            # A name used this seldom gets two letters at worst; members cost a dot and a letter more.
            named = len('const xx=;') + size + 2*len(here) + len(removed)
            written = sum(len(v) for part in here.values() for _, v in part)
            if always or written <= named:
                replace.update(here)
                drop.update(removed, range(at-1, end+1))
        if not drop:
            return tokens
        tokens = [t for i, token in enumerate(tokens) if i not in drop for t in replace.get(i, [token])]


def keep(name):
    """Names the host looks for."""
    return name.name.startswith(('sc_', 'Sc')) or (not name.scope and name.name in HOST | WORDS)


def shorten_names(tokens):
    """Pick a short spelling for each declaration and each struct field of the plugin.

    Two declarations share a spelling only where neither can hide the other: they're in different scopes,
    and the outer one isn't used where the inner one counts. Returns the tokens and what was renamed.
    """
    names, meaning = resolve(tokens)
    values = [v for _, v in tokens]
    spelling = ' '.join(values)
    fixed = set(re.findall(r'@ (?:compute|vertex|fragment)\b[^{};]*?\bfn (\w+)', spelling))
    fixed.update(re.findall(r'@ binding\b[^;{}]*?\bvar(?: <[^>]*>)? (\w+)', spelling))
    outside = {v for (k, v), m in zip(tokens, meaning) if k == 'id' and m is None}
    taken = WORDS | outside
    short = [''.join(c) for n in (1, 2, 3) for c in
             itertools.product('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ', repeat=n)]

    def hides(inner, outer):
        """Would `inner` hide `outer` from a token that means `outer`, or clash with it?"""
        if inner.scope == outer.scope:
            return True
        at = bisect.bisect_right(outer.uses, inner.start)
        return at < len(outer.uses) and outer.uses[at] < inner.end

    for name in names:
        name.uses.sort()
    chosen = {}              # spelling -> the declarations that have it
    new = {}
    stay = [n for n in names if keep(n) or (not n.scope and n.name in fixed)]
    for name in stay:
        chosen.setdefault(name.name, []).append(name)
        new[name] = name.name
    for name in sorted(set(names) - set(stay), key=lambda n: (-len(n.uses), n.order)):
        def free(word):
            for other in chosen.get(word, ()):
                if name.scope == other.scope or (name.scope and hides(name, other)) or (other.scope and hides(other, name)):
                    return False
            return word not in taken
        # An own spelling that's as short as any other one stays.
        best = next(word for word in short if free(word))
        if len(best) >= len(name.name) and free(name.name):
            best = name.name
        chosen.setdefault(best, []).append(name)
        new[name] = best

    # Struct fields follow a dot, so they can't meet the names above: only the host's fields and swizzles.
    own = Counter(v for i, v in enumerate(values) if meaning[i] == 'field' and values[i-1] != '.')
    used = Counter(v for i, v in enumerate(values) if meaning[i] == 'field')
    movable = {v for v in own if not (v in HOST | WORDS or v.startswith(('sc_', 'Sc')) or SWIZZLE.fullmatch(v))}
    occupied = set(used) | WORDS
    fields = {}
    for value in sorted(movable, key=lambda v: (-used[v], v)):
        best = next(word for word in short if word not in occupied and not SWIZZLE.fullmatch(word))
        if len(best) < len(value):
            occupied.add(best)
            fields[value] = best
    out = []
    for (kind, value), what in zip(tokens, meaning):
        if isinstance(what, Name):
            value = new[what]
        elif what == 'field':
            value = fields.get(value, value)
        out.append((kind, value))
    return out, {'names': [(n.name, new[n]) for n in names], 'fields': fields}


SWIZZLE = re.compile(r'[xyzwrgba]{1,4}')    # mixed letters too: wgsl-reserved.py reads them as a swizzle


def structure(tokens, fields=None):
    """The program without its spellings: each name of the plugin becomes the number of its declaration."""
    _, meaning = resolve(tokens)
    back = {new: old for old, new in (fields or {}).items()}
    out = []
    for (kind, value), what in zip(tokens, meaning):
        if isinstance(what, Name):
            out.append(('name', what.order, value if keep(what) else ''))
        elif what == 'field':
            out.append(('field', back.get(value, value), ''))
        else:
            out.append((kind, value, ''))
    return out


def emit(tokens):
    out = []
    previous = None
    for token in tokens:
        if previous:
            try:
                joined = lex(previous[1] + token[1])
            except ValueError:
                joined = []
            if joined != [previous, token]:
                out.append(' ')
        out.append(token[1])
        previous = token
    return ''.join(out)


def minify(source, *, renames=None):
    tokens = trailing_zeros(zero_vectors(canonical(lex(source))))
    short = alias_vectors(inline_constants(tokens))
    expected, changed = shorten_names(short)
    out = emit(expected)
    result = lex(out)
    assert result == expected, 'token round trip failed'
    # Read the output again, resolve its names from nothing, and compare it with the source.
    assert structure(result, changed['fields']) == structure(short), 'source equivalence failed'
    assert plain(result, changed['fields']) == plain(tokens), 'value or type equivalence failed'
    if renames is not None:
        renames.update(changed)
    return out + '\n'


def plain(tokens, fields=None):
    """The structure after each simple constant and vector alias is written out. Source and output must agree in it."""
    return structure(inline_constants(expand_aliases(tokens), always=True), fields)


if __name__ == '__main__':
    sys.stdout.write(minify(sys.stdin.read()))
