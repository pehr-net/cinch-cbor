# cinch-cbor

CBOR (RFC 8949, the Concise Binary Object Representation) in [Cinch](https://github.com/iand675/cinch):
a decoder that takes bytes from outside, refuses what is wrong with them by name, and an encoder
that writes the RFC's deterministic form.

## Status

As of 2026-12-25 the library, and its functions for Rust and Python, compile with the compiler built from
Cinch's source at dd48b4847, and its 81 tests by hand pass. **Don't call it from Rust or Python yet:
`to_deterministic` crashes the calling program on a long map.** On a thread with a 2 MiB stack, Rust answered 74 of
the 85 cases in `conformance/routes/` and then ran out of stack on a map of 150,000 entries out of order; Python
crashed too, before it gave any answer. The cause is not found yet. `validate` accepts the same map, so the encoder
(`cbor/encode.cinch`) or its sort is the likely place, and a Cinch program that encodes long maps should beware too.

The comparison with the RFC's own examples and with cbor2 (Checks, below) has not run, no claim is proved,
and nothing has been timed.

## What it does

| Part | State |
| --- | --- |
| `decode`: one item, indefinite lengths included, with text checked as UTF-8 and a repeated key refused | Tested by hand |
| `well-formed`: whether the bytes are one well-formed item, building nothing | Tested by hand |
| `encode`: the core deterministic encoding (section 4.2.1) | Tested by hand; crashes on a long map (Status) |
| `decode-deterministic`: only bytes that are exactly what `encode` writes | Tested by hand; uses `encode` |
| Limits on depth (256 at most), items and input size | Tested by hand |
| Called from Rust and Python: `validate`, `check_deterministic`, `to_deterministic` | Built; not every case passes (Status) |
| Speed beside ciborium (Rust) and cbor2 | Next |
| Diagnostic notation, what tags mean (dates, bignums), streaming, CDDL | Not planned |

## Well-formed and valid

The RFC keeps two questions apart (section 5.3), and so do the refusals (`cbor/item.cinch`):

| Codes | Meaning | `well-formed` | `decode`, `validate` |
| --- | --- | --- | --- |
| 1 to 8 | The bytes are not well-formed | refuses | refuse |
| 9, 10 | Well-formed and not valid: text that is not UTF-8, a key twice (section 5.3.1) | accepts | refuse |
| 11 to 13 | Past a limit the caller set | refuses | refuse |
| 14 | Valid, and not the deterministic encoding | not asked | only `decode-deterministic` refuses |

## Choices the RFC leaves open

- **A repeated key is refused**, by `decode` and by `encode`. Keys are the same when their
  deterministic encodings are, so 1 and 1.0 are two keys.
- **A NaN keeps its sign and payload**, in the shortest width that holds them (section 4.2.2 leaves
  this to the protocol). Two different NaNs are two items, with two encodings, and may be two keys
  of one map. That is what lets the deterministic form be one encoding per item with no exception:
  if every NaN became `f97e00`, inputs holding different NaNs would decode to items whose
  encodings agree, and `decode-deterministic` would have to refuse all of them but one.
- **A decoded map is in the order of its keys**, not the input's, which the RFC gives no meaning
  (section 5.6).
- **A tag's content is not looked at.** A bignum small enough for an integer stays a bignum.
- **Keys sort by their encoded bytes**, as RFC 8949 has it, not shorter ones first, as RFC 7049's
  canonical form had it and cbor2's `canonical=True` still does.

## Where cbor2 answers differently

cbor2 6.1.5 is the second implementation. Its defaults differ from this library on purpose, and
the judge sets options so that each question is asked alone:

| Difference | What decides it | What the judge does |
| --- | --- | --- |
| cbor2 takes a repeated key by default | Section 5.6: such a map is not valid, and a decoder may refuse it | Asks with `allow_duplicate_keys=False` |
| cbor2 has 1, 1.0 and true as one key, and two equal NaNs as two, which is Python's equality | Section 5.6.1: different types are different keys | Counts each case by name in the result |
| cbor2 refuses a tag whose content does not suit it, such as a date that is a number | Section 5.3.2: tag validity is a matter apart, which this library does not look at | Has cbor2 hand tag content back as it is |
| cbor2's `loads` leaves bytes after the item unread | Section 5.1 leaves it to the application; here they are refused (code 2) | Tests where cbor2 stopped |
| cbor2's `canonical=True` sorts shorter keys first | Section 4.2.1 has the bytewise order; 4.2.3 describes the older one | Sorts the expected keys itself |

## Checks

- `tests/`: each refusal and each limit at its edge, every binary16 value there and back, and maps
  made to be slow to sort: 200,000 keys in reverse, and keys nested in keys 255 deep.
- `conformance/judge.py`: RFC 8949's Appendix A and Appendix F examples, read from the RFC's text,
  then generated inputs written in needlessly long forms, and damaged ones, beside cbor2, a
  second implementation sharing no code with this one.
- `conformance/routes/`: the cases both packages are called with, written by
  `conformance/route-cases.py`. Four are long (a million small integers, 150,000 map entries out of
  order, 500,000 chunks, two keys of 300,000 items each), so that each export meets
  500,000 bytes or more that it accepts, on a 2 MiB stack.

## Claims to prove

Every access in bounds, no trap reachable, every recursion in `cbor/` ending, and depth at most 256
whatever the input or the caller says (`proofs/parser-check.cinch`); and that a head's parts, an argument's
bytes and a narrowed float give back what was written (`proofs/round-trip-check.cinch`), for one
head or float at a time. So the round trip is proved for heads and
floats and tested for whole items. The claims assume the stack holds 257 levels of the decoder and
the encoder; an export runs on its caller's stack. `proofs/false/` holds
versions of each claim that must be refused.

## Licence

Apache-2.0 (`LICENSE`). `NOTICE` names the RFC, cbor2 and what was copied from cinch-protobuf.
