# Reproducibility tooling

These are the scripts used to build this repository. They talk to the
Etherscan V2 multichain API (and its JSON-RPC `proxy` module) over HTTPS.

- `es.py`      — Etherscan V2 client: getsourcecode / getabi / getcontractcreation,
                 `eth_getCode` / `eth_call` / `eth_getStorageAt`, account balances,
                 ERC-20 `tokenbalance`. Rate-limited + retrying.
- `save_src.py`— unpacks a verified `getsourcecode` response (single-file, `{...}`
                 or `{{...}}` standard-json) into a real source tree + `_meta.json`.
- `reader.py`  — reads the live immutables / config getters on the two targets.
- `sim.py`     — simulates unprivileged (0x…deadbeef) calls against the authority
                 guards and records revert reasons (see `audit/simulation-results.md`).

Set `ES_KEY` in the environment. Chain id 1 (Ethereum mainnet) throughout.
A decompiler (panoramix / heimdall) was installed and smoke-tested but was
**not needed**: every contract in the graph is source-verified.
