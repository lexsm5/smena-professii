import importlib.util
import shutil
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]

@pytest.fixture(scope='session')
def project(tmp_path_factory):
    path = tmp_path_factory.mktemp('app')
    for name in ('main.py', 'index.html'):
        shutil.copy2(ROOT / name, path / name)
    return path

@pytest.fixture(scope='session')
def app_module(project):
    with pytest.MonkeyPatch.context() as mp:
        for key in ('HH_TOKEN', 'HH_CLIENT_ID', 'HH_CLIENT_SECRET', 'SJ_KEY'):
            mp.delenv(key, raising=False)
        spec = importlib.util.spec_from_file_location('qa_subject', project / 'main.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield module

@pytest.fixture
def app(app_module, tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, 'DB_PATH', str(tmp_path / 'history.db'))
    monkeypatch.setattr(app_module, '_vac_cache', {})
    monkeypatch.setattr(app_module, '_hh_access_token', '')
    monkeypatch.setattr(app_module, '_hh_token_lock', None)
    app_module.init_db()
    return app_module

@pytest.fixture
def client(app):
    with TestClient(app.app) as c:
        yield c
