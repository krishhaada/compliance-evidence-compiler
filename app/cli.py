import argparse,json
from app.store import Store
from app.engine import seed,work_once
def main():
    p=argparse.ArgumentParser(); p.add_argument("command",choices=["seed","verify-audit","drain"]); a=p.parse_args(); s=Store()
    if a.command=="seed": seed(s); print("Synthetic frameworks ready")
    if a.command=="verify-audit":
        r=s.audit_log(); print(json.dumps({k:v for k,v in r.items() if k!="events"})); raise SystemExit(0 if r["chain_valid"] else 1)
    if a.command=="drain":
        while work_once(s): pass
if __name__=="__main__": main()
