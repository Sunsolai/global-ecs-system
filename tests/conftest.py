"""pytest 全局 fixture 与测试环境初始化."""

import os

import sys

from pathlib import Path





# 确保项目根目录优先于系统 PYTHONPATH 中的同名 app 包

_ROOT = Path(__file__).resolve().parent.parent

if str(_ROOT) not in sys.path:

    sys.path.insert(0, str(_ROOT))





import pytest





def pytest_configure(config) -> None:

    """在收集测试前注入 mock 模式与独立数据目录."""

    root = Path(__file__).resolve().parent / "_data"

    root.mkdir(parents=True, exist_ok=True)

    os.environ["GLOBEX_LLM_MODE"] = "mock"

    os.environ["GLOBEX_EMBEDDING_MODE"] = "mock"

    os.environ["GLOBEX_ASR_MODE"] = "mock"

    os.environ["GLOBEX_FFMPEG_MODE"] = "mock"

    os.environ["GLOBEX_AUTH_MODE"] = "dev"

    os.environ["GLOBEX_DATA_DIR"] = str(root)

    os.environ["GLOBEX_DB_URL"] = f"sqlite+aiosqlite:///{root / 'test.db'}"

    os.environ["GLOBEX_EVAL_BASELINE_AUTO_SAVE"] = "false"

    os.environ["GLOBEX_EVAL_JOB_ASYNC"] = "false"

    os.environ["GLOBEX_EVAL_GATE_ENABLED"] = "false"

    os.environ["GLOBEX_DB_AUTO_MIGRATE"] = "true"





@pytest.fixture(scope="session")

def project_root() -> Path:

    """项目根目录."""

    return Path(__file__).resolve().parent.parent





@pytest.fixture(scope="session")

def client():

    """FastAPI TestClient，共享 session 级 lifespan."""

    from fastapi.testclient import TestClient

    from app.presentation.asgi import app

    with TestClient(app) as test_client:

        yield test_client





@pytest.fixture

async def container():

    """异步依赖容器，用例结束后释放连接池."""

    from app.composition import create_container, set_container

    c = await create_container()

    set_container(c)

    try:

        yield c

    finally:

        await c.dispose()
