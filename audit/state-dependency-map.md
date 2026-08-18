# Artifact 2 — State-dependency & composition map

The inventory (Artifact 1) is the doors; this is which doors share a room. For each
piece of mutable state: who writes it, who reads-and-trusts it, and the result of
trying to reach the writer before the reader (same tx or across txs), plus the
repetition and boundary cases.

## A. What writes what / what reads what

| State (contract) | Written by | Read-and-trusted by |
|---|---|---|
| `godListings[id]` (Mkt) | postGodListing(ForAddress), buyGod(remove), acceptBidForGod(delete), removeGodListing | buyGod, removeGodListing |
| `godBids[id]` (Mkt) | enterBidForGod, buyGod(delete), acceptBidForGod(delete), withdrawBidForGod(delete) | buyGod, acceptBidForGod, withdrawBidForGod |
| `pendingWithdrawals[a]` (Mkt) | buyGod, acceptBidForGod, enterBidForGod(refund) | withdrawPendingFunds |
| `cumulativeETH` (Staking) | `_distributeRewards` (via buyGod/acceptBid/distributeRewards/receive) | getPendingETHGain → claimEthRewards |
| `userStakes[a]`,`claimedSnapshots[a]` (Staking) | increase/decreaseVirtueStake, claimEthRewards | getPendingETHGain, increase/decrease |
| VIRTUE `balanceOf(Mkt)` (token) | increase/decrease (bypass transfers), external donations | `getTotalVirtueStake` → `_distributeRewards` divisor |
| `stethPrincipalBalance`,`allocatedStethRewards`,`rewardPerGod` (IdolMain) | depositSteth, getVirtue, updateRewardPerGod, `_claimEthRewards` | getPending/updateRewardPerGod/`_beforeTokenTransfer` |
| `claimedSnapshots[a]` (IdolMain) | `_beforeTokenTransfer`, `_claimEthRewards` | getPendingStethReward |
| `bondedSteth` (VirtueToken) | incrementBondedSteth (from getVirtue) | virtueBondCum → getVirtueBondAmt |
| `merkleRoot`,`alreadyClaimed[a]` (Refund) | setMerkleRoot(owner), claimRefund | claimRefund |
| stETH `balanceOf(IdolMain)` (external) | Lido rebasing, transfers in/out | updateRewardPerGod, currentUpdateReward |

## B. Compositions examined (writer-before-reader), and outcome

1. **enterBid → (accept via safeTransferFrom callback) → withdrawBid.**  Reader
   `acceptBidForGod` trusts the in-memory `existingBid` while the storage `godBids[id]`
   is still live during the ERC-721 receiver callback. Attacker reaches the writer
   (`withdrawBidForGod` deletes the bid *and* pays it) *before* the reader finishes
   crediting proceeds → **double-spend = Finding 1.** Gated today by
   `onlyAllowedContracts` (recipient must be a code-running contract).

2. **buyGod → (safeTransferFrom callback) → re-enter buyGod (same god).**  Reader
   `buyGod` trusts `listing.seller == idolMain.ownerOf(id)`. After the transfer the
   owner is the buyer, so the re-entrant check **fails** → same-god re-entry closed.
   (Cross-god / withdrawBid re-entry during a buyGod callback is the Finding-1 family.)

3. **buyGod/acceptBid `_distributeRewards` divisor vs. stake change in the callback.**
   During the recipient callback the attacker can `increase/decreaseVirtueStake` to
   move `getTotalVirtueStake()` right before `_distributeRewards` divides by it.
   Worked the arithmetic: total distributed = the royalty they themselves paid;
   shrinking the divisor raises `cumulativeETH` but over fewer tokens, and inflating it
   dilutes their own capture — bounded by the royalty they funded. No net gain;
   worst case strands dust. Not profitable.

4. **increaseVirtueStake ↔ cumulativeETH ↔ claimEthRewards (stake-then-harvest).**
   New/increased stake sets `claimedSnapshots = cumulativeETH` (increase path) or
   claims first, so a staker never captures rewards booked before their stake.
   Staking large right before a distribution and unstaking after is the *intended*
   pro-rata mechanic and scales with the attacker's own capital → excluded by the
   economic bar. No disproportionate edge.

