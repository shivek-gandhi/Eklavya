import pytest
from src.engine import *
from scripts.evaluate import CASES
from fastapi.testclient import TestClient
from app import app
@pytest.fixture(scope='session',autouse=True)
def setup():build()
@pytest.mark.parametrize('q,status,substring,pages',CASES)
def test_qa(q,status,substring,pages):
 a=ask(q);assert a['status']==status;assert substring.lower() in a['answer'].lower();assert set(pages)<={(c['company'],c['page']) for x in a['claims'] for c in x['citations']}
def test_extraction():
 assert sum(x['pages'] for x in docs())==1306
 assert sum(x['chunks'] for x in docs())==4627
 for d in docs():assert digest(file_for(d['company']))==d['sha256']
def test_number_normalization():
 assert number('2,67,021')==D('267021');assert number('(1,234)')==D('-1234')
 rows=facts();assert next(r['value'] for r in rows if r['company']=='Wipro' and r['year']==2026 and r['metric']=='revenue')=='92624'
def test_quote_validation():
 assert verify_quote('Infosys',3,'Infosys Topaz™');assert not verify_quote('Infosys',3,'Totally invented quote');assert not verify_quote('Infosys',999,'fake')
def test_http():
 with TestClient(app) as c:
  assert c.get('/').status_code==200;assert c.get('/api/status').status_code==200;assert c.get('/api/metrics').status_code==200
  assert c.post('/api/ask',json={'question':'TCS revenue'}).json()['status']=='answered'
  assert c.get('/api/page/TCS/168').content.startswith(b'\x89PNG');assert c.get('/api/page/TCS/999').status_code==404
  assert c.get('/api/evidence/Infosys/288').status_code==200;assert c.get('/api/export').status_code==200
  assert c.post('/api/ask',json={'question':'revenue','companies':['fake']}).status_code==400
