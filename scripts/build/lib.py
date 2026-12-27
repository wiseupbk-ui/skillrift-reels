"""Build work/NNN/page.html + cover.html from days.py, using word times aligned to vo.mp3"""
import sys, re, os, json, subprocess as sp
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NUM={'1':'one','2':'two','3':'three','4':'four','5':'five','6':'six','7':'seven','8':'eight','9':'nine','10':'das','21':'twenty one','15':'pandrah','30':'tees','40':'chaalees'}
PH={'one':'van','two':'tu','three':'thri','twenty':'tventi','few':'fyu','we':'vi','eight':'et','nine':'nain','five':'faiv','six':'siks','page':'pej','days':'dez','day':'de','the':'da','up':'ap'}
def words(text):
    out=[]
    for tok in text.split():
        d,_,s=tok.partition('='); s=s.replace('_',' ') if s else d
        core=re.sub(r"[^a-z0-9' ]",'',s.lower()); core=NUM.get(core,core)
        if '=' in tok: 
            # punctuation written after the override belongs to the display word
            m=re.search(r'[,.?!]$',tok); d=d+(m.group(0) if m else '')
        core=' '.join(PH.get(x,x) for x in core.split()); out.append((d,core))
    return out
def align(mp3,ws):
    import torch,torchaudio,numpy as np
    from transformers import AutoModelForCTC,AutoTokenizer
    n="MahmoudAshraf/mms-300m-1130-forced-aligner"; tok=AutoTokenizer.from_pretrained(n).get_vocab(); m=AutoModelForCTC.from_pretrained(n).eval()
    raw=np.frombuffer(sp.check_output(["ffmpeg","-v","error","-i",mp3,"-ac","1","-ar","16000","-f","f32le","-"]),np.float32).copy()
    T=len(raw)/16000; E=[]; step=20*16000; pad=2*16000
    with torch.inference_mode():
        for a in range(0,len(raw),step):
            s=max(0,a-pad); e=min(len(raw),a+step+pad); x=torch.tensor(raw[s:e])[None]; x=(x-x.mean())/(x.std()+1e-7)
            lp=m(x).logits.log_softmax(-1)[0]; fa=round((a-s)/320); fb=fa+round((min(a+step,len(raw))-a)/320); E.append(lp[fa:fb])
    E=torch.cat(E); star=torch.zeros(len(E),1)
    ids=[];own=[]
    for i,(d,c) in enumerate(ws):
        for ch in c.replace(' ',''): ids.append(tok[ch]); own.append(i)
    al,sc=torchaudio.functional.forced_align(E[None],torch.tensor([ids]),blank=0)
    sp_=torchaudio.functional.merge_tokens(al[0],sc[0].exp()); assert len(sp_)==len(ids)
    f=T/len(E); W=[[None,None,0,0] for _ in ws]
    for s,o in zip(sp_,own):
        w=W[o]; w[0]=s.start*f if w[0] is None else w[0]; w[1]=s.end*f; w[2]+=s.score; w[3]+=1
    return [(round(a,2),round(b,2),round(s/n,2)) for a,b,s,n in W],T
