#!/usr/bin/env python3
"""Deterministic synthetic detector evaluation; independent Python check-digit generators.
Only aggregate confusion counts are persisted. Generated values are NOT issued/verified IDs.
"""
import argparse, csv, json, math, random, subprocess, tempfile
from pathlib import Path

IBANS = {"AT":"16n","BE":"12n","CH":"5n12c","DE":"18n","ES":"20n","FR":"10n11c2n","GB":"4a14n","IE":"4a14n","IT":"1a10n12c","NL":"4a10n","PL":"24n","PT":"21n","TR":"6n16c","SA":"2n18c","AE":"19n","BR":"23n1a1c"}
SEEDS=[1103,2207,3343,4493,5501]
N=40

def luhn(base):
    total=sum((2*x if 2*x<10 else 2*x-9) if i%2==0 else x for i,x in enumerate(map(int,base[::-1])))
    return base+str((-total)%10)
def cpf(base):
    for _ in range(2):
        rem=sum(int(d)*w for d,w in zip(base,range(len(base)+1,1,-1)))%11
        base+=str(0 if rem<2 else 11-rem)
    return base
def cnpj(base):
    for _ in range(2):
        rem=sum((ord(d)-48)*(2+i%8) for i,d in enumerate(base[::-1]))%11
        base+=str(0 if rem<2 else 11-rem)
    return base
def tr(base):
    ds=list(map(int,base)); digit=(7*sum(ds[::2])-sum(ds[1::2]))%10
    return base+str(digit)+str((sum(ds)+digit)%10)
def cn(base):
    checksum=sum(int(d)*w for d,w in zip(base,[7,9,10,5,8,4,2,1,6,3,7,9,10,5,8,4,2]))%11
    return base+"10X98765432"[checksum]
