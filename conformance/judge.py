#!/usr/bin/env python3
"""Judge cinch-cbor by RFC 8949's own examples and by cbor2, a second implementation that shares
no code with it.

    judge.py write RFC CASES COUNT          write the inputs, COUNT of them generated
    judge.py judge RFC CASES ANSWERS OUT    judge testee.cinch's answers; the result into OUT

The inputs, each with what is expected of it:

- `appendix-a`: every encoding in the RFC's Appendix A. All must be accepted, and the
  deterministic form must be an encoding cbor2 reads as the same value.
- `appendix-f`: every byte string Appendix F lists as not well-formed. All must be refused by
  every entry point.
- `generated`: random items, each written with arguments and floats wider than they need be,
  strings in chunks, indefinite lengths and map entries in any order. All must be accepted, and
  the deterministic form must be the expected one, whose integers, strings, floats, simple
  values and lengths cbor2 encodes one by one; only the order of keys is worked out here, by
  sorting their encodings as bytes (section 4.2.1), since cbor2's canonical form keeps RFC 7049's
  order, shorter keys first.
- `repeated-key` and `not-utf8`: generated items with one fault planted, a map key given twice in
  two spellings or a byte that UTF-8 never has. Each is well-formed (section 5.3.1), so
  `well-formed` must accept it and the others must refuse it by that fault's own number.
- `damaged`: generated inputs with a byte changed, cut or added. `well-formed` must agree with
  cbor2 told to take any text and any key, and `decode` with cbor2 told to refuse both, but for
  the differences `judge_damaged` names, which are counted.

cbor2 interprets the tags it knows and refuses content that does not suit them; `second` has it
hand every tag's content back as it is, which is all RFC 8949's section 5.3 asks of a decoder.

A run is reproducible: the generator starts from a fixed seed. Nothing here is copied from cbor2.
"""
import datetime
import io
import json
import math
import os
import random
import re
import struct
import sys
from pathlib import Path

import cbor2

SEED = 8949
# Tag numbers cbor2 gives no meaning, so that it hands the content back as it is.
PLAIN_TAGS = (6, 23, 24, 200, 255, 256, 70000, 2**32, 2**64 - 1)


# The RFC ------------------------------------------------------------------------------------

def section(rfc, start, end):
    text = Path(rfc).read_text(encoding='utf-8')
    a = [m.start() for m in re.finditer(rf'^{re.escape(start)}', text, re.MULTILINE)][-1]
    return text[a:text.index(f'\n{end}', a)]


def appendix_a(rfc):
    """The encodings in the table of Appendix A: its second column, a row's lines joined."""
    rows, cell = [], ''
    for line in section(rfc, 'Appendix A.', 'Appendix B.').splitlines():
        s = line.strip()
        if s.startswith('+'):
            if cell.startswith('0x'):
                rows.append(bytes.fromhex(cell[2:]))
            cell = ''
        elif s.startswith('|') and s.endswith('|'):
            cell += s[1:-1].split('|')[-1].strip()
    if len(rows) < 80:
        raise SystemExit(f'Appendix A gave {len(rows)} examples')
    return rows


def appendix_f(rfc):
    """The byte strings Appendix F lists: hex pairs, comma-separated, after a colon."""
    rows = []
    text = section(rfc, 'Appendix F.', 'Appendix G.')
    for part in re.split(r'\n\s*\n', text):
        body = part.rpartition(':')[2]
        items = [' '.join(x.split()) for x in body.rstrip('. \n').split(',')]
        if all(re.fullmatch(r'[0-9a-f]{2}( [0-9a-f]{2})*', x) for x in items):
            rows += [bytes.fromhex(x) for x in items]
    if len(rows) < 60:
        raise SystemExit(f'Appendix F gave {len(rows)} examples')
    return rows


# Generated items ------------------------------------------------------------------------------

def head(r, major, n, sloppy):
    """The head of `major` with argument `n`: cbor2's shortest one, or a wider one."""
    short = bytearray(cbor2.dumps(n))
    short[0] |= major << 5
    widths = [w for w, top in ((1, 2**8), (2, 2**16), (4, 2**32), (8, 2**64)) if n < top and w + 1 > len(short)]
    if sloppy and widths and r.random() < 0.3:
        w = r.choice(widths)
        return bytes([major << 5 | {1: 24, 2: 25, 4: 26, 8: 27}[w]]) + n.to_bytes(w, 'big')
    return bytes(short)


