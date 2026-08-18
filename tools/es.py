"""Etherscan V2 API + JSON-RPC proxy helper. Chain-aware, rate-limited, retrying."""
import json, time, os, sys, urllib.parse, urllib.request

KEY = os.environ.get("ES_KEY", "")  # set ES_KEY in env; do not commit keys
BASE = "https://api.etherscan.io/v2/api"
_last = [0.0]
MIN_INTERVAL = 0.25  # be gentle; ~4 req/s

def _throttle():
    dt = time.time() - _last[0]
    if dt < MIN_INTERVAL:
        time.sleep(MIN_INTERVAL - dt)
    _last[0] = time.time()

def call(chainid=1, **params):
    params["chainid"] = chainid
    params["apikey"] = KEY
    url = BASE + "?" + urllib.parse.urlencode(params)
    last_err = None
    for attempt in range(5):
        _throttle()
        try:
            req = urllib.request.Request(url, headers={"User-Agent":"audit/1.0"})
            with urllib.request.urlopen(req, timeout=40) as r:
                data = json.loads(r.read().decode())
            # rate-limit message -> retry
            msg = str(data.get("result",""))
            if isinstance(data.get("result"), str) and ("rate limit" in msg.lower() or "max calls" in msg.lower()):
                time.sleep(1.5*(attempt+1)); continue
            return data
        except Exception as e:
            last_err = e
            time.sleep(1.5*(attempt+1))
    raise RuntimeError(f"API call failed after retries: {last_err}\nurl={url}")

def rpc(method, params, chainid=1):
    """JSON-RPC via proxy module."""
    p = {"module":"proxy","action":method}
    # etherscan proxy expects specific param names per method; we pass positional-ish
    if method == "eth_getCode":
        p["address"]=params[0]; p["tag"]=params[1] if len(params)>1 else "latest"
    elif method == "eth_call":
        p["to"]=params[0]["to"]; p["data"]=params[0]["data"]; p["tag"]=params[1] if len(params)>1 else "latest"
    elif method == "eth_getStorageAt":
        p["address"]=params[0]; p["position"]=params[1]; p["tag"]=params[2] if len(params)>2 else "latest"
    elif method == "eth_getBalance":
        p["address"]=params[0]; p["tag"]=params[1] if len(params)>1 else "latest"
    else:
        for i,v in enumerate(params): p[f"p{i}"]=v
    d = call(chainid=chainid, **p)
    return d.get("result")

def get_code(addr, chainid=1):
    return rpc("eth_getCode",[addr,"latest"],chainid)

def eth_call(to, data, chainid=1, tag="latest"):
    return rpc("eth_call",[{"to":to,"data":data},tag],chainid)

def storage_at(addr, slot, chainid=1):
    return rpc("eth_getStorageAt",[addr,slot,"latest"],chainid)

def balance(addr, chainid=1):
    return rpc("eth_getBalance",[addr,"latest"],chainid)

def getsource(addr, chainid=1):
    d = call(chainid=chainid, module="contract", action="getsourcecode", address=addr)
    r = d.get("result")
    return r[0] if isinstance(r,list) and r else r

def getabi(addr, chainid=1):
    d = call(chainid=chainid, module="contract", action="getabi", address=addr)
    return d.get("result")

def creation(addr, chainid=1):
    d = call(chainid=chainid, module="contract", action="getcontractcreation", contractaddresses=addr)
    r = d.get("result")
    return r[0] if isinstance(r,list) and r else r

if __name__ == "__main__":
    # quick self-test
    print(get_code("0x9416ba76e88d873050a06e5956a3ebf10386b863")[:20], "...")

def eth_balance(addr, chainid=1):
    d = call(chainid=chainid, module="account", action="balance", address=addr, tag="latest")
    return int(d.get("result")) if str(d.get("result","")).isdigit() else None

def token_balance(token, holder, chainid=1):
    d = call(chainid=chainid, module="account", action="tokenbalance", contractaddress=token, address=holder, tag="latest")
    r = d.get("result")
    return int(r) if str(r).lstrip("-").isdigit() else r
