# Distribution notice

The MIT license in `LICENSE` covers the `gsp-gemma-compiler` implementation in
this repository.

The canonical GSP contract package named `upstream_gsp_exact` is an external,
read-only authority. It is intentionally not vendored into the Python wheel or
source distribution. Its own source terms and notices govern that package.
Operators must provision the exact external package and the implementation
verifies its locked `HASH_MANIFEST.csv` digest before contract gates run.

Generated benchmark reports, third-party model weights, Ollama, LM Studio and
other model providers are not relicensed by this notice.
