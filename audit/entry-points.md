# Artifact 1 — Complete externally-reachable entry-point enumeration

Built mechanically from source (bespoke functions + the inherited OpenZeppelin
public/external surface that an outside caller can actually reach). For each: the
guard, and a one-line reason it is not exploitable — or a pointer to Finding 1.
`nonRe` = OZ `nonReentrant`. "callback" = forwards gas / can invoke attacker code.

Legend for status: ✅ safe · ⚠️ safe-but-note · ❌ Finding 1.

---

## VirtueToken (VIRTUE ERC-20) — `0x9416bA…b863`  *(no owner/mint/pause)*
| Fn | Vis | Guard | Reason |
|---|---|---|---|
| `transferFrom(from,to,amt)` | ext | override | ✅ If caller==marketplace, does `_transfer` with no allowance — the **bypass**; but only the marketplace *contract* is ever that caller, and it only calls with `from=user(self)`/`from=this`. An EOA calling this gets the normal OZ allowance path. No arbitrary-`from` drain. |
| `transfer / approve / increaseAllowance / decreaseAllowance` | ext | OZ | ✅ Standard ERC-20; move only caller's own tokens/allowance. |
| `burn(amt) / burnFrom(from,amt)` | ext | ERC20Burnable | ✅ Burns caller's tokens / caller's allowance. Reduces attacker's own balance; no effect on others. |
| `incrementBondedSteth(uint)` | ext | `onlyIdolMain` | ✅ Only IdolMain; moves the curve position, no value. Sim-confirmed revert for others. |
| `virtueBondCum / getVirtueBondAmt / balanceOf / allowance / name / symbol / decimals / totalSupply` | view | — | ✅ Read-only. Curve math is telescoping (see state-map, repetition case). |

## IdolMain (IDOL gods ERC-721 + stETH treasury) — `0x439cAc…7094`
| Fn | Vis | Guard | Reason |
|---|---|---|---|
| `mint(to,godId,lock)` | ext | `onlyMintContract` | ✅ Only mint contract; mint is exhausted. Sim-confirmed revert. |
| `setVirtueTokenAddr / setIdolMarketplaceAddr / setBaseURI` | ext | `onlyMintContract` | ✅ Config wiring, mint-contract only. Sim-confirmed reverts. |
| `setUpdateCallerReward` | ext | `onlyOwner` + `≤100` | ✅ Owner only, hard-capped 1%. |
| `whitelistAdd/Remove`, `blacklistAdd/Remove`, `setAllowAllContracts` | ext | `onlyOwner` | ⚠️ Owner only. **`setAllowAllContracts(true)` is the trigger for Finding 1.** |
| `allowGetVirtue` | ext | `onlyOwner` | ✅ One-way enable of bonding; already true. |
| `safeTransferFrom(from,to,id,data)` | ext | override; marketplace skips approval | ⚠️ The marketplace-skips-approval branch is the intended bypass; the ERC-721 receiver callback it triggers is the reentrancy vector of **Finding 1** (gated by `onlyAllowedContracts` today). |
| `transferFrom / safeTransferFrom(3-arg) / approve / setApprovalForAll` | ext | `_isApprovedOrOwner` / `onlyAllowedContracts` | ✅ Standard ERC-721 auth; `approve`/`setApprovalForAll`/transfers to contracts are whitelist-gated. Move only owned/approved gods. |
| `depositSteth(uint)` | pub | none | ⚠️ Anyone can pull *their own* stETH in and raise `stethPrincipalBalance`. Only self-donation / self-griefing; cannot lower principal or extract. |
| `updateRewardPerGod()` | pub | `nonRe` | ✅ Permissionless bookkeeping; caller tip ≤1% of genuine rebasing surplus; one call consumes all surplus (no split edge). |
| `claimEthRewards(user)` | ext | requires `balanceOf(user)>0` | ✅ Pays the rightful `user`; `_claimEthRewards` is `nonRe`; snapshot set before `steth.transfer` (no callback — stETH). |
| `getVirtue(steth,minVirtue)` | pub | `nonRe`, `getVirtueAllowed` | ✅ Pays curve price for VIRTUE; caller must deposit the stETH (`depositSteth`); `_minVirtue` slippage guard; telescoping curve → no split profit. |
| `claimTeamIdol()` | ext | `nonRe` | ✅ Sends accrued `teamRewards` VIRTUE only to the immutable `teamWalletAddress`; caller gets nothing. |
| `currentUpdateReward / getPendingStethReward / royaltyInfo / tokenURI / balanceOf / ownerOf / totalSupply / tokenOfOwnerByIndex …` | view | — | ✅ Read-only. |

