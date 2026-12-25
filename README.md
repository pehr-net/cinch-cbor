# cinch-cbor

CBOR (RFC 8949, the Concise Binary Object Representation) in [Cinch](https://github.com/iand675/cinch):
a decoder that takes bytes from outside, refuses what is wrong with them by name, and an encoder
that writes the RFC's deterministic form.

**State: written, not yet compiled.** No claim below is proved and no test has run.

## What it does

| Part | State |
| --- | --- |
| `decode`: one item, indefinite lengths included, with text checked as UTF-8 and a repeated key refused | Written |
| `well-formed`: the check of Appendix C, building nothing | Written |
| `encode`: the core deterministic encoding (section 4.2.1) | Written |
| `decode-deterministic`: only bytes that are exactly what `encode` writes | Written |
| Limits on depth (256 at most), items and input size | Written |
| Called from Rust and Python: `validate`, `check_deterministic`, `to_deterministic` | Written |
| Speed beside ciborium (Rust) and cbor2 | Next |
| Diagnostic notation, what tags mean (dates, bignums), streaming, CDDL | Not planned |

## Choices the RFC leaves open

- **A repeated key is refused**, by `decode` and by `encode`. Keys are the same when their
  deterministic encodings are, so 1 and 1.0 are two keys.
- **A NaN keeps its sign and payload**, in the shortest width that holds them; two different NaNs
  are two items.
- **A tag's content is not looked at.** A bignum small enough for an integer stays a bignum.
- **Keys sort by their encoded bytes**, as RFC 8949 has it, not shorter ones first, as RFC 7049's
  canonical form had it and cbor2's `canonical=True` still does.

## Checks

- `tests/`: each refusal and each limit at its edge, and every binary16 value there and back.
- `conformance/judge.py`: RFC 8949's Appendix A and Appendix F examples, read from the RFC's text,
  then generated inputs written in needlessly long forms, and damaged ones, beside cbor2, a
  second implementation sharing no code with this one.
- `conformance/routes/`: the cases both packages are called with, written by
  `conformance/route-cases.py`.

## Claims to prove

Every access in bounds, no trap reachable, every recursion ending, and depth at most 256 whatever
the input or the caller says (`proofs/parser-check.cinch`); and that a head's parts, an argument's
bytes and a narrowed float give back what was written (`proofs/round-trip-check.cinch`), for one
head or float at a time. That a whole item comes back is tested, not proved. `proofs/false/` holds
versions of each claim that must be refused.

## Licence

Apache-2.0 (`LICENSE`). `NOTICE` names the RFC, cbor2 and what was copied from cinch-protobuf.
