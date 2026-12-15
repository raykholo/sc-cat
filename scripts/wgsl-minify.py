#!/usr/bin/env python3
"""Remove WGSL comments and whitespace without changing its token stream.

Keep identifiers and numeric spellings intact. In particular, public entry points,
member names, and floating point evaluation retain their original meaning.
"""
import re
import sys

# Longest operators must precede their prefixes. Numeric alternatives likewise
# keep exponents, suffixes, and hexadecimal floats together.
TOKEN = re.compile(
    r"0[xX](?:[0-9a-fA-F]+(?:\.[0-9a-fA-F]*)?|\.[0-9a-fA-F]+)"
    r"[pP][+-]?[0-9]+[fh]?"
    r"|0[xX][0-9a-fA-F]+[iu]?"
    r"|(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?[fh]?"
    r"|[0-9]+[eE][+-]?[0-9]+[fh]?"
    r"|[0-9]+[fhiu]?"
    r"|[^\W\d]\w*"
    r"|<<=|>>=|->|\+\+|--|&&|\|\||==|!=|<=|>=|<<|>>"
    r"|[+*/%&|^\-]="
    r"|[^\s]",
    re.UNICODE,
)


def tokens(source):
    """Lex source, including WGSL's nested block comments."""
    result = []
    pos = 0
    while pos < len(source):
        if source[pos].isspace():
            pos += 1
        elif source.startswith('//', pos):
            end = source.find('\n', pos + 2)
            pos = len(source) if end < 0 else end + 1
        elif source.startswith('/*', pos):
            depth = 1
            pos += 2
            while depth:
                if pos == len(source):
                    raise ValueError('unterminated WGSL block comment')
                if source.startswith('/*', pos):
                    depth += 1
                    pos += 2
                elif source.startswith('*/', pos):
                    depth -= 1
                    pos += 2
                else:
                    pos += 1
        else:
            match = TOKEN.match(source, pos)
            result.append(match[0])
            pos = match.end()
    return result


def minify(source):
    original = tokens(source)
    output = []
    previous = ''
    for token in original:
        # Keep a separator whenever joining would form a different token or
        # introduce a comment. This includes e.g. `1 .0` and `a - -b`.
        if previous and (
            previous + token in ('//', '/*')
            or TOKEN.findall(previous + token) != [previous, token]
        ):
            output.append(' ')
        output.append(token)
        previous = token
    result = ''.join(output) + '\n'
    if tokens(result) != original:
        raise ValueError('minification changed WGSL tokens')
    return result


if __name__ == '__main__':
    sys.stdout.write(minify(sys.stdin.read()))
