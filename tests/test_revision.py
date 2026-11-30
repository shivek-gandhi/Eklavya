import json
import httpx
import pytest
from fastapi.testclient import TestClient
from app import app
from src import provider
from src.engine import ask, verify_quote
@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for v in ['GROQ_API_KEY','GEMINI_API_KEY','GROK_API_KEY','XAI_API_KEY','LLM_PROVIDER']:monkeypatch.delenv(v,raising=False)
@pytest.mark.parametrize('name,key',[('groq','GROQ_API_KEY'),('gemini','GEMINI_API_KEY'),('grok','GROK_API_KEY')])
def test_provider(name,key,monkeypatch):
    monkeypatch.setenv('LLM_PROVIDER',name);monkeypatch.setenv(key,'fake-test-key')
    def post(url,**kw):
        assert 'fake-test-key' not in url
        assert 'tools' not in kw['json']
        payload={'evidence_ids':[1]};text=json.dumps(payload)
        result={'candidates':[{'content':{'parts':[{'text':text}]}}]} if name=='gemini' else {'choices':[{'message':{'content':text}}]}
        return httpx.Response(200,json=result,request=httpx.Request('POST',url))
    monkeypatch.setattr(provider.httpx,'post',post)
    assert provider.select_evidence('question',[{'id':1,'company':'TCS','text':'evidence'}])==([1],None)
def test_auto_fallback(monkeypatch):
    monkeypatch.setenv('GROQ_API_KEY','fake');monkeypatch.setenv('GEMINI_API_KEY','fake')
    def post(url,**kw):
        if 'groq' in url:return httpx.Response(429,request=httpx.Request('POST',url))
        return httpx.Response(200,json={'candidates':[{'content':{'parts':[{'text':'{"evidence_ids":[1]}'}]}}]},request=httpx.Request('POST',url))
    monkeypatch.setattr(provider.httpx,'post',post)
    assert provider.select_evidence('q',[{'id':1}])==([1],None)
def test_bad_ids(monkeypatch):
    monkeypatch.setenv('GROQ_API_KEY','fake');monkeypatch.setattr(provider.httpx,'post',lambda url,**kw:httpx.Response(200,json={'choices':[{'message':{'content':'{"evidence_ids":[999]}'}}]},request=httpx.Request('POST',url)))
    ids,error=provider.select_evidence('q',[{'id':1}]);assert ids is None and 'ValueError' in error

def test_insights_and_table():
    with TestClient(app) as c:
        result=c.get('/api/insights').json();assert len(result['rows'])==9 and result['missing']==0
        for row in result['rows']:
            assert all(verify_quote(x['company'],x['page'],x['quote']) for x in row['citations'])
        a=c.post('/api/ask',json={'question':'Compare FY26 revenue'}).json();assert len(a['claims'])==3 and all(x['row']['value'] for x in a['claims'])
        html=c.get('/').text;assert 'Executive overview' not in html and 'Evaluation lab' not in html
        assert c.get('/api/pdf/TCS',headers={'Range':'bytes=0-99'}).status_code in (200,206)