def number(r):
    return r.choice((r.randrange(24), r.randrange(300), r.randrange(2**17), r.randrange(2**33), r.randrange(2**64),
                     r.choice((23, 24, 255, 256, 65535, 65536, 2**32 - 1, 2**32, 2**63 - 1, 2**63, 2**64 - 1))))


def string(r, major):
    """A string's sloppy and shortest encodings."""
    if major == 2:
        parts = [r.randbytes(r.choice((0, 1, 5, 23, 24, 300))) for _ in range(r.randrange(4))]
    else:
        parts = [''.join(r.choice('az09 \x00\u00fc\u6c34\U00010151') for _ in range(r.choice((0, 1, 5, 24, 100)))).encode()
                 for _ in range(r.randrange(4))]
    whole = b''.join(parts)
    short = cbor2.dumps(whole if major == 2 else whole.decode())
    if r.random() < 0.3:
        return bytes([major << 5 | 31]) + b''.join(head(r, major, len(p), True) + p for p in parts) + b'\xff', short
    return head(r, major, len(whole), True) + whole, short


def real(r):
    kind = r.randrange(4)
    if kind == 0:
        raw = struct.unpack('>d', struct.pack('>d', struct.unpack('>e', r.randbytes(2))[0]))[0]
    elif kind == 1:
        raw = struct.unpack('>f', r.randbytes(4))[0]
    elif kind == 2:
        raw = struct.unpack('>d', r.randbytes(8))[0]
    else:
        raw = r.choice((0.0, -0.0, 1.5, 65504.0, 65505.0, 5.960464477539063e-08, 2.0**-25, 2.0**-149, 2.0**-150, 1.1, float('inf'), float('-inf')))
    if math.isnan(raw):  # a NaN's payload is this library's own choice (README), so only the plain one here
        return b'\xfb\x7f\xf8' + bytes(6), b'\xf9\x7e\x00'
    short = cbor2.dumps(raw, canonical=True)
    return (b'\xfb' + struct.pack('>d', raw) if r.random() < 0.3 else short), short


def item(r, depth):
    """A random item: a sloppy encoding of it and the deterministic one."""
    kind = r.randrange(9 if depth else 6)
    if kind in (0, 1):
        n = number(r)
        return head(r, kind, n, True), cbor2.dumps(n if kind == 0 else -1 - n)
    if kind in (2, 3):
        return string(r, kind)
    if kind == 4:
        return real(r)
    if kind == 5:
        n = r.choice((*range(24), 32, 100, 255))
        b = cbor2.dumps({20: False, 21: True, 22: None, 23: cbor2.undefined}.get(n, cbor2.CBORSimpleValue(n) if n not in range(20, 24) else None))
        return b, b
    if kind == 6:
        t = r.choice(PLAIN_TAGS)
        sloppy, short = item(r, depth - 1)
        return head(r, 6, t, True) + sloppy, head(r, 6, t, False) + short
    if kind == 7:
        xs = [item(r, depth - 1) for _ in range(r.choice((0, 1, 2, 3, 30)))]
        return wrap(r, 4, [x for x, _ in xs]), head(r, 4, len(xs), False) + b''.join(x for _, x in xs)
    entries = {}
    for _ in range(r.choice((0, 1, 2, 5, 30))):
        k, v = item(r, min(depth - 1, 1)), item(r, depth - 1)
        entries.setdefault(k[1], (k[0] + v[0], k[1] + v[1]))
    order = list(entries.values())
    r.shuffle(order)
    return wrap(r, 5, [x for x, _ in order]), head(r, 5, len(entries), False) + b''.join(entries[k][1] for k in sorted(entries))


def wrap(r, major, parts):
    if r.random() < 0.3:
        return bytes([major << 5 | 31]) + b''.join(parts) + b'\xff'
    return head(r, major, len(parts), True) + b''.join(parts)


