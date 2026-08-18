import es, json
from eth_utils import keccak, to_checksum_address
def sel(s): return keccak(text=s)[:4].hex()
def enc_addr(a): return a.lower().replace("0x","").rjust(64,"0")
def enc_uint(n): return f"{n:064x}"
def enc_bool(b): return f"{1 if b else 0:064x}"

# raw proxy eth_call that returns full JSON (to capture revert)
import urllib.parse, urllib.request
def raw_call(to, data, frm=None):
    p={"module":"proxy","action":"eth_call","to":to,"data":"0x"+data,"tag":"latest","apikey":es.KEY,"chainid":1}
    if frm: p["from"]=frm
    url=es.BASE+"?"+urllib.parse.urlencode(p)
    import time; time.sleep(0.25)
    req=urllib.request.Request(url,headers={"User-Agent":"audit"})
    return json.loads(urllib.request.urlopen(req,timeout=40).read().decode())

IDOL="0x439cac149b935ae1d726569800972e1669d17094"
VIRTUE="0x9416ba76e88d873050a06e5956a3ebf10386b863"
MINT="0x7B4b02372d8e54c1C0454D97F01D85eF203cdC5e"
MKT="0x4CE4f4c4891876fFc0670BD9a25FCc4597db3bBF"
ORC="0x2e94c074d7360dCcf0D7B2891D867b734978E8Ad"
ATTACKER="0x00000000000000000000000000000000deadbeef"

tests=[
 ("IdolMain.mint(attacker,1,false) [onlyMintContract]", IDOL, sel("mint(address,uint256,bool)")+enc_addr(ATTACKER)+enc_uint(1)+enc_bool(False)),
 ("IdolMain.setIdolMarketplaceAddr(attacker) [onlyMintContract]", IDOL, sel("setIdolMarketplaceAddr(address)")+enc_addr(ATTACKER)),
 ("IdolMain.setVirtueTokenAddr(attacker) [onlyMintContract]", IDOL, sel("setVirtueTokenAddr(address)")+enc_addr(ATTACKER)),
 ("IdolMain.allowGetVirtue() [onlyOwner]", IDOL, sel("allowGetVirtue()")),
 ("IdolMain.setAllowAllContracts(true) [onlyOwner]", IDOL, sel("setAllowAllContracts(bool)")+enc_bool(True)),
 ("IdolMain.whitelistAdd(attacker) [onlyOwner]", IDOL, sel("whitelistAdd(address)")+enc_addr(ATTACKER)),
 ("IdolMain.setBaseURI(x) [onlyMintContract]", IDOL, sel("setBaseURI(string)")+enc_uint(32)+enc_uint(1)+"61".ljust(64,"0")),
 ("VirtueToken.incrementBondedSteth(1) [onlyIdolMain]", VIRTUE, sel("incrementBondedSteth(uint256)")+enc_uint(1)),
 ("IdolMint.mintReservedGods(1,attacker,false) [onlyOwner]", MINT, sel("mintReservedGods(uint256,address,bool)")+enc_uint(1)+enc_addr(ATTACKER)+enc_bool(False)),
 ("IdolMint.swap(0) [onlyOwner]", MINT, sel("swap(uint256)")+enc_uint(0)),
 ("IdolMint.tearDown() [onlyOwner]", MINT, sel("tearDown()")),
 ("IdolMint.depositStethIdolMain() [onlyOwner]", MINT, sel("depositStethIdolMain()")),
 ("Marketplace.addExtraReward(attacker) [onlyOwner]", MKT, sel("addExtraReward(address)")+enc_addr(ATTACKER)),
 ("Marketplace.setVirtueTokenAddr(attacker) [onlyMintContract]", MKT, sel("setVirtueTokenAddr(address)")+enc_addr(ATTACKER)),
 ("OfferingRefund.setMerkleRoot(0) [onlyOwner]", ORC, sel("setMerkleRoot(bytes32)")+enc_uint(0)),
]
for label,to,data in tests:
    r=raw_call(to,data,ATTACKER)
    if "error" in r:
        msg=r["error"].get("message","")
        # try to extract revert string
        print(f"REVERT  {label}\n         -> {msg[:140]}")
    else:
        res=r.get("result")
        print(f"OK/RET  {label} -> {res}")
