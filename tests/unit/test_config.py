"""Settings 模式解析单元测试."""

import os

from app.config import Settings





def test_resolved_llm_mode_mock_without_key(monkeypatch) -> None:

    monkeypatch.delenv("GLOBEX_LLM_API_KEY", raising=False)

    s = Settings(llm_mode="auto", llm_api_key="")

    assert s.resolved_llm_mode() == "mock"





def test_resolved_llm_mode_live_with_key(monkeypatch) -> None:

    s = Settings(llm_mode="auto", llm_api_key="sk-test")

    assert s.resolved_llm_mode() == "live"





def test_resolved_llm_mode_explicit_mock() -> None:

    s = Settings(llm_mode="mock", llm_api_key="sk-test")

    assert s.resolved_llm_mode() == "mock"





def test_resolved_asr_mode_auto() -> None:

    s = Settings(asr_mode="auto", llm_api_key="")

    assert s.resolved_asr_mode() == "mock"

    s2 = Settings(asr_mode="auto", llm_api_key="sk-test")

    assert s2.resolved_asr_mode() == "live"





def test_resolved_ffmpeg_mode_passthrough() -> None:

    s = Settings(ffmpeg_mode="mock")

    assert s.resolved_ffmpeg_mode() == "mock"
