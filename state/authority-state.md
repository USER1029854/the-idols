# Live authority state

Who actually holds power over this system right now (live reads, 2026-08-18).
This is the "what can drain it without being it" view: every privileged role,
standing approval, and upgrade/config switch that a human still controls.

## The two roots of authority

### 1. TreasurySafe — `0x82AF9d2Ea81810582657f6DC04B1d7d0D573F616`
- Gnosis Safe **v1.3.0**, proxy → singleton `0xd9Db27…9552`.
- **Threshold 5-of-8**, nonce 165 (actively used).
- Owners (8):
  - `0x806f7FB8F32464aB962D632D06159f60e03FfE92`
  - `0xb4DaA5124033ad06491dd802B3d059C28eEE5c51`
  - `0x2CF8AAaB48e36500827beDfC703270bA984Bd3ed`
  - `0xf41bF89ceC522E6755C3FEfC682A0804A7C225c8`
  - `0x82c0909b82a64A0F7980823c4B33C7aC4a24a991`
  - `0xbA99A2adcF06196959a7e22f1847c5d5488FbC1e`
  - `0x20bbc0aBff00927859024C51ae674d8B168AdF54`
  - `0x6dbe7534a111a05179005F4950DEfe66004eAe2b`
- **Powers (as `owner` of IdolMain and IdolMintContract):**
  - IdolMain: `allowGetVirtue`, `setUpdateCallerReward` (≤1%), `whitelistAdd/Remove`,
    `blacklistAdd/Remove`, `setAllowAllContracts`. Because `allowAllContracts=false`,
    the Safe's whitelist is the gate on **which contracts may ever hold/receive a god**
    — a live, enforced control (an unwhitelisted contract cannot receive a god, which
    also means it governs which contracts the marketplace escrow can interact with).
  - IdolMintContract: `mintReservedGods` (≤999 reserved gods), `startPublicSale`,
    `pause/resumePublicSale`, `swap`/`swapLido`/`depositStethIdolMain`,
    `sendToOfferingRefundContract`, `setBaseURI`, `tearDown` (selfdestruct the mint
    contract). (Note: the refund Merkle root is set on OfferingRefundContract by the
    deployer EOA, not by this Safe.)
  - **Holds the treasury:** 9,795,200.23 VIRTUE + 5.9998 ETH + 0.0292 stETH.
- **Cannot:** withdraw IdolMain's 2705 stETH treasury (no such function exists),
  mint VIRTUE (no minter), or move users' VIRTUE (no bypass — that is the marketplace).

### 2. Deployer EOA — `0x1a898355C4939e1e4b15330D4Da1FC028a8DAD66`
- **Externally-owned account (single key), not a multisig.**
- Deployed **all five** bespoke contracts (IdolMain, VirtueToken, IdolMintContract,
  IdolMarketplace, OfferingRefundContract).
- **Still directly owns two live contracts:**
  - **IdolMarketplace/VirtueStaking** (`owner`): `addExtraReward(addr)` /
    `clearExtraRewards`. Any address pushed here is invoked as
    `IRewards.increaseStake/decreaseStake/claimRewards` **inside every user
    stake/unstake/claim** — i.e. this key can insert arbitrary code into the hot path
    of the staking contract that holds 63,135 VIRTUE. (Array is empty today.)
  - **OfferingRefundContract** (`owner`): `setMerkleRoot(bytes32)`. The root is the
    *only* gate on the 11.16 ETH held there; this key can set a root whose leaves pay
    that ETH to any address. `claimRefund` has no owner check but is fully bounded by
    whatever root this key sets.
- Holds 2.03 ETH.
- **Trust note:** this is the highest-leverage single key in the system. It is not a
  Safe. Its custody is off-chain and unknowable from the chain — see UNRESOLVED.

### 3. TeamSafe — `0x96030FAC0c69796df46dA4a2ba5a942a04A3Ee2B`
- Gnosis Safe v1.3.0, proxy → singleton `0xd9Db27…9552`.
- **Threshold 3-of-5**, nonce 16.
- Owners (5): `0x806f7FB8…FE92`, `0x6dbe7534…Ae2b`, `0xf41bF89c…25c8`,
  `0x82c0909b…a991`, `0xb4DaA512…5c51` (a subset of the TreasurySafe owner set).
- **Power:** destination of `IdolMain.claimTeamIdol()` VIRTUE (anyone may call the
  function; funds can only go here). Holds 4,423.46 VIRTUE. No protocol role beyond
  being the hard-coded team sink (`teamWalletAddress` is immutable).

## Standing approvals / bypasses (the non-obvious authority)

| Grantor | Grantee | Right | Live? |
|---|---|---|---|
| **Every VIRTUE holder** | Marketplace `0x4CE4…3bBF` | `transferFrom` with **no allowance** (VirtueToken override) | yes, permanent (immutable `idolMarketAddress`). In deployed code only the stake/unstake paths use it, but the right itself is unconditional on the token. |
| **Every god (NFT) owner** | Marketplace `0x4CE4…3bBF` | `safeTransferFrom` with **no approval** (IdolMain override) | yes; used by `buyGod`/`acceptBidForGod` |
| IdolMintContract | IdolMain | stETH allowance `2^255−1` | yes; mint contract holds ~0 stETH |

## Proxy / upgrade targets

| Address | Kind | Points to | Upgrade controller |
|---|---|---|---|
| stETH `0xae7ab9…fe84` | Aragon `AppProxyUpgradeable` | impl `0x028271E3…cDb0` (Lido) | Lido DAO (Aragon Kernel/ACL) — external, canonical |
| TreasurySafe `0x82AF…F616` | GnosisSafeProxy | singleton `0xd9Db27…9552` | the Safe owners themselves |
| TeamSafe `0x96030F…Ee2B` | GnosisSafeProxy | singleton `0xd9Db27…9552` | the Safe owners themselves |

The five bespoke contracts are **not** proxies — no upgradeability, no delegatecall
into mutable logic (only `Address.functionDelegateCall` exists unused inside OZ's
`Address` library; no bespoke contract calls it).

## Pause / lifecycle state
- Mint: `publicSaleStarted=true`, not paused; supply effectively exhausted
  (9000/9000 public, 999/999 reserved). Mint contract is **not** torn down.
- Bonding: `getVirtueAllowed=true` (live).
- No pause switch exists on VirtueToken, IdolMain rewards, or the marketplace.
