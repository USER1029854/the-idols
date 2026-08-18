# Simulation: authority guards vs an unprivileged caller

Method: `eth_call` against **current mainnet state** with `from` =
`0x00000000000000000000000000000000deadbeef` (an arbitrary address holding no role),
invoking every state-changing function that is supposed to be privileged. A revert
confirms the guard rejects an outsider. (For this system the guards are plain
`msg.sender` equality checks over *public* addresses — no secret/signature gate — so
a clean revert here is conclusive, not merely suggestive. See the note at the end.)

| Call (guard) | Result |
|---|---|
| `IdolMain.mint(att,1,false)` (onlyMintContract) | ✅ revert |
| `IdolMain.setIdolMarketplaceAddr(att)` (onlyMintContract) | ✅ revert |
| `IdolMain.setVirtueTokenAddr(att)` (onlyMintContract) | ✅ revert |
| `IdolMain.setBaseURI("a")` (onlyMintContract) | ✅ revert |
| `IdolMain.allowGetVirtue()` (onlyOwner) | ✅ revert: `Ownable: caller is not the owner` |
| `IdolMain.setAllowAllContracts(true)` (onlyOwner) | ✅ revert: `Ownable: caller is not the owner` |
| `IdolMain.whitelistAdd(att)` (onlyOwner) | ✅ revert: `Ownable: caller is not the owner` |
| `VirtueToken.incrementBondedSteth(1)` (onlyIdolMain) | ✅ revert: `Function can only be called by IdolMain` |
| `IdolMintContract.mintReservedGods(1,att,false)` (onlyOwner) | ✅ revert: `Ownable: caller is not the owner` |
| `IdolMintContract.swap(0)` (onlyOwner) | ✅ revert: `Ownable: caller is not the owner` |
| `IdolMintContract.depositStethIdolMain()` (onlyOwner) | ✅ revert: `Ownable: caller is not the owner` |
| `IdolMintContract.tearDown()` (onlyOwner) | ✅ revert: `Ownable: caller is not the owner` |
| `IdolMarketplace.addExtraReward(att)` (onlyOwner) | ✅ revert: `Ownable: caller is not the owner` |
| `IdolMarketplace.setVirtueTokenAddr(att)` (onlyMintContract) | ✅ revert |
| `OfferingRefundContract.setMerkleRoot(0)` (onlyOwner) | ✅ revert: `Ownable: caller is not the owner` |

Every privileged entrypoint rejects the unprivileged caller against live state.
The authorities that *do* pass these guards are exactly the two roots documented in
`state/authority-state.md` (TreasurySafe for the owner/mint roles; the deployer EOA
for the marketplace and refund roles).

### What simulation does and does not prove here
Simulation proves the guard *exists and fires*. In systems where a guard is a
signature/secret check, a clean revert would **not** prove the secret is safely held
(the key could be sitting in the bytecode). **That failure mode does not apply to
this system:** every guard above is `require(msg.sender == <public address>)` or
OZ `Ownable`, verifiable in the saved source — there is no hidden signer, no
`ecrecover`, no hard-coded secret anywhere in the graph (confirmed by scanning the
bespoke sources for 32-byte literals: none). So the guards are closed by public
identity alone, and the residual trust is simply *who holds those addresses' keys*
(→ `UNRESOLVED.md`), not whether a guard can be bypassed.

Reproduce with `tools/sim.py`.
