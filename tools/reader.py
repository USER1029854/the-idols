import es, json, sys
from eth_utils import keccak, to_checksum_address

def sel(sig):
    return "0x"+keccak(text=sig)[:4].hex()

def call_getter(addr, sig, chainid=1):
    data = sel(sig)
    res = es.eth_call(addr, data, chainid)
    return res

def as_addr(word):
    if not word or word=="0x": return None
    w = word[2:] if word.startswith("0x") else word
    if len(w) < 40: return None
    return to_checksum_address("0x"+w[-40:])

def as_uint(word):
    if not word or word=="0x": return None
    return int(word,16)

def as_bool(word):
    if not word or word=="0x": return None
    return int(word,16)!=0

IDOL="0x439cac149b935ae1d726569800972e1669d17094"
VIRTUE="0x9416ba76e88d873050a06e5956a3ebf10386b863"

print("### IdolMain immutables/config ###")
for sig,conv in [
    ("mintContractAddress()", as_addr),
    ("marketplaceAddress()", as_addr),
    ("teamWalletAddress()", as_addr),
    ("steth()", as_addr),
    ("virtueToken()", as_addr),
    ("owner()", as_addr),
    ("allowAllContracts()", as_bool),
    ("getVirtueAllowed()", as_bool),
    ("updateCallerReward()", as_uint),
    ("stethPrincipalBalance()", as_uint),
    ("allocatedStethRewards()", as_uint),
    ("rewardPerGod()", as_uint),
    ("teamRewards()", as_uint),
    ("deployTime()", as_uint),
    ("totalSupply()", as_uint),
    ("ROYALTY_BPS()", as_uint),
]:
    try:
        print(f"  {sig:28s} = {conv(call_getter(IDOL,sig))}")
    except Exception as e:
        print(f"  {sig:28s} ERR {e}")

print("### VirtueToken immutables/config ###")
for sig,conv in [
    ("idolMainAddress()", as_addr),
    ("idolMarketAddress()", as_addr),
    ("bondedSteth()", as_uint),
    ("totalSupply()", as_uint),
    ("name()", lambda w: w),
    ("symbol()", lambda w: w),
    ("decimals()", as_uint),
]:
    try:
        print(f"  {sig:22s} = {conv(call_getter(VIRTUE,sig))}")
    except Exception as e:
        print(f"  {sig:22s} ERR {e}")
