# Live configuration state

All values are **live reads against Ethereum mainnet head (2026-08-18)** via
`eth_call` / storage / balance queries. stETH and VIRTUE amounts are shown as
whole tokens (18 decimals) with the raw integer in parentheses where it matters.

The point of this file: the code's correctness depends on these parameters, and
a deployment can be drained by correct code running on incoherent parameters.
Anything that looks inconsistent is flagged **⚑**.

## IdolMain — `0x439cAc149B935AE1d726569800972E1669d17094`

| Parameter | Live value | Notes |
|---|---|---|
| `owner` | `0x82AF…F616` (TreasurySafe, 5-of-8) | privileged role holder |
| `mintContractAddress` (immutable) | `0x7B4b…dC5e` | onlyMintContract authority |
| `marketplaceAddress` | `0x4CE4…3bBF` | NFT transfer bypass + royalty receiver |
| `teamWalletAddress` (immutable) | `0x96030F…Ee2B` (TeamSafe) | VIRTUE team-reward sink |
| `steth` (immutable) | `0xae7ab9…fe84` | canonical Lido stETH |
| `virtueToken` | `0x9416bA…b863` | |
| `allowAllContracts` | **false** | ⚑ whitelist is *enforced* — only whitelisted contracts may hold/receive/approve gods |
| `getVirtueAllowed` | true | stETH→VIRTUE bonding is live |
| `updateCallerReward` | 100 bps (1%) | hard-capped at 1% in `setUpdateCallerReward` |
| `ROYALTY_BPS` (const) | 750 (7.5%) | |
| `deployTime` | 1646180663 = 2022-03-01 23:04:23 UTC | god lock window = deployTime + 365d = **2023-03-01 (expired)** |
| `totalSupply` (gods) | 9999 | note: 9000 public + 999 reserved = 9999 minted (1 short of the 10000 cap) |
| `stethPrincipalBalance` | 2705.366353660779708103 | treasury principal |
| `allocatedStethRewards` | 0.000011608056331753 | unclaimed allocated rewards |
| `rewardPerGod` | 0.043594021984783178 | cumulative stETH/god |
| `teamRewards` | 20.200000000000000035 VIRTUE | accrued, unclaimed |

### stETH treasury reconciliation (healthy)
```
actual stETH balance      = 2705.366365268836
stethPrincipalBalance     = 2705.366353660780
allocatedStethRewards     = 0.000011608056
principal + allocated     = 2705.366365268836   <-- equals actual balance
surplus (updateRewardPerGod would book) ≈ 2 wei
```
Balance == principal + allocated to the wei. Accounting is coherent; there is **no
owner path that withdraws this stETH** — it can only exit as pro-rata god rewards
(`claimEthRewards`) or the ≤1% caller tip on `updateRewardPerGod`.

## VirtueToken (VIRTUE) — `0x9416bA76e88D873050A06e5956A3EBF10386b863`

| Parameter | Live value | Notes |
|---|---|---|
| `name` / `symbol` / `decimals` | Virtue / VIRTUE / 18 | |
| `totalSupply` | 99,989,832.938241475938785022 | started 100,000,000 (10M treasury + 90M bond); **≈10,167 VIRTUE burned** since (ERC20Burnable) |
| `idolMainAddress` (immutable) | `0x439cAc…7094` | onlyIdolMain caller of `incrementBondedSteth` |
| `idolMarketAddress` (immutable) | `0x4CE4…3bBF` | ⚑ **blanket `transferFrom` bypass** — this address moves anyone's VIRTUE with no allowance |
| `bondedSteth` | 455.356353660779708086 | drives bonding-curve price |
| **owner / minter / pauser** | **none** | contract has no admin, no `mint`, no pause — supply is fixed after construction |

### Bonding curve (embedded in bytecode, immutable) ⚑
The 19-slice `bondCurve` is written only in the constructor; there is **no setter**,
so the live pricing curve is permanently the one in the deployed bytecode
(`contracts/VirtueToken/contracts/VirtueToken.sol`). The source comment says the
curve is *"for illustrative purposes, final curve will not be decided until after
the mint"* — but no mechanism exists to change it, so **the "illustrative" curve is
the real, permanent curve**. Pricing at `bondedSteth = 455.356` sits in slice index
6–7 of the curve. An auditor should treat the curve constants as fixed config.

## IdolMintContract — `0x7B4b02372d8e54c1C0454D97F01D85eF203cdC5e`

| Parameter | Live value | Notes |
|---|---|---|
| `owner` | `0x82AF…F616` (TreasurySafe) | |
| `publicSaleStarted` / `addressReferencesSet` | true / true | mint machinery fully wired |
| `publicGodsMinted` | 9000 | = MAX_GODS_TO_MINT(10000) − NUM_RESERVED(1000) |
| `reservedGodsMinted` | 999 | `mintReservedGods` guard is `<` 1000, so 999 is the practical max |
| `godIdOffset` (immutable) | 7829 | keccak(metadataHash, discordHash) % 10000 (see UNRESOLVED) |
| `CURVE_POOL_ADDRESS` (const) | `0xDC2431…7022` | canonical Curve stETH/ETH |
| `LIDO_STAKING_ADDRESS` (const) | `0xae7ab9…fe84` | stETH (submit ETH for stETH) |
| stETH allowance → IdolMain | 2^255−1 (set in `setAddressReferences`) | ⚑ standing max approval; mint contract holds ~0 stETH now |
| `tearDown()` | present (selfdestruct → owner) | contract still has code (not town down); post-Cancun selfdestruct only sends ETH |

## IdolMarketplace / VirtueStaking — `0x4CE4f4c4891876fFc0670BD9a25FCc4597db3bBF`

| Parameter | Live value | Notes |
|---|---|---|
| `owner` | `0x1a8983…aD66` (**deployer EOA**, not the Safe) | ⚑ can `addExtraReward` |
| `mintContractAddress` (immutable) | `0x7B4b…dC5e` | |
| `virtueToken` | `0x9416bA…b863` | |
| `idolMain` (immutable) | `0x439cAc…7094` | |
| `ROYALTY_BPS` (const) | 750 (7.5%) | |
| `extraRewards[]` | **empty (length 0)** | ⚑ but owner (EOA) may push arbitrary IRewards contracts that get called on every stake/unstake/claim |
| `cumulativeETH` | 6305093278607730 (scaled ×1e18/stake) | royalty index |
| VIRTUE staked (balance) | 63,135.143312250664 | |
| ETH held (pendingWithdrawals + dust) | 0.008333333333333333 | |

## OfferingRefundContract — `0x2e94c074d7360dCcf0D7B2891D867b734978E8Ad`

| Parameter | Live value | Notes |
|---|---|---|
| `owner` | `0x1a8983…aD66` (**deployer EOA**) | sets merkle root |
| `merkleRoot` | `0x00f73e1161aded05bdd01f2fca341400afa77673423075ce4ef3a37221d9bd38` | off-chain computed (see UNRESOLVED) |
| ETH held | 11.159236111111202 | withdrawable only via valid merkle proof |

## Curve stETH/ETH pool — `0xDC24316b9AE028F1497c275EB9192a3Ea0f67022`
`coins(0) = ETH (0xEeee…eEeE)`, `coins(1) = stETH`. Canonical steCRV. Only reached
by `IdolMintContract.swap` (owner-only), which is historically a mint-phase action.
