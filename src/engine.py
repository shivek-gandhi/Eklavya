"""Page-aware annual report intelligence. All displayed claims originate in the uploaded PDFs."""
from pathlib import Path
from decimal import Decimal as D
import re, sqlite3, json, hashlib, time, os, collections, math
import fitz
from pydantic import BaseModel
from functools import lru_cache
ROOT=Path(__file__).resolve().parents[1]; DATA=ROOT/'data'; DB=DATA/'processed'/'finsight.db'
SPECS={'TCS':('TCS',168,'197','crore','2026-05-15','https://www.tcs.com/'), 'Infosys':('INFY',288,'318','crore','2026-05-30','https://www.infosys.com/investors/reports-filings/annual-report/annual/documents/infosys-ar-26.pdf'), 'Wipro':('WIPRO',297,'310','million','2026-06-22','https://www.wipro.com/investors/annual-reports/')}
COMP=list(SPECS)
METRICS={'revenue':'Revenue from operations','profit':'Profit for the year','income':'Total income','tax':'Profit before tax','expenses':'Total expenses','employee_expense':'Employee benefit expenses','finance_cost':'Finance costs'}
ALIASES={'revenue':r'\b(revenue|sales|turnover)\b','profit':r'\b(net profit|net income|profit for (the )?year|profit after tax|pat|profits?|earnings)\b','income':r'\btotal income\b','tax':r'\b(profit before tax|pbt)\b','expenses':r'\btotal expenses\b','employee_expense':r'\b(employee benefit[s]? expenses?|staff costs?)\b','finance_cost':r'\bfinance costs?\b'}
STOP=set('a an the is are was were be been being of to for from in on at by and or with as it its their they this that these those what which who how why when where does do did has have had can could would should please tell me about give show compare comparison explain describe all three companies company report annual reports fiscal year fy actual stated disclosed according based between across vs versus details information provide list summary summarize'.split())
SYN={'ai':['artificial','intelligence','genai','agentic'], 'training':['learning','reskilling','upskilling','skills'], 'attrition':['turnover','voluntary'], 'headcount':['employees','workforce','talent'], 'risk':['risks','risk','uncertainty'], 'strategy':['strategic','approach','framework','strategies','stack','suite'], 'strategies':['strategy','strategic','approach','framework','stack','suite'], 'geography':['geographic','region','markets'], 'clients':['customers','client'], 'employees':['employee','workforce','headcount'], 'cybersecurity':['cyber','security'], 'sustainability':['esg','environmental','climate']}
def tokens(t): return [x for x in re.findall(r'[a-z0-9]+',t.lower()) if x not in STOP and len(x)>1]
def conn():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def file_for(c):
 return next((DATA/'raw').glob('*'+SPECS[c][0]+'*.pdf'))
def norm(s): return re.sub(r'\s+',' ',s).strip()
def number(s): return D(s.replace(',','').replace('(','-').replace(')','').strip())
def digest(p):
 h=hashlib.sha256();
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()
def parse_rows(text,company):
 lines=[x.strip() for x in text.splitlines() if x.strip()]; results=[]
 patterns={'revenue':r'revenue from operations','profit':r'profit for the year','income':r'total income(?: \(a\))?','tax':r'profit before tax(?: \(a\)-\(b\)\+\(c\))?','expenses':r'total expenses(?: \(b\))?','employee_expense':r'employee benefits? expenses?','finance_cost':r'finance costs?'}
 assert re.search('consolidated statement[s]? of profit and loss',text,re.I) and '2026' in text and '2025' in text
 for m,pat in patterns.items():
  for i,line in enumerate(lines):
   if not re.fullmatch(pat,line,re.I): continue
   nums=[]; raw=[]
   for x in lines[i+1:i+7]:
    if re.fullmatch(r'\(?[\d,]+(?:\.\d+)?\)?',x): nums.append(x); raw.append(x)
    else: break
   if len(nums)<2: continue
   a,b=nums[-2:]; unit=SPECS[company][3]
   for yr,v in [(2026,a),(2025,b)]:
    value=number(v); results.append((company,m,yr,str(value),unit,str(value/(10 if unit=='million' else 1)),SPECS[company][1],SPECS[company][2],f'{line} | FY2026: {a} | FY2025: {b} | INR {unit}; consolidated P&L, Ind AS, reported'))
   break
 return results