def iban(code,shape,r):
    import re
    bban="".join("".join(r.choice("0123456789" if typ=="n" else "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if typ=="a" else "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") for _ in range(int(n))) for n,typ in re.findall(r"(\d+)([nac])",shape))
    # Different algorithm from Rust streaming remainder: Python arbitrary-precision integer.
    expanded="".join(c if c.isdigit() else str(ord(c)-55) for c in bban+code+"00")
    return code+f"{98-int(expanded)%97:02d}"+bban

def change_last(s):
    return s[:-1]+("0" if s[-1]!="0" else "1")
def fullwidth(s):
    return "".join(chr(ord(c)+0xfee0) if 33<=ord(c)<=126 else c for c in s)
def varied(s,i):
    return fullwidth(s) if i%4==0 else (" "+s+" " if i%4==1 else s)
def grouped(s):
    return " ".join(s[i:i+4] for i in range(0,len(s),4))
def digits(r,n):
    return "".join(str(r.randrange(10)) for _ in range(n))

def sets(task):
    pos=[];neg=[]
    for seed in SEEDS:
        r=random.Random(seed)
        for i in range(N):
            n=r.randrange(100000,999999)
            name=f"synthetic{n}"
            if task.startswith("iban_"):
                code=task[5:].upper(); v=iban(code,IBANS[code],r)
                pos.append(varied(grouped(v) if i%2 else v,i))
                # Mutate check digits, not BBAN (shape-independent check rejection).
                neg.append(v[:2]+("00" if v[2:4]!="00" else "01")+v[4:])
            elif task=="email":
                pos.append(varied(f"{name}@example.test" if i%2 else f"用户{n}@例子.test",i))
                neg.append(f"{name}..x@example.test" if i%2 else f"{name}@localhost")
            elif task=="payment_card":
                v=luhn("4"+digits(r,14));pos.append(varied(v,i))
                # 10% valid-looking non-card numeric tracking strings: unavoidable ambiguity.
                neg.append(v if i%10==0 else change_last(v))
            elif task=="ipv4":
                v=f"192.0.2.{r.randrange(1,255)}";pos.append(varied(v,i))
                neg.append(f"999.0.2.{r.randrange(1,255)}")
            elif task=="secret_marker":
                pos.append(f"api_key=SYNTHETIC_{n}_NOT_REAL")
                neg.append(f"secret: x" if i%2 else f"reference_{n}")
            elif task=="us_ssn":
                v=f"{r.randrange(100,600)}-{r.randrange(1,100):02d}-{r.randrange(1,10000):04d}"
                pos.append(varied(v,i));neg.append("000"+v[3:])
            elif task=="uk_nino":
                v=f"AB{digits(r,6)}C";pos.append(varied(v,i));neg.append("QQ"+v[2:])
            elif task=="br_cpf":
                v=cpf(str(n)+digits(r,3));pos.append(varied(v,i));neg.append(change_last(v))
            elif task=="br_cnpj":
                v=cnpj(("ZZ" if i%2 else "00")+digits(r,10));pos.append(varied(v,i));neg.append(change_last(v))
            elif task=="za_id":
                v=luhn("000229"+digits(r,4)+"08");pos.append(varied(v,i));neg.append(luhn("010229"+digits(r,4)+"08"))
            elif task=="in_pan":
                v=f"ZZZPZ{digits(r,4)}Z";pos.append(varied(v,i));neg.append(v[:-2]+"ZZ")
            elif task=="cn_id":
                v=cn("99999920000229"+digits(r,3));pos.append(varied(v,i));neg.append(cn("99999920010229"+digits(r,3)))
            elif task=="tr_id":
                v=tr(str(n)+digits(r,3));pos.append(varied(v,i));neg.append(change_last(v))
    return pos,neg

def scan(exe,path,values,label,kind):
    with path.open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f);w.writerow([label]);w.writerows((v,)for v in values)
    proc=subprocess.run([str(exe),"scan","csv",str(path)],capture_output=True,check=True)
    result=json.loads(proc.stdout)
    assert result["rows"]==len(values)
    counts=result["candidates"].get(kind,{})
    accepted=sum(counts.get(k,0)for k in ("pattern","format","checksum"))
    return accepted,counts.get("context",0)

def wilson(k,n):
    if n==0:return None
    z=1.95996398454;p=k/n;den=1+z*z/n
    center=(p+z*z/2/n)/den; radius=z*math.sqrt(p*(1-p)/n+z*z/4/n/n)/den
    return [round(max(0,center-radius),6),round(min(1,center+radius),6)]
def ratio(a,b):return round(a/b,6) if b else None

def main():
    p=argparse.ArgumentParser();p.add_argument("--exe",default="target/release/zeroleak");p.add_argument("--output",default="benchmarks/accuracy-results.json");a=p.parse_args()
    exe=Path(a.exe).resolve()
    context={"us_ssn":"us_ssn","uk_nino":"uk_nino","br_cpf":"br_cpf","br_cnpj":"br_cnpj","za_id":"za_id","in_pan":"in_pan","cn_id":"cn_id","tr_id":"tr_id"}
    tasks=["email","payment_card","ipv4","secret_marker",*context,*["iban_"+code.lower() for code in IBANS]]
    results=[]
    with tempfile.TemporaryDirectory()as t:
        path=Path(t)/"synthetic.csv"
        for task in tasks:
            positive,negative=sets(task);kind="iban" if task.startswith("iban_")else task; label=context.get(task,"sample")
            tp,context_pos=scan(exe,path,positive,label,kind)
            fp,context_neg=scan(exe,path,negative,label,kind)
            fn=len(positive)-tp;tn=len(negative)-fp
            results.append({"task":task,"mode":"contextual_format_or_checksum" if task in context else "unlabeled_pattern_or_checksum",
                "tp":tp,"fp":fp,"fn":fn,"tn":tn,"positive_context_only":context_pos,"negative_context_only":context_neg,
                "precision":ratio(tp,tp+fp),"recall":ratio(tp,tp+fn),"f1":ratio(2*tp,2*tp+fp+fn),
                "precision_wilson_95":wilson(tp,tp+fp),"recall_wilson_95":wilson(tp,tp+fn)})
            print(task,tp,fp,fn,tn,flush=True)
    output={"protocol":"synthetic-profile-v1","engine_version":subprocess.check_output([str(exe),"--version"],text=True).strip(),
        "seed_list":SEEDS,"cases_per_class_per_task":len(SEEDS)*N,"total_cases":sum(x["tp"]+x["fp"]+x["fn"]+x["tn"] for x in results),
        "acceptance":"Per-target strong pattern/format/checksum evidence. Context-only is review, not positive acceptance. Other targets not scored.",
        "limitations":"Synthetic and correlated generator families; not real-world prevalence, independent human labels or full PII recall. Wilson intervals descriptive only, IID assumption not established. Payment-card hard negatives deliberately resemble valid syntax.",
        "tasks":results}
    Path(a.output).write_text(json.dumps(output,indent=2)+"\n")
if __name__=="__main__":
    main()
