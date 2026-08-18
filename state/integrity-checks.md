# Integrity checks

Goal: make sure the "known" building blocks are what they claim to be, checked
against **real upstream**, not against a copy that shipped with the project — so a
diff-based audit can't be blinded by a doctored baseline.

## OpenZeppelin — byte-identical to v4.5.0 ✅
Every bespoke deployment bundles OZ contracts in its verified source. All **21
unique** OZ files that appear across the five source trees were diffed against the
official `OpenZeppelin/openzeppelin-contracts` tag **v4.5.0** (matches the
compiler/era: solc 0.8.9, deploy 2022-03; `Ownable._checkOwner` absent ⇒ <4.6;
`ERC20` matches 4.5.0 exactly).

```
Unique OZ files bundled: 21
IDENTICAL = 21   DIFFERS = 0   MISSING = 0
```
Files covered include the security-critical ones: `access/Ownable.sol`,
`token/ERC20/ERC20.sol`, `token/ERC20/extensions/ERC20Burnable.sol`,
`token/ERC721/ERC721.sol`, `token/ERC721/extensions/ERC721Enumerable.sol`,
`security/ReentrancyGuard.sol`, `utils/Address.sol`, `utils/Context.sol`,
`utils/cryptography/MerkleProof.sol`, `utils/Strings.sol`. **No modification found.**
Reproduce with `tools/` + a diff against the v4.5.0 tag.

## `hardhat/console.sol` — inert ✅
Present in every tree (a leftover debug import). It is the standard Hardhat console
library: a `library` whose only action is `staticcall` to the fixed console address
`0x000000000000000000636F6e736F6c652e6c6f67`. `staticcall` cannot mutate state,
move value, or selfdestruct; in production it is a no-op. Not an authority path.

## External canonical contracts — confirmed canonical ✅
| Contract | Address | Identity check performed |
|---|---|---|
| Lido stETH proxy | `0xae7ab9…fe84` | `name()="Liquid staked Ether 2.0"`, `symbol()="stETH"`; AppProxyUpgradeable → impl `0x028271E3…cDb0` (Etherscan name "Lido") |
| Curve stETH/ETH pool | `0xDC2431…7022` | `coins(0)=0xEeee…eEeE (ETH)`, `coins(1)=stETH` — the canonical steCRV pool |
| Gnosis Safe singleton | `0xd9Db27…9552` | `VERSION()="1.3.0"`; runtime codehash `0xbba688fbdb21ad2bb58bc320638b43d94e7d100f6f3ebaab0a4e4de6304b1c2e` (canonical v1.3.0 L1 singleton) |
| GnosisSafeProxy shell | `0x82AF…F616`, `0x96030F…Ee2B` | both delegate (slot 0) to the singleton above |

The bespoke system references these by their **real canonical mainnet addresses**
(the two literals hard-coded in source — stETH and the Curve pool — resolve to the
genuine contracts; there are no look-alike substitutes). stETH and its Lido
implementation are inherited canonical trust (Lido DAO controls upgrades and the
oracle feeding stETH's rebasing — noted in UNRESOLVED, not re-audited here).

## Bespoke source consistency — consistent ✅
Contracts that appear in more than one verified deployment are byte-identical
across all of them:
- `VirtueToken.sol` — identical md5 across all 5 trees.
- `IdolMain.sol` — identical across the IdolMain and IdolMarketplace trees.

So the interfaces each contract compiled against match the code actually deployed at
the other addresses (no "compiled against a different VirtueToken" mismatch).

## Verification coverage — 100% of the graph ✅
Every address reached in either direction is either a source-verified contract
(saved here) or an EOA. **No unverified bytecode sits anywhere in the value path**,
so no decompilation / constant-extraction was required. A decompiler
(panoramix + heimdall) was installed and smoke-tested and stands ready, but there
was nothing opaque to point it at.
