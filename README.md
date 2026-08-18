# The Idols — audit source map (VIRTUE / IDOL gods)

Chain: **Ethereum mainnet (chainId 1)**. Snapshot of live state: **2026-08-18**.

This repository is the readable form of the on-chain system behind the two targets
handed over by discovery:

- **IdolMain** (the IDOL "gods" NFT + stETH treasury + reward engine) —
  `0x439cAc149B935AE1d726569800972E1669d17094`
- **VirtueToken** (the **VIRTUE** ERC-20 + bonding curve) —
  `0x9416bA76e88D873050A06e5956A3EBF10386b863`

Everything the two targets touch, in both directions, is resolved and saved here as
real, compilable source. **The whole graph is source-verified — there is no
unverified bytecode in the value path**, so this repo is the complete on-chain
picture; the only residual trust is off-chain (custody + off-chain decisions),
enumerated in [`UNRESOLVED.md`](UNRESOLVED.md).

> One-paragraph mental model: users mint **gods** (10k ERC-721) from `IdolMintContract`
> via a dutch auction; ETH raised is converted to **stETH** and parked in `IdolMain`,
> whose rebasing yield is streamed pro-rata to god holders. A fixed-supply **VIRTUE**
> token (100M) is sold from `IdolMain` along a hard-coded **bonding curve** in exchange
> for stETH. `IdolMarketplace` trades gods, taking a 7.5% royalty that it streams to
> **VIRTUE stakers** (staking lives in `VirtueStaking`, which the marketplace inherits).
> `OfferingRefundContract` Merkle-refunds dutch-auction overpayment.

---

## The trust graph

```
                         ┌──────────────────────── AUTHORITIES (upstream) ────────────────────────┐
                         │                                                                         │
   TreasurySafe 5/8 ─────┼── owner ──► IdolMain            Deployer EOA ──── owner ──► IdolMarketplace
   0x82AF…F616           │             IdolMintContract    0x1a8983…aD66              (VirtueStaking)
   (holds treasury:      │                                 (single key!) ── owner ──► OfferingRefundContract
    9.8M VIRTUE,+ETH)    │                                                            (11.16 ETH)
                         │
   TeamSafe 3/5  ── VIRTUE team sink ◄── IdolMain.claimTeamIdol
   0x96030F…Ee2B
                         └─────────────────────────────────────────────────────────────────────────┘

   ┌──────────────────────────────── TARGETS ────────────────────────────────┐
   │                                                                          │
   │   IdolMain (IDOL gods, ERC721)  ◄────────immutable refs────────►  VirtueToken (VIRTUE, ERC20)   │
   │   0x439cAc…7094                                                   0x9416bA…b863                 │
   │    • holds 2,705 stETH treasury                                    • fixed 100M supply, no mint  │
   │    • streams stETH yield to gods                                   • 19-slice bonding curve      │
   │    • holds 89.9M VIRTUE bond pool                                  • marketplace has transferFrom │
   │                                                                       BYPASS over all holders     │
   └──────────────────────────────────────────────────────────────────────────┘
        │ leans on (downstream)                     │
        ▼                                            ▼
   IdolMintContract 0x7B4b…dC5e ──► Curve stETH pool 0xDC2431…7022 (ETH→stETH)
     • dutch-auction mint             ──► Lido stETH 0xae7ab9…fe84 (proxy→impl 0x028271E3…cDb0)
     • OfferingRefundContract 0x2e94c0…E8Ad (Merkle refunds)
   IdolMarketplace 0x4CE4…3bBF ──► inherits VirtueStaking; refs IdolMain, VirtueToken
     • extraRewards[]  (empty; owner-injectable IRewards hooks)
   Safes 0x82AF… / 0x96030F… ──► GnosisSafeProxy → singleton 0xd9Db27…9552 (v1.3.0)
```

Full machine-readable index with every address, role, and file path:
[`addresses.json`](addresses.json).

### Security audit result
A full exploit audit of the five bespoke contracts is in [`audit/findings.md`](audit/findings.md),
backed by a complete entry-point enumeration ([`audit/entry-points.md`](audit/entry-points.md))
and a state-dependency / composition map ([`audit/state-dependency-map.md`](audit/state-dependency-map.md)).
Headline: **one real code-level bug — a reentrancy double-spend in the marketplace's
`acceptBidForGod`/`buyGod` (missing `nonReentrant`) that lets an attacker recover a bid
while it is also paid out as proceeds, draining pooled ETH and taking NFTs for free.**
It is **currently neutralized** by the live `allowAllContracts = false` flag (an attacker
contract cannot receive a god, so the ERC-721 callback never fires) but **becomes
critical the instant that flag is set to `true`** — its constructor default and an
intended owner toggle. No theft path reachable under the current configuration by an
arbitrary attacker was found; every other entry point and composition is individually
cleared in the two artifacts.

### Two directions, resolved
- **Downstream (what the targets lean on):** VirtueToken ↔ IdolMain (mutual immutable
  refs); IdolMain → stETH, marketplace, mint contract, team Safe, treasury Safe;
  IdolMintContract → Curve stETH pool, stETH (Lido submit), OfferingRefundContract;
  IdolMarketplace → IdolMain, VirtueToken, (VirtueStaking base), `extraRewards[]`.
- **Upstream (what holds power over the targets):** the **TreasurySafe** (owner of
  IdolMain + IdolMintContract, and the treasury), the **deployer EOA** (owner of the
  marketplace + refund contract), and two **standing bypasses** on the tokens
  themselves — the marketplace can move **any** holder's VIRTUE and **any** owner's
  god with no approval. All detailed in
  [`state/authority-state.md`](state/authority-state.md).

