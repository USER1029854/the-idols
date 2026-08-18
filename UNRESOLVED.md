# Unresolved / residual trust

**Read this first.** The on-chain graph is fully recovered and 100% source-verified:
there is **no unverified bytecode, no unreadable proxy implementation, and no hidden
on-chain contract** anywhere in the value path (see `state/integrity-checks.md`).
So nothing here is an *opaque-contract* blocker. What remains unresolved is the
category the chain cannot show you: **off-chain custody and off-chain decisions**.
Each item below says what it controls, what it would hide if it went wrong, and the
on-chain evidence that bounds it.

---

## 1. Deployer-EOA key custody — the single highest-leverage secret ⚑⚑
**`0x1a898355C4939e1e4b15330D4Da1FC028a8DAD66` (a plain EOA, not a multisig).**

It is the live `owner` of **two** contracts at once:
- **IdolMarketplace/VirtueStaking** → `addExtraReward(addr)`. Anything added is called
  as `IRewards.increaseStake / decreaseStake / claimRewards` **inside every user
  stake, unstake, and claim**. This key can therefore insert arbitrary external code
  into the hot path of the contract that custodies **63,135 VIRTUE** of user stake
  (and mediates ETH royalty payouts). `extraRewards` is **empty right now**, so the
  capability is latent, not active.
- **OfferingRefundContract** → `setMerkleRoot(bytes32)`, the sole gate on the
  **11.16 ETH** still held there.

- **What it hides:** whether that private key is held safely (hardware wallet, single
  laptop, shared, already leaked). The chain cannot tell you. If compromised, the
  attacker inherits both powers above.
- **What bounds it (evidence):** this key **cannot** reach the big pools — it is *not*
  an owner of IdolMain or IdolMintContract (those are the 5-of-8 TreasurySafe), so it
  cannot touch the **2,705 stETH** treasury, the **89.9M VIRTUE** bond pool, or god
  minting. Its blast radius is the staking path + the marketplace's own balances +
  the 11 ETH refund pot. Contrast the classic "separate contract with a secret key
  that could sell the token cheaply": here the analogous separate authority (this
  EOA + the marketplace's blanket VIRTUE `transferFrom` bypass) **exists**, but the
  deployed marketplace code exposes no "sell cheap"/arbitrary-transfer entrypoint —
  the bypass is only exercised by the staking in/out paths. An auditor should still
  treat this key as the primary trust assumption of the whole system.

## 2. OfferingRefundContract Merkle root — an off-chain distribution decision ⚑
The eligible `(address, refundAmount)` leaves are computed **off-chain** (dutch-auction
overpayment) and committed as a single 32-byte root; `claimRefund` trusts whatever
root the owner set.
- **What it hides:** whether the committed root reflects a fair refund vs. an arbitrary
  distribution; and future re-commitment (the owner can overwrite the root at any
  time to redirect the remaining ETH).
- **What bounds it (evidence):** on-chain history shows `setMerkleRoot` was called
  **exactly once**, at block **14328673** (~2022-03-05), to the current root
  `0x00f73e11…9bd38`, and **never changed since**. ~**936 ETH** flowed in from the
  mint contract and ~**895+ ETH** was paid out across **~198 `claimRefund` calls**;
  **11.16 ETH** remains unclaimed. The historical record is consistent with an
  honest, one-shot commitment. Residual: the EOA is still owner and *could* set a new
  root, but only the remaining 11.16 ETH is at stake.

## 3. `godIdOffset` seed — off-chain-chosen mint randomness (historical)
`godIdOffset = keccak256(metadataHash, discordGeneratedHash) % 10000`; both inputs
were chosen off-chain by the team before the mint. Live value **7829**.
- **What it hides:** whether the team could have ground the two hashes to land a
  chosen offset — which, combined with the 999 owner-minted "reserved" gods, could
  have let them steer rare god IDs to themselves.
- **What bounds it (evidence):** the mint is **complete and immutable** now
  (9000 public + 999 reserved minted, offset frozen). This is a fairness question
  about a past event, **not** an ongoing fund risk. No live exposure.

## 4. Lido stETH — inherited canonical off-chain dependency
The entire IdolMain reward engine keys off stETH's **rebasing balance**, which is
produced by the **Lido oracle** (off-chain beacon-chain reporting), and stETH is an
**upgradeable** Aragon app controlled by the **Lido DAO**.
- **What it hides:** a Lido oracle fault/compromise could misreport balances and skew
  `rewardPerGod`; a stETH upgrade could change token semantics under IdolMain.
- **What bounds it (evidence):** stETH is the genuine canonical Lido contract
  (`state/integrity-checks.md`), and IdolMain's `updateRewardPerGod` explicitly
  handles the *decrease* (slashing) case rather than assuming monotonic growth. This
  is standard inherited canonical risk — **named, not re-audited** here. Fully
  expanding Lido's oracle/validator set is out of scope for this target.

## 5. NFT metadata / `baseURI` — off-chain hosting (not fund-security)
`baseURI` is set by the mint contract (owner) and points at off-chain metadata/images.
Affects what a god "looks like," not custody of any value. Noted for completeness.

---

## Explicitly closed (so the audit knows these were checked, not skipped)
- **No unverified contracts** in the graph → no decompilation/constant-extraction was
  owed. Tooling (panoramix + heimdall) was installed and tested and stands ready.
- **No hidden minter on VIRTUE** — supply is fixed at construction (100M); the only
  supply change since is ~10,167 VIRTUE **burned** (ERC20Burnable). No mint/pause/owner.
- **No owner withdrawal of the 2,705 stETH treasury** — IdolMain exposes no function
  that lets any role remove treasury stETH except pro-rata god-holder reward claims
  (+ the ≤1% `updateRewardPerGod` caller tip). Confirmed by simulation.
- **No secret/signature guard** anywhere — every privileged guard is a public
  `msg.sender` equality / OZ `Ownable` check (see `audit/simulation-results.md`); a
  scan of the bespoke sources found **zero** 32-byte secret/hash/key literals.
- **No look-alike dependencies** — stETH and the Curve pool literals resolve to the
  genuine canonical contracts; bundled OpenZeppelin is byte-identical to v4.5.0.