## IdolMintContract — `0x7B4b02…dC5e`  *(mint concluded; owner = Treasury Safe)*
| Fn | Vis | Guard | Reason |
|---|---|---|---|
| `mintGods(num)` | ext payable | `whenPublicSaleActive`, `nonRe` | ✅ Supply exhausted (`publicGodsMinted == 9000` cap) → `require` reverts for any `num>0`. Dead. |
| `startPublicSale / setAddressReferences / pausePublicSale / resumePublicSale / mintReservedGods / sendToOfferingRefundContract / swap / swapLido / depositStethIdolMain / setBaseURI / tearDown` | ext | `onlyOwner` (+ `nonRe` on some) | ✅ All owner-only. Sim-confirmed reverts for unprivileged callers. `tearDown` selfdestructs to owner. |
| `getMintPrice / getRemainingSaleTime / getTotalMinted` | view | — | ✅ Read-only. |

## IdolMarketplace — `0x4CE4f4…3bBF`
| Fn | Vis | Guard | Reason |
|---|---|---|---|
| `postGodListing / postGodListingForAddress` | ext | `onlyGodOwner` | ✅ Only current god owner can list; sets a listing struct, no value moved. |
| `removeGodListing` | ext | `msg.sender==listing.seller` | ✅ Only the lister removes; stale listings auto-invalidated by the `seller==ownerOf` check in `buyGod`. |
| `buyGod(godId)` | ext payable | **none** (callback) | ❌ **Finding 1** (ERC-721 receiver callback before listing removal / seller credit). Config-gated today. |
| `acceptBidForGod(godId,minPrice)` | ext | `onlyGodOwner` (**no `nonRe`**, callback) | ❌ **Finding 1** primary vector (reentrant `withdrawBidForGod` double-spend). Config-gated today. |
| `enterBidForGod(godId)` | ext payable | requires higher bid, not-owner | ✅ No ETH send (refunds previous bidder via `pendingWithdrawals` credit) → no reentrancy; conserves the bid bucket. |
| `withdrawBidForGod(godId)` | ext | `nonRe`, `bidder==msg.sender` | ⚠️ Safe in isolation (send-then-delete under lock); its guard is defeated only because the *outer* `acceptBidForGod` holds no lock (Finding 1). |
| `withdrawPendingFunds()` | ext | `nonRe` | ✅ Send-then-delete under lock; it is the sole reader of `pendingWithdrawals[msg.sender]`; any credit gained during a reentrant callback is then wiped by the trailing `delete` (footgun for attacker, not a drain). |

## VirtueStaking (base of the marketplace, same address)
| Fn | Vis | Guard | Reason |
|---|---|---|---|
| `increaseVirtueStake(amt)` | ext | none | ✅ Pulls caller's VIRTUE (via bypass, `from=msg.sender`), claims first if already staked; snapshot set correctly; `extraRewards` empty. |
| `decreaseVirtueStake(amt)` | ext | requires stake>0 | ✅ Unstakes ≤ own `userStakes`; claims first; `balance ≥ Σstakes` invariant holds so always solvent. |
| `claimEthRewards(user)` | pub | `nonRe` | ✅ Snapshot set before `sendValue`; reentry blocked (all re-entry paths route back through this `nonRe` fn). |
| `distributeRewards()` / `receive()` | ext payable | none | ✅ Adds caller's ETH to the pot; divides by total stake (>0 today). Attacker only donates. |
| `claimExtraRewards(user)` | pub | `nonRe` | ✅ Iterates `extraRewards` (empty). If populated, targets are owner-chosen (privileged). |
| `addExtraReward / clearExtraRewards` | ext | `onlyOwner` | ⚠️ Owner (deployer EOA) can inject IRewards hooks called on every stake/unstake — privileged-party power (see `UNRESOLVED.md`), not an unprivileged path. Sim-confirmed revert for others. |
| `setVirtueTokenAddr` | ext | `onlyMintContract` | ✅ Mint-contract only. |
| `getTotalVirtueStake / getUserVirtueStake / getPendingETHGain / extraRewardsLength` | view | — | ✅ Read-only. |

## OfferingRefundContract — `0x2e94c0…E8Ad`
| Fn | Vis | Guard | Reason |
|---|---|---|---|
| `claimRefund(to,amount,proof)` | ext | Merkle proof over `keccak(to,amount)` + `alreadyClaimed[to]` | ✅ Pays only in-tree `to`; `alreadyClaimed` set before `sendValue`; reentry with another leaf pays that rightful recipient. Fixed-width packed leaf → no collision. |
| `setMerkleRoot(root)` | ext | `onlyOwner` | ⚠️ Deployer EOA sets the (off-chain-computed) root — trust boundary in `UNRESOLVED.md`; not an unprivileged surface. |
| `receive()` | ext payable | none | ✅ Accepts ETH; no state beyond balance. |

---

### Coverage statement
Every `public`/`external` function, every `receive`, and every inherited ERC-20/ERC-721
mutator reachable by an outside caller is listed above. Non-view functions total: 6
(VirtueToken incl. inherited) + 15 (IdolMain incl. inherited mutators) + 11
(IdolMintContract) + 7 (IdolMarketplace) + 7 (VirtueStaking) + 2 (OfferingRefund).
Exactly two carry Finding 1; all others are individually closed with the reason given.