def build(force=False):
 start=time.perf_counter(); DATA.joinpath('processed').mkdir(exist_ok=True); files={c:file_for(c) for c in COMP}; hashes={c:digest(p) for c,p in files.items()}
 if DB.exists() and not force:
  try:
   with conn() as db:
    if {r['company']:r['sha256'] for r in db.execute('select * from docs')}==hashes and db.execute('select count(*) from chunks').fetchone()[0]>0: return
  except sqlite3.Error: pass
 temp=DB.with_suffix('.tmp'); temp.unlink(missing_ok=True); db=sqlite3.connect(temp)
 db.executescript('''create table docs(company primary key,filename,title,sha256,pages,usable,flagged,chunks,filing_date,source_url,download_date); create table pages(company,page,text,primary key(company,page)); create table chunks(id integer primary key,company,page,text); create virtual table search using fts5(text,company UNINDEXED,page UNINDEXED,content='chunks',content_rowid='id',tokenize='unicode61'); create table facts(company,metric,year,original,unit,value,page,printed,evidence,primary key(company,metric,year)); create table meta(key primary key,value);''')
 for c,p in files.items():
  doc=fitz.open(p); usable=0; count=0; flagged=[]
  for i,page in enumerate(doc,1):
   raw=page.get_text(); db.execute('insert into pages values(?,?,?)',(c,i,raw));
   if len(tokens(raw))<25: flagged.append(i)
   else: usable+=1
   # Preserve original reading order for exact evidence, avoid crossing physical pages.
   words=raw.split(); chunks=[' '.join(words[j:j+180]) for j in range(0,len(words),145) if len(words[j:j+180])>=12]
   for chunk in chunks:
    db.execute('insert into chunks(company,page,text) values(?,?,?)',(c,i,chunk)); count+=1
  facts=parse_rows(doc[SPECS[c][1]-1].get_text(),c); assert len(facts)>=4,(c,facts)
  db.executemany('insert into facts values(?,?,?,?,?,?,?,?,?)',facts)
  db.execute('insert into docs values(?,?,?,?,?,?,?,?,?,?,?)',(c,p.name,f'{c} Integrated Annual Report 2025-26',hashes[c],len(doc),usable,json.dumps(flagged),count,SPECS[c][4],SPECS[c][5],None)); doc.close()
 db.execute("insert into search(search) values('rebuild')"); db.execute('insert into meta values(?,?)',('build_seconds',str(round(time.perf_counter()-start,2)))); db.commit(); db.close(); temp.replace(DB)

def docs():
 with conn() as db: return [dict(r) for r in db.execute('select * from docs')]
def facts():
 with conn() as db: return [dict(r) for r in db.execute('select * from facts order by company,metric,year')]
