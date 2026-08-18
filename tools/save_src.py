import json, os, sys, re
import es

def unpack_sourcecode(src_field):
    """Return dict {relpath: content}. Handles single-file, {{...}} json, and {...} json."""
    s = src_field
    files = {}
    if s.startswith("{{") and s.endswith("}}"):
        obj = json.loads(s[1:-1])
        sources = obj.get("sources", {})
        for path, v in sources.items():
            files[path] = v.get("content","")
        return files, obj.get("settings",{})
    if s.startswith("{") and '"content"' in s[:2000]:
        try:
            obj = json.loads(s)
            if "sources" in obj:
                for path,v in obj["sources"].items():
                    files[path]=v.get("content","")
                return files, obj.get("settings",{})
        except Exception:
            pass
    # single file
    return {"Contract.sol": s}, {}

def sanitize(path):
    # keep structure but strip leading slashes / drive-like prefixes
    path = path.replace("\\","/")
    path = re.sub(r'^[A-Za-z]:','',path)
    path = path.lstrip("/")
    parts = [p for p in path.split("/") if p not in ("..",".","")]
    return "/".join(parts) if parts else "Contract.sol"

def save_contract(addr, chainid, outdir, label=None):
    meta = es.getsource(addr, chainid)
    name = meta.get("ContractName") or label or addr
    proxy = meta.get("Proxy")
    impl = meta.get("Implementation")
    src = meta.get("SourceCode","")
    verified = bool(src) and src != "Contract source code not verified" and meta.get("ABI")!="Contract source code not verified"
    info = {
        "address": addr, "chainid": chainid, "ContractName": name,
        "Proxy": proxy, "Implementation": impl,
        "CompilerVersion": meta.get("CompilerVersion"),
        "OptimizationUsed": meta.get("OptimizationUsed"),
        "Runs": meta.get("Runs"),
        "EVMVersion": meta.get("EVMVersion"),
        "LicenseType": meta.get("LicenseType"),
        "ConstructorArguments": meta.get("ConstructorArguments"),
        "verified": verified,
    }
    os.makedirs(outdir, exist_ok=True)
    if verified:
        files, settings = unpack_sourcecode(src)
        for rel, content in files.items():
            rel = sanitize(rel)
            fp = os.path.join(outdir, rel)
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            with open(fp,"w") as f: f.write(content)
        info["files"] = sorted(sanitize(k) for k in files.keys())
        # save ABI
        with open(os.path.join(outdir,"_abi.json"),"w") as f:
            f.write(meta.get("ABI",""))
    with open(os.path.join(outdir,"_meta.json"),"w") as f:
        json.dump(info,f,indent=2)
    return info

if __name__=="__main__":
    addr, chainid, outdir = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    info = save_contract(addr, chainid, outdir)
    print(json.dumps({k:info[k] for k in ("address","ContractName","verified","Proxy","Implementation","files") if k in info}, indent=2))
