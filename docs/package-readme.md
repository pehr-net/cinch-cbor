# cinch-cbor

Checks CBOR (RFC 8949) from outside, and writes its deterministic encoding, from a library
written in [Cinch](https://github.com/iand675/cinch) and called from Python or Rust as an
ordinary package. The package carries the compiled library, so calling it needs no Cinch
compiler.

Each function takes the bytes, the depth arrays, maps and tags may nest to (256 at most, which
a negative number also means), and the most items to accept, negative for no limit.

## Python

```python
import cinch_cbor

cinch_cbor.validate(data, 32, 10_000)                # None, or raises when data is not one valid item
cinch_cbor.check_deterministic(data, 32, 10_000)     # raises unless it is also in its one deterministic form
same = cinch_cbor.to_deterministic(data, 32, 10_000) # that form, as bytes
```

A refusal raises `cinch_cbor.CinchError`, whose `code` says why.

## Rust

```rust
cinch_cbor::validate(&data, 32, 10_000)?;
let same: Vec<u8> = cinch_cbor::to_deterministic(&data, 32, 10_000)?;
```

The same three functions with the same `code` in `Error`: `to_deterministic` gives
`Result<Vec<u8>, Error>`, the other two `Result<(), Error>`.

## Codes

| code | why the input was refused |
| --- | --- |
| 1 | it ends early |
| 2 | bytes are left after the item |
| 3 | additional information 28 to 30, which is reserved |
| 4 | an integer or a tag of indefinite length |
| 5 | a string of indefinite length holds something other than strings of its own type |
| 6 | a break out of place |
| 7 | a map ends after a key |
| 8 | a simple value below 32 in two bytes |
| 9 | a text string is not UTF-8 |
| 10 | a map has one key twice |
| 11 | nested deeper than the limit |
| 12 | more items than the limit |
| 14 | not the deterministic encoding |

In the RFC's words, codes 1 to 8 mean the bytes are not *well-formed*, and 9 and 10 that they are
well-formed but not *valid*. `validate` refuses both.

## The deterministic encoding

RFC 8949's core deterministic encoding (section 4.2.1): integers, lengths and floats in their
shortest form, no indefinite lengths, and a map's keys in the order of their encoded bytes. That
is not the "canonical" order of the older RFC 7049, which puts shorter keys first. A NaN keeps its
sign and payload.

## Limits

There is no conversion to Python or Rust values, no diagnostic notation and no streaming: a call
takes one whole item. What a tag means is not checked. The built library is for Linux on x86-64.