The graph stops here: the only hard-coded external addresses in the bespoke code are
stETH and the Curve pool, and every setter-supplied address has been chased to a
verified contract or an EOA. This is a small graph, and it is complete.

---

## Where everything lives

| Contract | Address | Source |
|---|---|---|
| **IdolMain** (target) | `0x439cAc…7094` | [`contracts/IdolMain/contracts/IdolMain.sol`](contracts/IdolMain/contracts/IdolMain.sol) |
| **VirtueToken** (target) | `0x9416bA…b863` | [`contracts/VirtueToken/contracts/VirtueToken.sol`](contracts/VirtueToken/contracts/VirtueToken.sol) |
| IdolMintContract | `0x7B4b…dC5e` | [`contracts/IdolMintContract/contracts/IdolMintContract.sol`](contracts/IdolMintContract/contracts/IdolMintContract.sol) |
| IdolMarketplace | `0x4CE4…3bBF` | [`contracts/IdolMarketplace/contracts/IdolMarketplace.sol`](contracts/IdolMarketplace/contracts/IdolMarketplace.sol) |
| VirtueStaking (base of ↑, same addr) | `0x4CE4…3bBF` | [`contracts/IdolMarketplace/contracts/VirtueStaking.sol`](contracts/IdolMarketplace/contracts/VirtueStaking.sol) |
| OfferingRefundContract | `0x2e94c0…E8Ad` | [`contracts/OfferingRefundContract/contracts/OfferingRefundContract.sol`](contracts/OfferingRefundContract/contracts/OfferingRefundContract.sol) |
| stETH (Lido) proxy → impl | `0xae7ab9…fe84` → `0x028271E3…cDb0` | [`contracts/external/stETH_Lido_proxy`](contracts/external/stETH_Lido_proxy) · [`…_impl`](contracts/external/stETH_Lido_impl) |
| Curve stETH/ETH pool | `0xDC2431…7022` | [`contracts/external/CurveStETHPool`](contracts/external/CurveStETHPool) |
| Gnosis Safe singleton v1.3.0 | `0xd9Db27…9552` | [`contracts/external/GnosisSafe_singleton_v1.3.0`](contracts/external/GnosisSafe_singleton_v1.3.0) |
| GnosisSafeProxy (Safe shells) | `0x82AF…F616`, `0x96030F…Ee2B` | [`contracts/external/GnosisSafeProxy`](contracts/external/GnosisSafeProxy) |

Each contract folder is the full standard-json source tree exactly as verified on
Etherscan (its own `@openzeppelin/…` and `hardhat/console.sol` copies included), plus
`_meta.json` (compiler, constructor args, proxy/impl) and `_abi.json`.

---

## What the auditor should walk in already knowing

1. **The most powerful single secret is an EOA, not a multisig.** `0x1a8983…aD66`
   owns the marketplace (can inject `extraRewards` hooks into the staking hot path)
   **and** the refund contract (owns the 11 ETH root). Its key custody is the top
   trust assumption. It *cannot*, however, reach the 2,705 stETH treasury, the 89.9M
   VIRTUE bond pool, or god minting — those need the 5-of-8 TreasurySafe.
2. **Two invisible standing bypasses.** VirtueToken lets the marketplace `transferFrom`
   **anyone's** VIRTUE with no allowance; IdolMain lets the marketplace move **anyone's**
   god with no approval. The deployed marketplace only uses these on coded trade/stake
   paths, but the *rights* are unconditional — a token audit that reads only VirtueToken
   would miss that the marketplace stands above it.
3. **The stETH treasury has no admin exit.** No owner/role can withdraw IdolMain's
   2,705 stETH; it leaves only as pro-rata god rewards. Balances reconcile to the wei.
4. **VIRTUE is fixed-supply with no minter/pauser/owner.** The bonding curve is baked
   into bytecode and immutable, despite a source comment calling it "illustrative."
5. **Everything is verified and the baseline is clean.** Bundled OpenZeppelin is
   byte-identical to v4.5.0; stETH/Curve/Safe are the genuine canonical contracts.

---

## Repository layout
```
README.md                     ← you are here (the map)
addresses.json                ← machine-readable index of every address + file path
contracts/                    ← full verified source of the whole graph
  IdolMain/ VirtueToken/ IdolMintContract/ IdolMarketplace/ OfferingRefundContract/
  external/                   ← stETH (proxy+impl), Curve pool, Safe singleton+proxy
state/
  authority-state.md          ← live roles, Safe owners/thresholds, standing approvals, proxies
  configuration-state.md      ← every live parameter the code's correctness depends on (+ ⚑ flags)
  integrity-checks.md         ← OZ vs v4.5.0 diff, canonical-address confirmations
audit/
  findings.md                 ← SECURITY AUDIT: the exploit analysis + verdict
  entry-points.md             ← Artifact 1: complete externally-reachable entry-point enumeration
  state-dependency-map.md     ← Artifact 2: writer→reader compositions, repetition & boundary cases
  simulation-results.md       ← empirical: every privileged guard reverts for an outsider
UNRESOLVED.md                 ← the off-chain / residual-trust list, with evidence bounds
tools/                        ← the scripts used to build this repo (reproducible)
```

## Reproducing / compiling
- All bespoke contracts are **solc 0.8.9**, optimizer settings per each `_meta.json`.
- The source trees compile as-is under Hardhat/Foundry with OZ import remapping
  `@openzeppelin/=<tree>/@openzeppelin/` (each tree ships its own copy).
- Live reads and the guard simulation are reproducible via [`tools/`](tools/)
  against the Etherscan V2 API (see `tools/README.md`).