def damage(r, b):
    b = bytearray(b)
    how = r.randrange(3)
    if how == 0:
        b[r.randrange(len(b))] = r.randrange(256)
    elif how == 1:
        del b[r.randrange(len(b)):]
    else:
        b.insert(r.randrange(len(b) + 1), r.randrange(256))
    return bytes(b)


def planted(r, fault):
    """A generated item with `fault` in it, inside up to three arrays, maps or tags."""
    if fault == 'repeated-key':
        k, (_, other) = item(r, 1), item(r, 1)
        entries = [k[0] + b'\x00', k[1] + b'\x01'] + ([other + b'\x02'] if other != k[1] else [])
        r.shuffle(entries)
        bad = wrap(r, 5, entries)
    else:
        text = 'az\u00fc\u6c34'.encode()
        at = r.choice((0, 1, 2, 4, 7))  # between two characters, so the planted byte alone is at fault
        body = text[:at] + bytes([r.choice((0x80, 0xBF, 0xC0, 0xC1, 0xF5, 0xFF))]) + text[at:]
        bad = head(r, 3, len(body), True) + body
    for _ in range(r.randrange(4)):
        how = r.randrange(3)
        if how == 0:
            bad = wrap(r, 4, [item(r, 1)[0], bad])
        elif how == 1:
            bad = wrap(r, 5, [b'\x00' + bad] if r.random() < 0.5 else [bad + b'\x00'])
        else:
            bad = head(r, 6, r.choice(PLAIN_TAGS), True) + bad
    return bad