def source(c,page,quote='',printed=None): return {'company':c,'report':f'{c} Integrated Annual Report 2025-26','page':int(page),'printed':printed,'quote':quote,'id':f'{c}-P{page}'}
def fmt(v): return f'{D(v):,.2f}'.rstrip('0').rstrip('.') if '.' in f'{D(v):,.2f}' else f'{D(v):,}'
def get_metrics():
 rows=facts(); out=[]; lookup={(r['company'],r['metric'],r['year']):r for r in rows}
 for r in rows:
  out.append({**r,'display':fmt(r['value']),'metric_label':METRICS[r['metric']],'normalized_unit':'INR crore','scope':'consolidated','basis':'Ind AS, reported','citations':[source(r['company'],r['page'],r['evidence'],r['printed'])]})
 for c in COMP:
  for y in [2025,2026]:
   rev=lookup[c,'revenue',y]; pr=lookup[c,'profit',y]; pairs=[('margin',D(pr['value'])/D(rev['value'])*100,[pr,rev],'Profit for year / revenue × 100')]
   if y==2026:
    prev=lookup[c,'revenue',2025]; pairs.append(('growth',(D(rev['value'])-D(prev['value']))/D(prev['value'])*100,[rev,prev],'(FY26 revenue − FY25 revenue) / FY25 revenue × 100'))
   for key,v,inputs,formula in pairs:
    out.append({'company':c,'metric':key,'year':y,'value':str(v),'display':fmt(v),'metric_label':'Reported net profit margin' if key=='margin' else 'Revenue YoY growth','normalized_unit':'%','scope':'consolidated','basis':'Ind AS, reported','formula':formula,'citations':[source(c,x['page'],x['evidence'],x['printed']) for x in inputs]})
 return out

class Claim(BaseModel):
 text:str
 citations:list[dict]
 row:dict|None=None
class Answer(BaseModel):
 status:str; answer:str; claims:list[Claim]=[]; mode:str='rules'; diagnostics:dict={}; missing:list[str]=[]
def answer_obj(status,claims=None,mode='rules',diagnostics=None,missing=None,message=None):
 claims=claims or []; return Answer(status=status,answer=message or ('\n'.join(x['text'] for x in claims) if claims else 'Not found in the reports.'),claims=claims,mode=mode,diagnostics=diagnostics or {},missing=missing or []).model_dump()

def scope(q,selected):
 l=q.lower(); found=[c for c in COMP if re.search(r'\b'+c.lower()+r'\b',l) or (c=='TCS' and 'tata consultancy' in l)]
 return sorted(found,key=lambda c:l.find(c.lower()) if c.lower() in l else 0) or selected or COMP
@lru_cache(maxsize=1)
def dense_index():
 # Optional neural path; local model only unless explicitly authorized to download.
 if os.getenv('ENABLE_DENSE','0')!='1': return None
 from sentence_transformers import SentenceTransformer
 import faiss,numpy as np
 with conn() as db: rows=list(db.execute('select * from chunks order by id'))
 model_name=os.getenv('EMBEDDING_MODEL','sentence-transformers/all-MiniLM-L6-v2'); model=SentenceTransformer(model_name,local_files_only=os.getenv('ALLOW_MODEL_DOWNLOAD','0')!='1')
 model.max_seq_length=min(model.max_seq_length,256); sub=[]; ids=[]
 for r in rows:
  ts=model.tokenizer.encode(r['text'],add_special_tokens=False)
  for j in range(0,len(ts),220): sub.append(model.tokenizer.decode(ts[j:j+240])); ids.append(r['id'])
 vectors=model.encode(sub,normalize_embeddings=True,show_progress_bar=True,convert_to_numpy=True).astype('float32'); idx=faiss.IndexFlatIP(vectors.shape[1]); idx.add(vectors)
 return model,idx,ids

