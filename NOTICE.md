# Distribution notice

The MIT license in `LICENSE` covers the `gsp-gemma-compiler` implementation in
this repository.

The canonical GSP contract package is published separately as
[`gsp-spec`](https://github.com/gcatalansc/gsp-spec), tag
`gsp-exact-2026.04.12`. It is an external, read-only authority and is not
vendored into the Python wheel or source distribution. Its own notices assign
CC BY 4.0 to documentation and MIT to schemas, OpenAPI, fixtures and scripts.
Operators must provision that exact snapshot. The implementation verifies the
locked archive SHA256 before extraction and its `HASH_MANIFEST.csv` digest
before contract gates run.

Generated benchmark reports, third-party model weights, Ollama, LM Studio and
other model providers are not relicensed by this notice.
