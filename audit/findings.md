# The Idols — security audit findings

Scope: the five bespoke contracts — `IdolMain`, `VirtueToken`, `IdolMintContract`,
`IdolMarketplace` (which inherits `VirtueStaking`), `OfferingRefundContract`.
External canonical dependencies (Lido stETH, Curve steCRV, Gnosis Safe) are treated
as trusted per `state/integrity-checks.md`; their behavior is used only where the
bespoke code depends on it.

Adversary model: a hostile, unprivileged, well-resourced actor with many addresses,
flash loans, atomic multi-step and cross-tx sequences, and standards-compliant-but-
hostile tokens/contract-wallets. Privileged-party misuse (Treasury Safe, deployer
EOA) and pure ordering/front-running are out of scope.

Verdict in one line: **one real code-level vulnerability — a reentrancy double-spend
in the marketplace — that is currently neutralized by a live configuration flag
(`allowAllContracts = false`) but becomes fully exploitable the moment that flag is
set to `true` (its constructor default and an intended, owner-toggleable mode).** No
theft path was found that works under the current configuration by an arbitrary
attacker; the completeness pass and the composition pass are both recorded in
`audit/entry-points.md` and `audit/state-dependency-map.md`.

---

## FINDING 1 (High, latent / config-gated) — Reentrancy double-spend in `IdolMarketplace.acceptBidForGod` (and `buyGod`) drains pooled ETH and yields NFTs for free

### Where
`contracts/IdolMarketplace/contracts/IdolMarketplace.sol`
- `acceptBidForGod` (L172) and `buyGod` (L104) are `external`/`payable` with **no
  `nonReentrant`** guard.
- Both call `idolMain.safeTransferFrom(...)` to a **counterparty-controlled recipient**
  *before* they finish updating their own accounting.
- `withdrawBidForGod` (L196) refunds a bid and is itself `nonReentrant`, but its guard
  is useless here because the outer `acceptBidForGod` holds no lock.

### The broken invariant
Each bid's ETH must be paid out exactly once: either refunded to the bidder
(`withdrawBidForGod`) **or** converted into seller-proceeds + staker-royalty
(`acceptBidForGod`) — never both. `acceptBidForGod` performs the conversion using an
in-memory copy of the bid while the *storage* bid is still live during an external
callback, so both payouts can be taken in one transaction.

### Exploit path
Preconditions: `allowAllContracts == true` on `IdolMain` (see "Reachability"), and
the marketplace holds some ETH belonging to other users (other locked bids, pending
withdrawals, or undistributed staking royalties). Attacker controls address `S`
(owns a cheap god `G`, reusable) and a contract `Bd` (the bidder, implements
`onERC721Received`).

```
1. Bd.enterBidForGod(G) { value: V }         // contract holds V for this bid
2. S.acceptBidForGod(G, 0):
     existingBid = {bidder: Bd, value: V}     // MEMORY copy
     idolMain.safeTransferFrom(S, Bd, G)      // god -> Bd; fires Bd.onERC721Received
        └─ REENTER Bd → withdrawBidForGod(G):
              require(godBids[G].bidder == Bd) // still true (storage bid live)
              sendValue(Bd, V)                 // <-- V paid out (refund)
              delete godBids[G]
     // control returns to acceptBidForGod, which continues on the memory copy:
     delete godListings[G]
     saleAmount = existingBid.value = V        // still V
     delete godBids[G]                         // no-op
     pendingWithdrawals[S] += V*0.925          // <-- V*0.925 paid out again (proceeds)
     _distributeRewards(V*0.075)               // <-- V*0.075 booked to stakers
3. S.withdrawPendingFunds()                     // pull V*0.925
```