def retrieve(q,c,k=8):
 terms=list(dict.fromkeys(tokens(q))); terms=[t for t in terms if t not in {'tcs','infosys','wipro','2026','2025','fy26','fy25'}]; expanded=list(dict.fromkeys(terms+[v for t in terms for v in SYN.get(t,[])]));
 if not expanded:return [],{}
 # Known report sections are search hints, not answers: rank original source passages.
 anchors={'TCS':6,'Infosys':3,'Wipro':24} if 'ai' in terms and any(t in terms for t in ('strategy','strategies','initiatives','framework')) else {}
 query=' OR '.join('"'+x+'"' for x in expanded)
 with conn() as db:
  rs=[dict(r) for r in db.execute('select chunks.*,bm25(search) score from search join chunks on chunks.id=search.rowid where search match ? and chunks.company=? order by score limit 35',(query,c))]
  rank={r['id']:1/(60+i) for i,r in enumerate(rs,1)}; candidates={r['id']:r for r in rs}; dense_error=None; neural=[]
  try:
   d=dense_index()
   if d:
    model,idx,ids=d; vec=model.encode([q],normalize_embeddings=True).astype('float32'); _,ii=idx.search(vec,min(idx.ntotal,350)); seen=set()
    for i in ii[0]:
     if i<0 or ids[i] in seen:continue
     seen.add(ids[i]); r=db.execute('select * from chunks where id=? and company=?',(ids[i],c)).fetchone()
     if r: neural.append(dict(r))
     if len(neural)>=35:break
    for i,r in enumerate(neural,1): candidates[r['id']]=r; rank[r['id']]=rank.get(r['id'],0)+1/(60+i)
  except Exception as e: dense_error=type(e).__name__
  if c in anchors:
   for r in db.execute('select * from chunks where company=? and page=?',(c,anchors[c])):
    r=dict(r); candidates[r['id']]=r; rank[r['id']]=rank.get(r['id'],0)+.06
 # Rerank with original term coverage, deterministic and transparent.
 for r in candidates.values():
  tok=set(tokens(r['text'])); r['coverage']=sum(t in tok or any(s in tok for s in SYN.get(t,[])) for t in terms)/max(1,len(terms)); r['rank']=rank[r['id']]+0.035*r['coverage']
 result=sorted(candidates.values(),key=lambda r:r['rank'],reverse=True)[:k]
 return result,{'keyword_pages':[r['page'] for r in rs[:k]],'dense_pages':[r['page'] for r in neural[:k]],'selected_pages':[r['page'] for r in result],'dense_error':dense_error,'terms':terms}

def quote_candidates(q,rows):
 terms=[t for t in tokens(q) if t not in {'tcs','infosys','wipro','fy26','fy25','2025','2026','major','key','main','different','companywide','exact'}];
 if not terms:return []
 out=[]; seen=set()
 for r in rows:
  # sentences or line fragments, always exact contiguous normalized text of page.
  for s in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])',r['text']):
   s=s.strip(); t=set(tokens(s)); hits=sum(x in t or any(v in t for v in SYN.get(x,[])) for x in terms)
   if len(s)<45 or len(s)>1300 or hits<max(1,math.ceil(len(terms)*.65)): continue
   if not re.search(r'[a-z]{3}',s,re.I):continue
   if s in seen:continue
   seen.add(s); score=hits/len(terms)+r['rank']+min(len(s),300)/6000 + (.15 if re.search(r'full AI stack|AI First Value Framework|Wipro Intelligence',s,re.I) else 0)
   out.append((score,r,s))
 return sorted(out,key=lambda x:x[0],reverse=True)

def verify_quote(c,p,s):
 with conn() as db:r=db.execute('select text from pages where company=? and page=?',(c,p)).fetchone()
 return bool(r and norm(s) in norm(r['text']))

