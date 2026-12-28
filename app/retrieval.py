import re, math
from collections import Counter
from rank_bm25 import BM25Okapi
def tokens(t): return re.findall(r"[a-z0-9]+",t.lower())
def normalized(t): return " ".join(tokens(t))
def chunks(eid,pages):
    out=[]
    for p in pages:
        text=p["text"]
        for start in range(0,len(text),950):
            piece=text[max(0,start-120):start+950].strip()
            if piece: out.append({"evidence_id":eid,"chunk_id":f"{eid}-c{len(out)}","page":p["page"],"passage":piece})
    return out
def search(control,evidence,limit=8):
    q=control["control_id"]+" "+control["title"]+" "+" ".join(x["text"] for x in control["required_elements"])
    qt=tokens(q); qs=Counter(qt); pool=[]
    for e in evidence:
        if e["status"]!="indexed": continue
        pool.extend(e.get("chunks",[]))
    if not pool: return []
    corp=[tokens(c["passage"]) or ["empty"] for c in pool]
    bm=BM25Okapi(corp).get_scores(qt)
    def sim(t):
        a=Counter(t); return sum(a[k]*v for k,v in qs.items())/(math.sqrt(sum(v*v for v in a.values())*sum(v*v for v in qs.values())) or 1)
    tags=control["control_id"].lower()
    ranked=[]
    for i,c in enumerate(pool):
        p=c["passage"].lower()
        exact=bool(re.search(r"(?<![\w.-])"+re.escape(tags)+r"(?![\w.-])",p))
        hit=any(normalized(x["text"]) in normalized(p) for x in control["required_elements"])
        cosine=sim(corp[i])
        if exact or hit or cosine>=0.19: ranked.append((10*exact+4*hit+max(0,float(bm[i]))+cosine,c))
    return [c for _,c in sorted(ranked,key=lambda x:x[0],reverse=True)[:limit]]
def validate_citations(mappings, retrieved, required):
    lookup={(c["evidence_id"],c["chunk_id"]):c for c in retrieved}
    result={k:[] for k in required}
    for m in mappings:
        if m["element"] not in result: raise ValueError("unknown required element")
        for c in m["citations"]:
            real=lookup.get((c["evidence_id"],c["chunk_id"]))
            if not real or not c["passage"].strip() or c["passage"] not in real["passage"]: raise ValueError("ungrounded citation")
            result[m["element"]].append(c)
    return result
