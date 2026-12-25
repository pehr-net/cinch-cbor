#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["cbor2==6.1.5"]
# ///
"""Write the route cases of cinch-cbor.cinch: conformance/routes/cases.json and the files it names.

    uv run conformance/route-cases.py

Each accepted input is written here in two forms, as it is sent and as the RFC's deterministic
encoding (RFC 8949, section 4.2.1), and cbor2 must read both as the same value. Each refused one
is named by the fault it holds; cbor2 must refuse it too, except where the refusal is a limit or a
rule cbor2 does not apply. Nothing here asks this library.

The long inputs (`long`) are 500,000 bytes to a million of the smallest items CBOR has, each a
file beside cases.json: a loop that kept stack for every item would end a caller's process there,
and on no short case. cbor2 reads each and writes its deterministic form, `NAME-short.bin`.
"""
import hashlib
import json
from pathlib import Path

import cbor2

OUT = Path(__file__).resolve().parent / 'routes'
KEYS = '0a00', '186400', '2000', '617a00', '62616100', '81186400', '812000', 'f400'
SENT = 'a8' + ''.join(KEYS[i] for i in (7, 6, 5, 4, 3, 2, 1, 0))

# name, as sent, its deterministic form
GOOD = (('zero', '00', '00'), ('wide-integer', '1b0000000000000017', '17'), ('largest-negative', '3bffffffffffffffff', '3bffffffffffffffff'),
        ('chunked-bytes', '5f42010243030405ff', '450102030405'), ('chunked-text', '7f6161626263ff', '63616263'),
        ('open-array', '9f01820203ff', '8201820203'), ('key-order', SENT, 'a8' + ''.join(KEYS)), ('tag', 'd90100f6', 'd90100f6'),
        ('double-to-half', 'fb3ff8000000000000', 'f93e00'), ('double-kept', 'fb3ff199999999999a', 'fb3ff199999999999a'), ('nan', 'fb7ff8000000000000', 'f97e00'))

# name, input, code, and whether cbor2 refuses it as well
BAD = (('cut-short', '1900', 1, True), ('length-past-end', '5bffffffffffffffff00', 1, True), ('bytes-left', '0000', 2, False), ('reserved', '1c', 3, True),
       ('open-integer', '1f', 4, True), ('wrong-chunk', '5f6100ff', 5, True), ('stray-break', '81ff', 6, True), ('odd-map', 'bf00ff', 7, True),
       ('simple-in-two-bytes', 'f814', 8, True), ('not-utf8', '61ff', 9, True), ('key-twice', 'a200010002', 10, False))


def long():
    """(name, as sent) of each long input."""
    yield 'long-array', b'\x9a' + (1_000_000).to_bytes(4, 'big') + bytes(i % 24 for i in range(1_000_000))
    # Every 256th key together, so that no run of the sort is long to begin with and all of them interleave.
    keys = [low + high for low in range(256) for high in range(0, 150_000, 256) if low + high < 150_000]
    yield 'long-map', b'\xba' + len(keys).to_bytes(4, 'big') + b''.join(cbor2.dumps(k) + bytes([k % 24]) for k in keys)
    yield 'long-chunks', b'\x7f' + b''.join(b'\x61' + bytes([97 + i % 26]) for i in range(500_000)) + b'\xff'
    # Two keys that differ in their last item alone, the later one first.
    yield 'long-keys', b'\xa2' + b''.join(b'\x9a' + (300_000).to_bytes(4, 'big') + bytes(299_999) + end + b'\xf6' for end in (b'\x01', b'\x00'))


def main():
    cases = []

    def add(name, export, data, limits, answer):
        sent = {'file': data} if data.endswith('.bin') else {'hex': data}
        cases.append({'name': f'{export}/{name}', 'export': export, 'args': [sent, *limits], **answer})

    def gives(b):
        return {'output_len': len(b), 'output_sha256': hashlib.sha256(b).hexdigest()}

    for name, sent, short in GOOD:
        a, b = bytes.fromhex(sent), bytes.fromhex(short)
        if repr(cbor2.loads(b)) != repr(cbor2.loads(a)) and cbor2.loads(b) != cbor2.loads(a):
            raise SystemExit(f'{name}: cbor2 reads the two forms as different values')
        add(name, 'validate', sent, (-1, -1), {'accepted': True})
        add(name, 'to_deterministic', sent, (-1, -1), gives(b))
        add(name, 'check_deterministic', sent, (-1, -1), {'accepted': True} if a == b else {'error': 14})
    for name, data, code, both in BAD:
        try:
            cbor2.loads(bytes.fromhex(data))
            refused = False
        except cbor2.CBORError:
            refused = True
        if refused != both:
            raise SystemExit(f'{name}: cbor2 {"refuses" if refused else "accepts"} it')
        for export in ('validate', 'to_deterministic', 'check_deterministic'):
            add(name, export, data, (-1, -1), {'error': code})
    add('depth-at-limit', 'validate', '8100', (1, -1), {'accepted': True})
    add('depth-past-limit', 'validate', '818100', (1, -1), {'error': 11})
    add('items-at-limit', 'to_deterministic', '820102', (-1, 3), gives(bytes.fromhex('820102')))
    add('items-past-limit', 'to_deterministic', '820102', (-1, 2), {'error': 12})
    OUT.mkdir(parents=True, exist_ok=True)
    for name, sent in long():
        # cbor2 sorts keys by length first (RFC 7049); that is bytewise order too where, as here, a
        # longer key has the larger first byte or all are of one length.
        short = cbor2.dumps(cbor2.loads(sent), canonical=True)
        files = {f'{name}.bin': sent, f'{name}-short.bin': short}
        if sent == short:
            del files[f'{name}-short.bin']
        for file, data in files.items():
            (OUT / file).write_bytes(data)
        add(name, 'validate', f'{name}.bin', (-1, -1), {'accepted': True})
        add(name, 'to_deterministic', f'{name}.bin', (-1, -1), gives(short))
        for file, data in files.items():
            add(file.removesuffix('.bin'), 'check_deterministic', file, (-1, -1), {'accepted': True} if data == short else {'error': 14})
    note = ('DO NOT CHANGE - Autogenerated by conformance/route-cases.py. Edit it instead. Route cases for cinch-cbor.cinch, run from '
            "Rust and Python alike by the kit's exports step (cinch-ports README, m11). The arguments are the input, the depth limit "
            "and the item limit; an error is the code the module's header gives.")
    rows = ',\n'.join('  ' + json.dumps(x) for x in cases)
    (OUT / 'cases.json').write_text(f'{{\n "_": {json.dumps(note)},\n "cases": [\n{rows}\n ]\n}}\n', encoding='utf-8')
    print(f'{len(cases)} cases')


if __name__ == '__main__':
    main()
