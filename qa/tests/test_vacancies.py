import httpx
import pytest
from unittest.mock import patch

HH = {'found':99,'items':[{'name':f'Job {i}','employer':{'name':'QA'},'alternate_url':f'https://example.test/{i}','salary':s} for i,s in enumerate([
    {'from':50000,'to':70000,'currency':'RUR'}, {'from':81000,'currency':'RUB'}, {'to':102000,'currency':'RUR'}, None, {'from':999999,'currency':'USD'}, None])]}
SJ = {'total':7,'objects':[{'profession':'SJ job','firm_name':'QA','link':'https://example.test/sj','payment_from':40000,'payment_to':60000,'currency':'rub'}]}

@pytest.fixture
def transport(app, monkeypatch):
    original = httpx.AsyncClient
    calls=[]
    def install(handler):
        def wrapped(req):
            calls.append(req)
            return handler(req)
        monkeypatch.setattr(app.httpx,'AsyncClient',lambda **kw: original(transport=httpx.MockTransport(wrapped),**kw))
        return calls
    return install

def vac(client, prof='backend'):
    r=client.post('/api/vacancies',json={'profession_id':prof}); assert r.status_code==200
    return r.json()

def test_hh_mapping_median_limit(client,app,transport,monkeypatch):
    monkeypatch.setattr(app,'_hh_access_token','test-token')
    calls=transport(lambda req:httpx.Response(200,json=HH))
    r=vac(client)
    assert r['available'] and r['source']=='hh.ru' and r['total']==99
    assert r['median_salary']==81000 and len(r['items'])==5
    assert r['items'][0]=={'title':'Job 0','company':'QA','url':'https://example.test/0'}
    assert calls[0].url.host=='api.hh.ru' and calls[0].headers['Authorization']=='Bearer test-token'
    assert calls[0].url.params['text']==app.PROF_BY_ID['backend']['hh_query']

def test_cache_expiry_and_profession_key(client,app,transport):
    calls=transport(lambda req:httpx.Response(200,json=HH))
    with patch.object(app,'time') as clock:
        clock.time.return_value=1000
        first=vac(client)
        clock.time.return_value=1599
        assert vac(client)==first and len(calls)==1
        vac(client,'frontend'); assert len(calls)==2
        clock.time.return_value=1600
        assert vac(client)==first and len(calls)==3

def test_salary_absent(client,transport):
    transport(lambda req:httpx.Response(200,json={'found':1,'items':[{'name':'No salary'}]}))
    r=vac(client); assert r['available'] and r['median_salary'] is None

@pytest.mark.parametrize('status',[401,403,503])
def test_fallback_superjob(client,app,transport,monkeypatch,status):
    monkeypatch.setattr(app,'SJ_KEY','test-key')
    calls=transport(lambda req:httpx.Response(status) if req.url.host=='api.hh.ru' else httpx.Response(200,json=SJ))
    r=vac(client)
    assert [c.url.host for c in calls]==['api.hh.ru','api.superjob.ru']
    assert calls[1].headers['X-Api-App-Id']=='test-key'
    assert r['source']=='SuperJob' and r['available'] and r['median_salary']==50000 and r['total']==7
    assert r['items']==[{'title':'SJ job','company':'QA','url':'https://example.test/sj'}]

@pytest.mark.parametrize('mode',['http','timeout'])
def test_both_fail_core_survives(client,app,transport,monkeypatch,mode):
    monkeypatch.setattr(app,'SJ_KEY','test-key')
    def handler(req):
        if mode=='timeout': raise httpx.ReadTimeout('simulated timeout',request=req)
        return httpx.Response(503)
    calls=transport(handler)
    r=vac(client); assert r['available'] is False and r['reason']
    assert [c.url.host for c in calls]==['api.hh.ru','api.superjob.ru']
    assert vac(client)['available'] is False and len(calls)==4  # failures not cached
    assert client.get('/api/catalog').status_code==200
    match=client.post('/api/match',json={'skills':['python'],'client_id':'fallback'})
    assert match.status_code==200 and match.json()['results'][0]['missing']
    assert any(m['courses'] for m in match.json()['results'][0]['missing'])
    assert len(client.get('/api/history',params={'client_id':'fallback'}).json()['items'])==1

def test_no_superjob_key(client,transport):
    calls=transport(lambda req:httpx.Response(503))
    assert vac(client)['available'] is False and len(calls)==1

def test_oauth_token_cached(client,app,transport,monkeypatch):
    monkeypatch.setattr(app,'HH_CLIENT_ID','qa-id'); monkeypatch.setattr(app,'HH_CLIENT_SECRET','qa-secret')
    calls=transport(lambda req:httpx.Response(200,json={'access_token':'qa-token'} if req.url.path=='/token' else HH))
    assert vac(client)['available'] and vac(client,'frontend')['available']
    assert [c.url.path for c in calls]==['/token','/vacancies','/vacancies']
    assert all(c.headers['Authorization']=='Bearer qa-token' for c in calls[1:])

def test_median_rounding(client,transport):
    transport(lambda req:httpx.Response(200,json={'items':[{'salary':{'from':61550,'currency':'RUR'}}]}))
    assert vac(client)['median_salary']==62000