5. **decreaseVirtueStake solvency.**  `balance(VIRTUE) ≥ Σ userStakes` invariant:
   VIRTUE leaves only through decrease (which decrements the caller's own stake);
   donations only add. So full/partial unstake is always backed. No under-collateral
   claim. Reentry into decrease during its own `claimEthRewards` is blocked (`nonRe`).

6. **depositSteth → updateRewardPerGod → claimEthRewards (IdolMain).**  `depositSteth`
   only raises `stethPrincipalBalance` with the caller's own stETH, which *reduces*
   computed `newRewards`. There is no writer an attacker can use to *lower* principal
   or *raise* `rewardPerGod` beyond genuine rebasing surplus (permissionless anyway).
   `_beforeTokenTransfer` snapshots both parties on every transfer, so "buy god →
   trigger update → claim" gives a new holder `snapshot == rewardPerGod` (zero
   back-reward). No cross-tx harvest.

7. **updateRewardPerGod repetition (split the surplus).**  Computed: after one call,
   `stethBal − (principal+allocated)` evaluates to 0, so a second call finds no
   surplus. N calls ≯ 1 call. The ≤1% caller tip is taken once. No split profit.

8. **getVirtue repetition / boundary (bonding curve).**  `getVirtueBondAmt(Δ) =
   cum(bonded) − cum(bonded+Δ)`. Splitting Δ into pieces telescopes to the identical
   total; the only difference is per-call truncation `< ~1 wei` VIRTUE (slope/1e9 ≈
   hundreds, divided out to sub-wei). Boundary slices (index 0 at `start_x=0`, the
   flat tail slices 17–18 returning 0 for huge inputs) were checked: monotonic,
   bounded by the remaining pool, `require(index>0)` guards the low end. No
   split/boundary profit; `_minVirtue` bounds caller slippage.

9. **claimTeamIdol / claimEthRewards(external) as "unglamorous" harvesters.**  Both
   pay only the rightful destination (immutable team wallet; the god owner with
   balance>0). Neither lets `msg.sender` redirect funds. Cleared.

10. **claimRefund repetition / reentry.**  `alreadyClaimed[to]` set before `sendValue`;
    per-address once; reentry with a different in-tree leaf pays that address's own
    entitlement. No compounding.

11. **Cross-contract: VIRTUE `transferFrom` bypass reachable from staking.**  The bypass
    fires only when `msg.sender == idolMarketAddress` (the marketplace contract).
    Every marketplace call site uses `from = msg.sender` or `from = this`; there is no
    marketplace function that calls `transferFrom` with an attacker-chosen `from`. So
    the "separate contract that can move the token" power is real but has no
    attacker-reachable arbitrary-`from` sink in the deployed code.

12. **ERC-721 receiver callback reachability (the gate on #1/#2).**  Traced through
    OZ `_transfer`/`_safeTransfer`: `_beforeTokenTransfer` (with `onlyAllowedContracts`)
    runs *before* `_checkOnERC721Received`. Under `allowAllContracts=false` a
    non-whitelisted contract recipient reverts pre-callback, an EOA gets no callback,
    and a mid-construction recipient bypasses the whitelist but also gets no callback
    (`isContract==false` on both checks). Hence Finding 1 is inert until
    `allowAllContracts=true` or an attacker-usable contract is whitelisted.

## C. Boundary / epoch cases
- No time/epoch accumulator gates value transfer (the only time gate is the 365-day
  god lock in `_beforeTokenTransfer`, already expired 2023-03-01; it blocks transfers,
  never releases funds).
- `totalSupply()` (IdolMain reward divisor) is fixed at 9999 (mint over, no burn
  exposed) → no supply-boundary manipulation of `rewardPerGod`.
- stETH rebasing is the one external "boundary": handled by the explicit slashing
  branch in `updateRewardPerGod`; a Lido oracle fault is an external assumption
  (`UNRESOLVED.md`), not an on-chain attacker move.

**Conclusion:** the only composition that breaks a safety invariant is #1/#2
(Finding 1), and it is reachable only under the `allowAllContracts` condition stated
there. All other writer→reader pairs, repetitions, and boundaries were reached and
found non-profitable for an unprivileged actor.
