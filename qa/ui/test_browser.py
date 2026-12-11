import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
import httpx
import pytest
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[2]

@pytest.fixture(scope='module')
def server(tmp_path_factory):
    root=tmp_path_factory.mktemp('ui-app')
    for name in ('main.py','index.html'): shutil.copy2(ROOT/name,root/name)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}'
    env={**os.environ,'HOST':'127.0.0.1','PORT':str(port),'HH_TOKEN':'','HH_CLIENT_ID':'','HH_CLIENT_SECRET':'','SJ_KEY':''}
    def start():
        proc=subprocess.Popen([sys.executable,'main.py'],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                if httpx.get(url+'/api/catalog',timeout=.3).status_code==200: return proc
            except httpx.RequestError: pass
            if proc.poll() is not None: break
            time.sleep(.1)
        proc.terminate(); proc.wait(); pytest.fail('Local server failed to start')
    proc=start()
    def restart():
        nonlocal proc
        proc.terminate(); proc.wait(); proc=start()
    try: yield url,restart
    finally: proc.terminate(); proc.wait()

@pytest.fixture(scope='module')
def browser():
    engine=os.getenv('QA_BROWSER','chromium')
    with sync_playwright() as pw:
        kwargs={'headless':True}
        if os.getenv('QA_BROWSER_CHANNEL'): kwargs['channel']=os.environ['QA_BROWSER_CHANNEL']
        elif engine=='chromium' and shutil.which('chromium'): kwargs['executable_path']=shutil.which('chromium')
        b=getattr(pw,engine).launch(**kwargs)
        yield b
        b.close()

@pytest.fixture
def page(browser,server):
    context=browser.new_context(viewport={'width':1280,'height':900})
    page=context.new_page(); page.set_default_timeout(3000)
    page.goto(server[0]); expect(page.locator('.chip')).to_have_count(86)
    yield page
    context.close()

def choose(page,name='Python'):
    page.get_by_role('button',name=name,exact=True).click()

def match(page):
    page.locator('#go').click(); expect(page.locator('.row').first).to_be_visible(timeout=5000)

def test_select_search_reset(page):
    page.locator('#search').fill('Python'); expect(page.locator('.chip:visible')).to_have_count(1)
    choose(page); expect(page.get_by_role('button',name='Python',exact=True)).to_have_attribute('aria-pressed','true')
    page.locator('#search').fill(''); choose(page,'Git'); expect(page.locator('#count')).to_have_text('Выбрано: 2')
    choose(page,'Git'); expect(page.locator('#count')).to_have_text('Выбрано: 1')
    page.locator('#clear').click(); expect(page.locator('#count')).to_have_text('Выбрано: 0')
    expect(page.locator('#go')).to_be_disabled(); expect(page.locator('.chip[aria-pressed=true]')).to_have_count(0)

@pytest.mark.parametrize('width',[360,1280])
@pytest.mark.parametrize('theme',['light','dark'])
def test_main_route(browser,server,width,theme):
    context=browser.new_context(viewport={'width':width,'height':800},color_scheme=theme)
    try:
        p=context.new_page(); p.goto(server[0]); expect(p.locator('.chip')).to_have_count(86)
        choose(p,'Общение с клиентами'); choose(p,'Продуктовое мышление'); match(p)
        expect(p.locator('.row')).to_have_count(8); p.locator('.more-btn').click(); expect(p.locator('.row')).to_have_count(17)
        p.locator('.row summary').first.click(); expect(p.locator('.row').first.locator('.need')).to_be_visible()
        assert p.locator('.row').first.locator('.course-link').count()>0
        assert p.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        expect(p.locator('#historyBox')).to_be_visible()
    finally: context.close()

def test_history_profiles_reload_restart(browser,server):
    a=browser.new_context(); b=browser.new_context()
    try:
        p=a.new_page(); p.goto(server[0]); expect(p.locator('.chip')).to_have_count(86); choose(p); match(p)
        expect(p.locator('.hist-item')).to_have_count(1); cid=p.evaluate("localStorage.getItem('cid')")
        q=b.new_page(); q.goto(server[0]); expect(q.locator('.chip')).to_have_count(86)
        assert q.evaluate("localStorage.getItem('cid')") != cid
        expect(q.locator('#historyBox')).to_be_hidden(); choose(q,'Git'); match(q); expect(q.locator('.hist-item')).to_have_count(1)
        server[1](); p.reload(); q.reload(); expect(p.locator('.hist-item')).to_have_count(1); expect(q.locator('.hist-item')).to_have_count(1)
        assert p.evaluate("localStorage.getItem('cid')")==cid
        assert p.locator('.hist-item').inner_text()!=q.locator('.hist-item').inner_text()
    finally: a.close(); b.close()

def test_vacancy_unavailable_ui(page):
    page.route('**/api/vacancies',lambda route:route.fulfill(json={'available':False,'reason':'QA simulated failure'}))
    choose(page); match(page); page.locator('.row summary').first.click(); page.locator('.vac-btn').first.click()
    expect(page.locator('.vac-note')).to_contain_text('Вакансии сейчас недоступны')
    expect(page.locator('.row').first.locator('.need')).to_be_visible(); expect(page.locator('#historyBox')).to_be_visible()

def test_empty_search_message(page):
    page.locator('#search').fill('qa-no-such-skill'); expect(page.locator('.chip:visible')).to_have_count(0)
    expect(page.locator('#groups')).to_contain_text(re.compile('ничего не найдено|не найден|нет совпадений',re.I),timeout=1000)

def test_clear_disabled_when_empty(page):
    expect(page.locator('#clear')).to_be_disabled(timeout=1000)

def test_match_pending_disabled(page):
    # Hold the network response; no real vacancy API involved.
    page.route('**/api/match',lambda route:None)
    choose(page); page.locator('#go').click(); expect(page.locator('#results')).to_contain_text('Считаем')
    expect(page.locator('#go')).to_be_disabled(timeout=1000)

def test_catalog_http_error(page):
    page.route('**/api/catalog',lambda route:route.fulfill(status=503,json={'detail':'unavailable'}))
    page.reload(); expect(page.locator('#groups')).to_contain_text(re.compile('не загруз|ошиб|недоступ',re.I),timeout=1500)

def test_match_http_error(page):
    page.route('**/api/match',lambda route:route.fulfill(status=503,json={'detail':'unavailable'}))
    choose(page); page.locator('#go').click(); expect(page.locator('#results')).to_contain_text(re.compile('не удалось|ошиб|недоступ',re.I))

def test_mobile_actions_fixed(page):
    page.set_viewport_size({'width':360,'height':800})
    page.evaluate('window.scrollTo(0,0)')
    box=page.locator('.actions').bounding_box()
    assert box and 0 <= box['y'] and box['y']+box['height'] <= 802, 'Panel is outside viewport'
    page.evaluate('window.scrollTo(0,document.body.scrollHeight)')
    after=page.locator('.actions').bounding_box()
    assert abs(after['y']-box['y'])<=2, 'Panel moves during scroll'

def test_results_count(page):
    choose(page); match(page); expect(page.locator('.results-title')).to_contain_text('4',timeout=1000)

def test_history_date_format(page):
    choose(page); match(page); expect(page.locator('.hist-meta').first).to_contain_text(re.compile(r'\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}'),timeout=1000)