def cases(rfc, count):
    """(group, input, expected deterministic form or None) for every case."""
    for b in appendix_a(rfc):
        yield 'appendix-a', b, None
    for b in appendix_f(rfc):
        yield 'appendix-f', b, None
    r = random.Random(SEED)
    for _ in range(count // 2):
        sloppy, short = item(r, 4)
        yield 'generated', sloppy, short
    for _ in range(count // 20):
        yield 'repeated-key', planted(r, 'repeated-key'), None
        yield 'not-utf8', planted(r, 'not-utf8'), None
    small = 0
    while small < count - count // 2:
        sloppy, _ = item(r, 2)
        if len(sloppy) <= 200:
            small += 1
            yield 'damaged', damage(r, sloppy), None


# The second implementation -----------------------------------------------------------------------

def as_tag(number):
    return lambda content, _immutable: cbor2.CBORTag(number, content)


TAGS = {n: as_tag(n) for n in (*range(6), *range(21, 40), 43, 52, 54, 63, 64, 100, 258, 260, 261, 1004, 43000, 55799)}


def second(b, **options):
    """cbor2 on `b`: (True, the value) when it is one whole item, else (False, its reason)."""
    f = io.BytesIO(b)
    try:
        value = cbor2.CBORDecoder(f, semantic_decoders=TAGS, **options).decode()
    except (cbor2.CBORError, ValueError, TypeError, OverflowError, ArithmeticError) as e:
        return False, f'{type(e).__name__}: {e}'
    rest = len(b) - f.tell()
    return (True, value) if rest == 0 else (False, 'bytes are left')


NOT_UTF8, REPEATED_KEY = 9, 10


def judge(group, b, want, answer):
    """What is wrong with `answer`, or None, and the difference from cbor2 it shows, or None."""
    well, plain, strict, out = answer
    if group == 'appendix-f':
        return (None if 1 <= well <= 8 and plain == strict == well else f'answers {well} {plain} {strict}'), None
    if strict != (plain or (0 if out == b else 14)):
        return f'decode-deterministic says {strict}, decode {plain}, and the form is {out.hex()}', None
    if group in PLANTED:
        return (None if (well, plain) == (0, PLANTED[group]) else f'{well} {plain}, want 0 {PLANTED[group]}'), None
    # Validity is tested as the input is read, so a fault of it may come before one of form.
    if plain not in ((well, NOT_UTF8, REPEATED_KEY) if well else (0, NOT_UTF8, REPEATED_KEY)):
        return f'well-formed says {well}, decode {plain}', None
    if group == 'generated':
        return (None if (well, plain) == (0, 0) and out == want else f'{well} {plain} {out.hex()}, want {want.hex()}'), None
    return judge_example(b, answer) if group == 'appendix-a' else judge_damaged(b, well, plain)


PLANTED = {'repeated-key': REPEATED_KEY, 'not-utf8': NOT_UTF8}


def judge_example(b, answer):
    well, plain, _, out = answer
    taken, value = second(b)
    if (well, plain) != (0, 0) or not taken:
        return f'{well} {plain}, cbor2 {value if not taken else "accepts it"}', None
    ok, back = second(out)
    return (None if ok and repr(back) == repr(value) else f'{out.hex()} reads back as {back!r}, want {value!r}'), None


def judge_damaged(b, well, plain):
    taken, value = second(b, str_errors='replace')
    if (well == 0) != taken:
        return f'well-formed says {well}, cbor2 {value!r}', None
    if well:
        return None, None
    text, _ = second(b)
    if (plain == NOT_UTF8) and text:
        return 'decode says the text is not UTF-8, cbor2 takes it', None
    if not text:
        return (None if plain in {NOT_UTF8, REPEATED_KEY} else 'decode takes text cbor2 says is not UTF-8'), None
    distinct, _ = second(b, allow_duplicate_keys=False)
    if (plain == REPEATED_KEY) != distinct:
        return None, None
    # Python's equality is not the RFC's (section 5.6.1): it has 1, 1.0 and True as one key, and
    # each NaN as another.
    if distinct:
        return (None, 'a NaN twice: one key to us, two to Python') if 'nan' in repr(value) else ('decode finds a key twice, cbor2 does not', None)
    return None, 'two keys to us, one to Python'


# Files ------------------------------------------------------------------------------------------

def answers(path):
    b, p = Path(path).read_bytes(), 0
    while p < len(b):
        n = int.from_bytes(b[p + 3:p + 7], 'big')
        yield b[p], b[p + 1], b[p + 2], b[p + 7:p + 7 + n]
        p += 7 + n


def main():
    verb, rfc, path = sys.argv[1:4]
    if verb == 'write':
        with Path(path).open('wb') as f:
            count = int(sys.argv[4])
            Path(path + '.count').write_text(str(count), encoding='utf-8')
            f.writelines(len(b).to_bytes(4, 'big') + b for _, b, _ in cases(rfc, count))
        return
    count = int(Path(path + '.count').read_text(encoding='utf-8'))
    groups, faults = {}, []
    for (group, b, want), answer in zip(cases(rfc, count), answers(sys.argv[4]), strict=True):
        g = groups.setdefault(group, {'cases': 0, 'passed': 0, 'accepted': 0, 'differences': {}})
        fault, difference = judge(group, b, want, answer)
        g['cases'] += 1
        g['passed'] += fault is None
        g['accepted'] += answer[0] == 0
        if difference:
            g['differences'][difference] = g['differences'].get(difference, 0) + 1
        if fault:
            faults.append(f'{group} {b.hex()[:200]}: {fault[:300]}')
    result = {'_': 'DO NOT CHANGE - Autogenerated by conformance/judge.py. Run run.py conformance instead.',
              'judged_by': f'RFC 8949 and cbor2 {cbor2.__version__ if hasattr(cbor2, "__version__") else ""}'.strip(), 'seed': SEED, 'groups': groups, 'failures': faults[:50], 'failed': len(faults)}
    # What the kit's results page reads (cinch-ports' README, "Every figure is computed").
    result |= {'suite': "RFC 8949's examples (Appendices A and F), and generated and damaged inputs judged by cbor2", 'passed': sum(g['passed'] for g in groups.values()),
               'total': sum(g['cases'] for g in groups.values()),
               'date': datetime.datetime.now(datetime.UTC).date().isoformat()}
    # The commit of the port that the cases ran on, as the driver gives it to the step.
    if os.environ.get('PORT_COMMIT'):
        result['port_commit'] = os.environ['PORT_COMMIT']
    Path(sys.argv[5]).write_text(json.dumps(result, indent=1) + '\n', encoding='utf-8')
    for name, g in groups.items():
        print(f'{name}: {g["passed"]} of {g["cases"]} passed, {g["accepted"]} accepted as well-formed, differences from cbor2 {g["differences"]}')
    print('\n'.join(faults[:20]))
    sys.exit(1 if faults else 0)


if __name__ == '__main__':
    main()