def chunks(ws,W):
    ph=[];cur=[]
    for i,(d,_) in enumerate(ws):
        cur.append(i)
        if d[-1] in ',.?!': ph.append(cur);cur=[]
    if cur: ph.append(cur)
    m=[]
    for p in ph:   # join very short comma phrases to the next one
        if m and len(m[-1])<=2 and len(m[-1])+len(p)<=5 and ws[m[-1][-1]][0][-1]==',' : m[-1]+=p
        else: m.append(list(p))
    G=[]
    for p in m:
        q=-(-len(p)//5); k=0
        for j in range(q):
            n=len(p)//q+(1 if j<len(p)%q else 0); g=p[k:k+n];k+=n
            w=[{'x':ws[i][0],'a':W[i][0]} for i in g]
            for a,b in zip(w,w[1:]): a['b']=b['a']
            w[-1]['b']=W[g[-1]][1]+.05; G.append({'w':w,'a':w[0]['a'],'b':w[-1]['b']})
    return G
def finder(ws,W):
    nw=[re.sub(r"[^a-z0-9]",'',d.lower()) for d,_ in ws]
    def t(q):
        q,_,n=q.partition('|'); n=int(n or 1); p=[re.sub(r"[^a-z0-9]",'',x.lower()) for x in q.split()]
        hit=[i for i in range(len(nw)) if nw[i:i+len(p)]==p]
        if len(hit)<n: raise SystemExit(f'anchor not found: {q}|{n}')
        return W[hit[n-1]][0]
    return t
def build(day,D,mp3=None):
    d=f'{ROOT}/work/{day:03d}'; os.makedirs(d,exist_ok=True); ws=words(D['text'])
    mp3=mp3 or f'{d}/vo.mp3'
    if os.path.exists(mp3):
        c=f'{d}/align.json'
        key=json.dumps([ws,os.path.getsize(mp3)])
        if os.path.exists(c) and json.load(open(c))['k']==key: W=json.load(open(c))['w']
        else: W,T=align(mp3,ws); json.dump({'k':key,'w':W},open(c,'w'))
    else: W=[(round(i*82/len(ws),2),round((i+.9)*82/len(ws),2),1) for i in range(len(ws))]
    t=finder(ws,W); G=chunks(ws,W)
    ex=open(f'{ROOT}/kit/day-01-example.html').read()
    head=ex[:ex.index('<!-- scenes -->')].replace('Day 1',f'Day {day}').replace('</style>',D['css']+'</style>')
    tail=ex[ex.index('<div id="cap">'):]
    i=tail.index('const L='); j=tail.index('const S=['); tail=tail[:i]+'const G='+json.dumps(G)+';\nG.forEach((g,i)=>{g.e=i<G.length-1?Math.min(G[i+1].a,g.b+.5):g.b+.6});\n'+tail[j:]
    cm=t(D['cm']); nx=f'Day {day+1}'
    a=tail.index('$("gw")'); b=tail.index('const g=G.find'); tail=tail[:a]+f'$("cm").textContent="{nx}".slice(0,Math.max(0,Math.ceil(5*cl((t-{cm})/.6))))+(Math.floor(t*2.5)%2?"|":" ");document.querySelectorAll("[data-x]").forEach(e=>e.style.display=t>=e.dataset.x?"":"none");document.querySelectorAll("[data-y]").forEach(e=>e.style.display=t<e.dataset.y?"":"none");document.querySelectorAll("[data-s]").forEach(e=>e.style.transform=`scaleX(${{eo((t-e.dataset.s)/.35)}})`);'+tail[b:]
    sc='';times=[]
    for k,(an,cls,body) in enumerate(D['scenes']):
        st=0.0 if k==0 else round(t(an)-.18,2); times.append(st)
        sc+=f'<div class="s {cls}" data-t="{st}">\n{body}\n</div>\n'
    sc=re.sub(r'@\[([^\]]+)\]',lambda m:f'{t(m.group(1))-.05:.2f}',sc)
    open(f'{d}/page.html','w').write(head+'<!-- scenes -->\n'+sc+tail)
    cv=open(f'{ROOT}/kit/day-01-cover.html').read()
    cv=cv.replace('Day 1<',f'Day {day}<').replace('AI jhooth<br>kyun<br>bolta hai?',D['cover'][0]).replace('font-size:184px',f"font-size:{D['cover'][1]}px").replace('Aur kab check karna hai',D['cover'][2])
    open(f'{d}/cover.html','w').write(cv)
    low=[(ws[i][0],W[i]) for i in range(len(ws)) if W[i][2]<.25]
    end=W[-1][1]
    print(day,'scenes',len(times),'end',end,'low-score',low)
    mids=[round(b-.35,2) for b in times[1:]]+[round(end-.1,2)]
    open(f'{d}/mids.txt','w').write(' '.join(map(str,mids)))
    return times
if __name__=='__main__':
    from days import DAYS
    for n in map(int,sys.argv[1:] or DAYS): build(n,DAYS[n])