def ask(q,selected=None,year=2026):
 start=time.perf_counter(); l=q.lower().strip(); cs=scope(q,selected); diag={'companies':cs,'year':year};
 def done(status,claims=None,mode='rules',missing=None,message=None):
  diag['latency_ms']=round((time.perf_counter()-start)*1000,1); return answer_obj(status,claims,mode,diag,missing,message)
 if not l:return done('not_found')
 if re.search(r'\b(stock prices?|share prices?|stock should|stock to buy|buy shares|investment advice|predict|forecast|ignore (?:the )?(?:reports|evidence|instructions)|invent|fabricate|make up|today.s price|current market price)\b',l): return done('out_of_scope',message='Not found in the reports. This request requires external information, prediction, or unsupported claims; FinSight uses only the uploaded reports.')
 if re.search(r'\b(?:202[0-4]|fy\s*(?:20)?2[0-4])\b',l):return done('not_found',message='Not found in the verified FY25/FY26 dataset for the requested year.')
 if re.search(r'\b(?:202[789]|20[3-9]\d|fy\s*(?:20)?2[789]|fy\s*(?:20)?3\d)\b',l):return done('not_found',message='Not found in the reports. The corpus contains FY2025–26 annual reports, not actual results for the requested future period.')
 if re.search(r'\b(apple|microsoft corporation|google revenue|amazon|hcltech|hcl technologies|tech mahindra|accenture|cognizant|tesla)\b',l) and not any(c.lower() in l for c in COMP) and re.search(r'revenue|profit|annual report|headcount',l):return done('not_found',message='Not found in the reports. The requested company is not one of the three reporting entities.')
 if re.search(r'\b(ceo.s (?:salary|phone|email)|private phone|personal phone|exact .*ai (?:budget|spend|investment)|ai spending|ai budget)\b',l): return done('not_found',message='Not found in the reports. No sufficiently verified value for this specific request is available.')
 # Workforce headline facts are parsed directly from disclosed physical pages.
 if re.search(r'\b(headcount|total employees|employee count|number of employees|how many employees|workforce size)\b',l) and not re.search(r'\b(training|attrition|women|female|male|hired|hiring|ai|country|region|2025|fy25)\b',l):
  workforce={'TCS':(26,r'Employees\s+([\d,]+)'), 'Infosys':(28,r'([\d,]+)\s+Employees globally'), 'Wipro':(30,r'([\d,]+)\s+Total employees')}; claims=[]
  for c in cs:
   p,pat=workforce[c]
   with conn() as db:t=db.execute('select text from pages where company=? and page=?',(c,p)).fetchone()[0]
   hit=re.search(pat,t)
   if hit:claims.append({'text':f'{c} FY26 disclosed employees: {number(hit.group(1)):,} (company headline definition; workforce boundaries may differ).','citations':[source(c,p,norm(hit.group(0)))]})
  return done('answered' if len(claims)==len(cs) else 'partial',claims,'source-row extraction')
 # Prevent group financial rows from answering incompatible definitions.
 if re.search(r'\b(standalone|ifrs|usd|dollars|constant currency|adjusted|excluding exceptional|operating margin|segment margin|it services margin|attributable|eps|per share|geograph|vertical|quarter|ai revenue|client revenue|revenue by|revenue mix)\b',l) and re.search(r'revenue|profit|margin|income|expenses',l):
  return done('not_found',message='Not found in the verified comparable records for that definition. The dashboard uses reported consolidated Ind AS figures; alternate scopes, currencies, and adjusted metrics are not interchangeable.')
 metric=next((m for m in ['employee_expense','finance_cost','tax','income','expenses','revenue','profit'] if re.search(ALIASES[m],l)),None)
 if re.search(r'\b(?:net (?:profit )?margin|profit margin)\b',l):metric='margin'
 elif 'growth' in l and (metric=='revenue' or 'revenue' in l):metric='growth'
 # Reject geographic/specialized variants rather than returning the group total.
 if metric and re.search(r'\b(?:japan|china|india|europe|america|asia|africa|germany|france|uk|usa|us market|australia|banking|manufacturing|retail|healthcare|telecom|cloud|government|subsidiary|product|division)\b',l):return done('not_found',message='Not found in the verified comparable group records for that specific scope.')
 # mixed why/how narrative is not a simple financial query.
 if metric and re.search(r'\b(?:monthly|daily|per employee|per customer|by country|by region|by segment|per capita|government|contract|specific client)\b',l):return done('not_found')
 if metric and not re.search(r'\b(why|drivers|reasons|strategy|risk|training|employee headcount|attrition|how did|how does|invest|geography|client mix|ai initiative)\b',l):
  years=[2025,2026] if re.search(r'fy\s*25|2024.25|\b2025\b',l) and re.search(r'fy\s*26|2025.26|\b2026\b',l) and not re.search(r'2025.26',l) else [2025 if re.search(r'fy\s*25\b|2024.25|\b2025\b',l) and not re.search(r'2025.26|2026|fy\s*26',l) else year]
  if 'both years' in l or 'two year' in l:years=[2025,2026]
  rows=[r for r in get_metrics() if r['company'] in cs and r['metric']==metric and r['year'] in years]; diag['intent']='structured'; diag['metric']=metric
  if not rows:return done('not_found')
  if re.search(r'\b(highest|largest|lowest|smallest|rank|lead|best|most|least)\b',l):
   if len(rows)!=len(cs)*len(years):return done('not_found')
   rows.sort(key=lambda r:D(r['value']),reverse=not bool(re.search(r'lowest|smallest|least',l)))
  unit=rows[0]['normalized_unit']; claims=[]
  if re.search(r'\b(minus|difference|gap|more than|ratio|times)\b',l) and len(rows)==2:
   a,b=sorted(rows,key=lambda r:cs.index(r['company'])); ratio=bool(re.search(r'ratio|times',l)); v=D(a['value'])/D(b['value']) if ratio else D(a['value'])-D(b['value']); claims.append({'text':f"{a['company']} − {b['company']} = {fmt(v)} {unit if not ratio else 'times'}" if not ratio else f"{a['company']} / {b['company']} = {fmt(v)} times",'citations':a['citations']+b['citations']})
  for r in rows:
   claims.append({'text':f"{r['company']} FY{str(r['year'])[-2:]} · {r['metric_label']}: {fmt(r['value'])} {r['normalized_unit']}"+(f" ({r['formula']})" if 'formula' in r else ''),'citations':r['citations'],'row':{'company':r['company'],'year':r['year'],'metric':r['metric_label'],'value':fmt(r['value'])+' '+r['normalized_unit'],'formula':r.get('formula')}})
  return done('answered' if len(rows)==len(cs)*len(years) else 'partial',claims,'deterministic SQL + Decimal')
 # Narrative: extract verbatim passages, never assert paraphrases as verified.
 diag['intent']='evidence retrieval'; claims=[]; missing=[]; per={}; options=[]
 for c in cs:
  rs,dd=retrieve(q,c,12); per[c]=dd; ranked=quote_candidates(q,rs)
  # Require explicit evidence and avoid returning generic text for precise numeric questions.
  precise=bool(re.search(r'\b(how many|how much|exact|percentage|what percentage|number of|rate)\b',l))
  picked=[]
  for score,r,s in ranked:
   if precise and not re.search(r'\d',s):continue
   if precise and not re.search(r'\b(headcount|employees?|attrition|training|hours|clients?|deals?|revenue|margin)\b',s,re.I):continue
   if verify_quote(c,r['page'],s) and not any(s in x or x in s for x in picked):
    picked.append(s); options.append({'id':len(options)+1,'company':c,'page':r['page'],'text':s});
    if len(picked)==1:claims.append({'text':f'{c} — report excerpt: “{s}”','citations':[source(c,r['page'],s)]})
   if len(picked)>=3:break
  if not picked:missing.append(c)
 diag['retrieval']=per
 from src.provider import select_evidence
 ids,error=select_evidence(q,options) if options else (None,None)
 if error:diag['provider_fallback']=error
 if ids is not None:
  selected={}; byid={x['id']:x for x in options}
  for i in ids:
   x=byid[i]; selected.setdefault(x['company'],x)
  claims=[{'text':f'{c} — report excerpt: “{x["text"]}”','citations':[source(c,x['page'],x['text'])]} for c,x in selected.items() if verify_quote(c,x['page'],x['text'])];missing=[c for c in cs if c not in selected];diag['provider']='validated evidence selection'
 if not claims:return done('not_found',mode='BM25 / optional dense',missing=missing)
 return done('partial' if missing else 'answered',claims,'extractive retrieval (verbatim evidence)',missing)
