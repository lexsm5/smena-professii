"""Opt-in regression against an isolated migrated deployment, not production."""
import json
import os
import uuid
from pathlib import Path
import httpx
import pytest

ROOT=Path(__file__).resolve().parents[2]
CASES=json.loads((ROOT/'docs/analysis/reference-skill-sets.json').read_text(encoding='utf-8'))['cases']

@pytest.fixture(scope='module')
def deployed():
    url=os.getenv('QA_MIGRATED_URL')
    if not url or os.getenv('QA_ALLOW_TEST_WRITES')!='1':
        pytest.skip('Set QA_MIGRATED_URL and QA_ALLOW_TEST_WRITES=1 for isolated test deployment')
    with httpx.Client(base_url=url.rstrip('/'),timeout=20) as c: yield c

@pytest.mark.parametrize('case',CASES,ids=lambda c:c['id'])
def test_migrated_reference(deployed,case):
    r=deployed.post('/api/match',json={**case['request'],'client_id':'qa-'+uuid.uuid4().hex})
    assert r.status_code==200 and r.json()==case['expected']

def test_migrated_history(deployed):
    a,b=('qa-'+uuid.uuid4().hex for _ in range(2))
    expected=[]
    for skills in [['python'],['sql'],['excel'],['git'],['communication'],['product'],['teamwork'],['git','python']]:
        r=deployed.post('/api/match',json={'skills':skills,'client_id':a}); assert r.status_code==200
        top=r.json()['results'][0]; expected.append((top['name'],top['pct'],len(skills)))
    r=deployed.post('/api/match',json={'skills':['electrics'],'client_id':b}); assert r.status_code==200
    top=r.json()['results'][0]
    def history(cid):
        r=deployed.get('/api/history',params={'client_id':cid}); assert r.status_code==200
        return [(i['profession'],i['pct'],i['skills_count']) for i in r.json()['items']]
    assert history(a)==expected[-6:][::-1] and history(b)==[(top['name'],top['pct'],1)] and history('')==[]

def test_catalog_postgresql(deployed):
    # SQL file supplied by the migration author must return ONE JSON value matching
    # the complete GET /api/catalog contract, including order and professions_total.
    dsn=os.getenv('QA_PG_DSN'); sql_file=os.getenv('QA_PG_CATALOG_SQL')
    if not dsn or not sql_file: pytest.skip('PostgreSQL DSN and actual schema-specific catalog SQL required')
    psycopg=pytest.importorskip('psycopg')
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute('SET TRANSACTION READ ONLY')
            cur.execute(Path(sql_file).read_text(encoding='utf-8'))
            rows=cur.fetchall()
    assert len(rows)==1 and len(rows[0])==1
    expected=rows[0][0]
    if isinstance(expected,str): expected=json.loads(expected)
    r=deployed.get('/api/catalog'); assert r.status_code==200
    actual=r.json(); assert actual==expected
    assert len(actual['groups'])==10 and sum(len(g['skills']) for g in actual['groups'])==86 and actual['professions_total']==69