Numeric trace (contract starts with `B_other` ETH of other users' funds):
```
balance after enterBid                 = B_other + V
after reentrant withdrawBidForGod (-V) = B_other
booked obligations created by accept   : seller +0.925V , stakers +0.075V   (= +V)
attacker cash flow                     : -V (bid) +V (withdrawBid) +0.925V (proceeds) = +0.925V
contract net                           : -0.925V drawn from B_other (+ 0.075V owed to stakers, unbacked)
```
Attacker nets **+0.925 V per iteration**, the god returns to attacker control (S↔Bd),
and the 5 ETH… i.e. the bid V is fully recovered — so profit is independent of the
attacker's own capital and repeats until the marketplace's ETH is exhausted. If the
"seller" is an honest victim who accepts the attacker's bid, the attacker instead
walks away with the **victim's god for free** (bid clawed back) while the victim's
proceeds are paid from other users' ETH — an unauthorized-access theft regardless of
amount.

`buyGod` (L104) has the same shape (external ERC-721 callback before
`_removeGodListing` and before crediting the seller). Same-god re-entry into `buyGod`
is self-defeating (the `listing.seller == ownerOf` check fails once the god has
moved), but the buyer callback can still re-enter `withdrawBidForGod`/other gods'
flows; the clean, general drain is the `acceptBidForGod` path above. Both functions
need the fix.

### Why the existing protections don't stop it
- `withdrawBidForGod` **is** `nonReentrant`, but `acceptBidForGod`/`buyGod` are not, so
  no lock is held when the callback re-enters — the guard never trips.
- `IdolMain._claimEthRewards` (called inside `_beforeTokenTransfer`) uses IdolMain's
  *own, separate* ReentrancyGuard, which has already exited by the time
  `_checkOnERC721Received` fires, so it does not protect the marketplace.
- The memory copy of `existingBid` deliberately survives the storage `delete`, which
  is exactly what lets the second payout use the original value.

### Reachability — why it is NOT exploitable right now, and what flips it
The callback only fires if the god's **recipient is a contract that runs code on
receipt**. `IdolMain._beforeTokenTransfer` is guarded by
`onlyAllowedContracts(_to)`:
```solidity
if (Address.isContract(_addr)) {
  if (!allowAllContracts) require(contractWhitelist[_addr], "…whitelisted…");
  else                    require(!contractBlacklist[_addr], "…blacklisted…");
}
```
Live state (2026-08-18): **`allowAllContracts == false`**, and the marketplace / a
sampled attacker address are **not** whitelisted. Consequences:
- Recipient = EOA → no code → no `onERC721Received` → no reentrancy.
- Recipient = already-deployed non-whitelisted contract → `_beforeTokenTransfer`
  **reverts** before any transfer/callback.
- Recipient = contract still in its constructor → `isContract` is false so the
  whitelist is bypassed, **but** OZ `_checkOnERC721Received` also sees `isContract ==
  false` and skips the callback → still no reentrancy.

So under the current configuration an arbitrary attacker cannot obtain the callback,
and the exploit is blocked. **It becomes live and critical if `allowAllContracts` is
set to `true`** — which is (a) the value set in `IdolMain`'s constructor, and (b) an
intended operational toggle (`setAllowAllContracts`, whose stated purpose is to let
contracts interact with gods, e.g. contract wallets / partner protocols). An owner
flipping that flag for an unrelated reason has no on-its-face signal that it unlocks a
marketplace drain — the coupling between an NFT-holder policy flag and marketplace
reentrancy safety is invisible. It would **also** be exploitable today, without
touching the flag, if any *attacker-usable* contract (a generic forwarder/multicall,
a hookable wallet) is present in `contractWhitelist` — which I could not fully rule
out (see Assumptions: the whitelist is not enumerable from chain, as `whitelistAdd`
emits no event).

### Minimal fix
Add `nonReentrant` to `buyGod` and `acceptBidForGod`, and reorder to
checks-effects-interactions: in `acceptBidForGod`, `delete godBids[_godId]` and
`delete godListings[_godId]` **before** `idolMain.safeTransferFrom`; in `buyGod`,
`_removeGodListing` and credit `pendingWithdrawals[seller]` before the transfer.
Either the guard or the reordering alone closes this specific double-spend; doing both
is the robust fix and also protects the other reachable callbacks.

---

## No other exploitable finding under the current configuration

The full entry-point enumeration (`audit/entry-points.md`) and the state-dependency /
composition analysis (`audit/state-dependency-map.md`) did not surface a second
vulnerability that a config-independent, unprivileged attacker can realize. The items
below were examined closely and **cleared**, with the reason each fails to be a
finding — recorded so the negative result is checkable rather than assumed.

- **Bonding curve `getVirtue` split/repeat (VirtueToken).** `getVirtueBondAmt` is a
  telescoping difference `cum(bonded) − cum(bonded+Δ)`; summing N sub-purchases equals
  one purchase of the same total exactly, modulo per-call integer truncation of
  `< ~1 wei` VIRTUE. Splitting to profit needs ~10^18 calls to net one token —
  economically impossible. No repetition edge.
- **Staking reward math (VirtueStaking).** `_distributeRewards` divides by the *live*
  VIRTUE balance and per-user claims multiply by tracked `userStakes`. The invariant
  `balance ≥ Σ userStakes` holds (VIRTUE only leaves via `decreaseVirtueStake`, which
  decrements the staker's own entry), so no one can claim more than their share.
  Donations of VIRTUE only dilute the donor. The VIRTUE `transferFrom` bypass is
  usable only by the marketplace *contract*, and only on `from = msg.sender` /
  `from = this` paths — an unprivileged EOA cannot invoke it. Snapshot bookkeeping
  (`claimedSnapshots`) resets correctly on stake/unstake; reentrant re-claims are
  blocked because `claimEthRewards` is `nonReentrant` and the increase/decrease paths
  route back through it.
- **IdolMain stETH reward engine.** No role can withdraw treasury stETH; it leaves
  only as pro-rata god rewards (`_claimEthRewards`) plus the ≤1% `updateRewardPerGod`
  caller tip. Splitting `updateRewardPerGod` is not profitable — one call consumes the
  entire surplus (post-call surplus computes to 0). `depositSteth` is public but only
  lets a caller *donate* stETH / inflate principal (self-harm); nothing lets an
  attacker reduce principal or force the slashing branch. Reward snapshots are set on
  every transfer via `_beforeTokenTransfer`, closing the buy-before / claim-after race
  (a new holder's snapshot equals the current `rewardPerGod`, so no back-rewards).
- **`OfferingRefundContract.claimRefund`.** Merkle-gated on `keccak(_to,_refundAmount)`
  (fixed-width packed, no ambiguity), `alreadyClaimed[_to]` set before `sendValue`,
  funds go to the in-tree `_to`. Reentry with a different in-tree `_to'` merely pays
  that rightful recipient. The root itself is an off-chain-trusted, owner-set value
  (see Assumptions), not an unprivileged-attacker surface.
- **No hardcoded signer / secret.** No bespoke contract uses `ecrecover`, a hash
  preimage, or a stored password as a value gate; a scan of the sources found zero
  32-byte secret literals, and the only bytecode-embedded constant of note
  (`godIdOffset = 7829`, an immutable) is public and non-authorizing. The "signer key
  in bytecode" class does not apply here.
- **Configuration coherence.** `updateCallerReward = 100` (≤ hard cap 100),
  `ROYALTY_BPS = 750` consistent across IdolMain and the marketplace, `allowGetVirtue
  = true`, mint exhausted (9000+999), stETH treasury reconciles to the wei. No
  parameter value makes a guard vacuous or an accounting assumption false — except the
  `allowAllContracts` coupling that is Finding 1.

### Liveness / robustness notes (not vulnerabilities)
- `_distributeRewards` divides by `getTotalVirtueStake()`; if VIRTUE staked ever
  reaches 0, `buyGod`/`acceptBidForGod` revert (DoS). An attacker cannot force *others*
  to unstake, so this is not attacker-controllable today (63,135 VIRTUE staked).
- Contracts can hold gods despite `allowAllContracts = false` by receiving during
  their own constructor (`isContract == false`), bypassing the whitelist — but they
  get no callback, so this is a policy gap, not a value path.
- ETH force-fed via `selfdestruct` bypasses `receive()` and is stranded (unattributed
  to any staker); it is the sender's loss.

---

## Assumptions and boundaries (conclusions that change if these are wrong)
- **`contractWhitelist` is not enumerable from chain** (`whitelistAdd` emits no event).
  I verified specific addresses are unlisted but cannot prove no attacker-usable
  contract is whitelisted. If one is, Finding 1 is exploitable **today** without any
  config change.
- **Off-chain components** — the `OfferingRefundContract` Merkle root and the deployer
  EOA's key custody — are trust assumptions detailed in `UNRESOLVED.md`; they are not
  unprivileged-attacker surfaces but they do bound overall safety.
- **External canonical contracts** (stETH rebasing/slashing, Curve, Safe) are assumed
  to behave per their audited implementations; IdolMain explicitly handles the stETH
  balance-decrease (slashing) case, but a Lido oracle fault would still mis-drive
  reward accounting.
