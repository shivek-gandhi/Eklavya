from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager
from pathlib import Path
import fitz, json, csv, io, os
from dotenv import load_dotenv
from src.provider import configured
from src.insights import insights
from src.engine import ROOT, COMP, build, docs, get_metrics, ask, file_for, conn
load_dotenv(ROOT/'.env')
@asynccontextmanager
async def lifespan(app):
    build(); yield
app=FastAPI(title='FinSight AI',version='1.0.0',lifespan=lifespan)
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
class Question(BaseModel):
    question:str=Field(min_length=1,max_length=2000)
    companies:list[str]=Field(default_factory=lambda:COMP.copy())
    year:int=2026
@app.get('/')
def home():return FileResponse(ROOT/'static/index.html')
@app.get('/api/status')
def status():
    with conn() as d: seconds=d.execute("select value from meta where key='build_seconds'").fetchone()[0]
    return {'documents':docs(),'build_seconds':seconds,'retrieval':'SQLite FTS5 BM25; optional FAISS + RRF','dense_enabled':os.getenv('ENABLE_DENSE')=='1','provider':os.getenv('LLM_PROVIDER','auto'),'configured_providers':configured()}
@app.get('/api/insights')
def research_insights():return insights()
@app.get('/api/metrics')
def metrics():return get_metrics()
@app.post('/api/ask')
def question(q:Question):
    if not q.companies or any(c not in COMP for c in q.companies) or q.year not in (2025,2026):raise HTTPException(400,'Invalid company or year selection')
    return ask(q.question,q.companies,q.year)
@app.get('/api/evidence/{company}/{page}')
def evidence(company:str,page:int):
    if company not in COMP:raise HTTPException(404,'Unknown company')
    with conn() as db:r=db.execute('select text from pages where company=? and page=?',(company,page)).fetchone()
    if not r:raise HTTPException(404,'Unknown page')
    return {'company':company,'page':page,'text':r['text']}
@app.get('/api/page/{company}/{page}')
def page_image(company:str,page:int):
    if company not in COMP:raise HTTPException(404,'Unknown company')
    with fitz.open(file_for(company)) as d:
        if not 1<=page<=len(d):raise HTTPException(404,'Unknown page')
        p=d[page-1]; zoom=min(2,1700/max(p.rect.width,p.rect.height)); img=p.get_pixmap(matrix=fitz.Matrix(zoom,zoom),alpha=False).tobytes('png')
    return Response(img,media_type='image/png')
@app.get('/api/pdf/{company}')
def original(company:str):
    if company not in COMP:raise HTTPException(404)
    return FileResponse(file_for(company),media_type='application/pdf')
@app.get('/api/export')
def export():
    s=io.StringIO(); fields=['company','metric','year','original','unit','value','normalized_unit','scope','basis','page','printed','formula','citations']; w=csv.DictWriter(s,fieldnames=fields,extrasaction='ignore');w.writeheader()
    for r in get_metrics():w.writerow({**r,'citations':json.dumps(r['citations'],ensure_ascii=False)})
    return Response(s.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=finsight_metrics.csv'})
@app.get('/api/evaluation')
def evaluation():
    p=ROOT/'data/processed/evaluation.json'
    return json.loads(p.read_text()) if p.exists() else {'message':'Run python -m scripts.evaluate first.'}
if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8000)
