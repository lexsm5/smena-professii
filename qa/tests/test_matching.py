import json
from pathlib import Path
import pytest

CASES = json.loads((Path(__file__).resolve().parents[2] / 'docs/analysis/reference-skill-sets.json').read_text(encoding='utf-8'))['cases']

@pytest.mark.parametrize('case', CASES, ids=lambda c: c['id'])
def test_reference_unit(app, case):
    assert app.compute_matches(set(case['request']['skills'])) == case['expected']['results']

@pytest.mark.parametrize('case', CASES, ids=lambda c: c['id'])
def test_reference_api(client, case):
    response = client.post('/api/match', json={**case['request'], 'client_id': 'qa-ref'})
    assert response.status_code == 200
    assert response.json() == case['expected']

@pytest.mark.parametrize('skills', [[], ['python'], ['teamwork'], ['communication', 'product'], ['sql','python','statistics'], ['home_repair','electrics','plumbing']])
def test_weighted_formula(app, skills):
    # Independent numeric oracle; stable ordering of tied professions is catalog order.
    raw = [(p['id'], round(100 * sum(w for s,w in p['skills'].items() if s in skills) / sum(p['skills'].values()))) for p in app.PROFESSIONS]
    ranked = sorted((x for x in raw if x[1] > 0), key=lambda x: -x[1])
    above = [x for x in ranked if x[1] >= 20]
    expected = above if len(above) >= 3 else ranked[:5]
    actual = app.compute_matches(set(skills))
    assert [(r['id'],r['pct']) for r in actual] == expected
    for r in actual:
        p = app.PROF_BY_ID[r['id']]
        ordered = sorted(p['skills'], key=lambda s: -p['skills'][s])
        assert r['have'] == [app.SKILL_NAMES[s] for s in ordered if s in skills]
        assert [(m['skill'],m['weight']) for m in r['missing']] == [(app.SKILL_NAMES[s],p['skills'][s]) for s in ordered if s not in skills]

def test_full_match(app):
    for p in app.PROFESSIONS:
        r = next(r for r in app.compute_matches(set(p['skills'])) if r['id'] == p['id'])
        assert r['pct'] == 100 and not r['missing']

def test_threshold_and_ties(app, monkeypatch):
    def prof(i, w):
        # total = 10, selected Python weights 1, 2 or 3
        return {'id':str(i),'name':str(i),'desc':'test','skills':{'python':w,'sql':3,'excel':3,'git':4-w}}
    monkeypatch.setattr(app,'PROFESSIONS',[prof(i,w) for i,w in enumerate([1,2,3,2,1,1])])
    assert [(r['id'],r['pct']) for r in app.compute_matches({'python'})] == [('2',30),('1',20),('3',20)]
    monkeypatch.setattr(app,'PROFESSIONS',[prof(i,w) for i,w in enumerate([1,2,3,1,1,1])])
    assert [(r['id'],r['pct']) for r in app.compute_matches({'python'})] == [('2',30),('1',20),('0',10),('3',10),('4',10)]

def test_repeat_order_duplicates_unknown(client):
    def match(s):
        return client.post('/api/match',json={'skills':s}).json()
    assert match(['sql','python']) == match(['python','sql','sql','unknown_qa']) == match(['sql','python'])
    assert match(['unknown_qa']) == {'results':[]}

@pytest.mark.parametrize('skill,platforms,hint', [('python',['Нетология','Skillbox'],False),('electrics',['Поиск'],True),('teamwork',[],False)])
def test_courses(app, skill, platforms, hint):
    r = app.course_info(skill,2)
    assert r['skill'] == app.SKILL_NAMES[skill] and r['weight'] == 2
    assert [c['platform'] for c in r['courses']] == platforms
    assert bool(r['hint']) == hint
    for c in r['courses']:
        assert c['url'].startswith('https://') and c['title']
        assert c['direct'] == (c['platform'] == 'Нетология')
