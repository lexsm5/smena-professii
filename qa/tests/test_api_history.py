import sqlite3
import pytest

def test_catalog(client):
    res = client.get('/api/catalog')
    assert res.status_code == 200
    d = res.json(); groups = d['groups']; skills = [s for g in groups for s in g['skills']]
    assert len(groups) == len({g['id'] for g in groups}) == 10
    assert len(skills) == len({s['id'] for s in skills}) == 86
    assert all(s['name'] for s in skills) and d['professions_total'] == 69

def test_openapi_and_index(client):
    assert client.get('/').status_code == 200
    assert client.get('/docs').status_code == 200
    paths = client.get('/openapi.json').json()['paths']
    for path, method in [('/api/catalog','get'),('/api/match','post'),('/api/vacancies','post'),('/api/history','get')]:
        assert method in paths[path]

@pytest.mark.parametrize('path,payload', [('/api/match',{}),('/api/match',{'skills':'python'}),('/api/vacancies',{})])
def test_invalid_request(client,path,payload):
    assert client.post(path,json=payload).status_code == 422

def test_unknown_profession(client):
    r = client.post('/api/vacancies',json={'profession_id':'qa_unknown'})
    assert r.status_code == 200 and r.json()['available'] is False

def test_history_limit_isolation_persistence(client, app):
    def match(skills,cid):
        r=client.post('/api/match',json={'skills':skills,'client_id':cid}); assert r.status_code==200
        top=r.json()['results'][0]
        return {'profession':top['name'],'pct':top['pct'],'skills_count':len(set(skills))}
    a=[match(s,'a') for s in [['python'],['sql'],['excel'],['git'],['communication'],['product'],['teamwork']]]
    b=match(['electrics'],'b')
    def history(cid):
        r=client.get('/api/history',params={'client_id':cid}); assert r.status_code==200
        return [{k:v for k,v in i.items() if k!='time'} for i in r.json()['items']]
    assert history('a')==a[-6:][::-1] and history('b')==[b]
    assert history('')==history('not-used')==[]
    assert client.post('/api/match',json={'skills':[],'client_id':'a'}).json()=={'results':[]}
    assert history('a')==a[-6:][::-1]
    app.init_db()  # reinitialization of the same on-disk database
    assert history('a')==a[-6:][::-1]
    with sqlite3.connect(app.DB_PATH) as conn:
        assert conn.execute('select count(*) from match_history').fetchone()[0]==8

def test_history_id_truncated_and_parameterized(client,app):
    cid="' OR 1=1 --"+'x'*80
    assert client.post('/api/match',json={'skills':['python'],'client_id':cid}).status_code==200
    assert len(client.get('/api/history',params={'client_id':cid}).json()['items'])==1
    assert client.get('/api/history',params={'client_id':'other'}).json()=={'items':[]}
    with sqlite3.connect(app.DB_PATH) as conn:
        assert conn.execute('select client_id from match_history').fetchone()[0]==cid[:64]
