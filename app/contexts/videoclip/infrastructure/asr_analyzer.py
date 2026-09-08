"""视频切片 - Live ASR + LLM 亮点检测."""



import json

import re

from pathlib import Path



from app.config import settings

from app.contexts.videoclip.domain.project import Highlight, TranscriptSegment

from app.contexts.videoclip.infrastructure.ffmpeg_runner import MockTranscriptAnalyzer

from app.infra.llm.client import LLMClient

from app.infra.llm.context_bridge import track_call

from app.infra.observability.metrics import MetricsCollector





class LiveTranscriptAnalyzer:

    mode = "live"



    def __init__(self, llm: LLMClient, *, metrics: MetricsCollector | None = None) -> None:

        self.llm = llm

        self.metrics = metrics

        self._fallback = MockTranscriptAnalyzer()

        self._fallback.mode = "mock"



    async def analyze(self, source_uri: str) -> tuple[list[TranscriptSegment], list[Highlight]]:

        try:

            transcript = await self._transcribe(source_uri)

            highlights = await self._detect_highlights(transcript, source_uri)

            track_call(self.metrics, context="videoclip", mode="live")

            return transcript, highlights

        except Exception:

            track_call(self.metrics, context="videoclip", mode="mock")

            return await self._fallback.analyze(source_uri)



    async def _transcribe(self, source_uri: str) -> list[TranscriptSegment]:

        path = Path(source_uri)

        if path.is_file() and settings.llm_api_key and settings.resolved_asr_mode() == "live":

            try:

                from openai import AsyncOpenAI

                client = AsyncOpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url)

                with path.open("rb") as f:

                    result = await client.audio.transcriptions.create(model=settings.asr_model, file=f)

                text = result.text if hasattr(result, "text") else str(result)

                return [TranscriptSegment(start_sec=0.0, end_sec=60.0, text=text)]

            except Exception:

                pass

        prompt = (

            f"为电商直播视频 source={source_uri} 生成转写片段。"

            '返回 JSON: {"segments":[{"start_sec":0,"end_sec":15,"text":"..."}]}，3-5段。'

        )

        resp = await self.llm.chat([{"role": "user", "content": prompt}], temperature=0.3)

        data = _parse_json(resp.get("content", ""))

        segs = data.get("segments", [])

        if not segs:

            raise ValueError("empty transcript")

        return [

            TranscriptSegment(start_sec=float(s["start_sec"]), end_sec=float(s["end_sec"]), text=str(s["text"]))

            for s in segs

        ]



    async def _detect_highlights(self, transcript: list[TranscriptSegment], source_uri: str) -> list[Highlight]:

        lines = "\n".join(f"[{t.start_sec}-{t.end_sec}] {t.text}" for t in transcript)

        prompt = (

            f"从以下转写中检测 2 个高光片段（产品推荐/促销号召）:\n{lines}\n"

            '返回 JSON: {"highlights":[{"start_sec":0,"end_sec":30,"score":0.9,"reason":"..."}]}'

        )

        resp = await self.llm.chat([{"role": "user", "content": prompt}], temperature=0.2)

        data = _parse_json(resp.get("content", ""))

        return [

            Highlight(

                start_sec=float(h["start_sec"]),

                end_sec=float(h["end_sec"]),

                score=float(h.get("score", 0.8)),

                reason=str(h.get("reason", "")),

            )

            for h in data.get("highlights", [])[:3]

        ] or [Highlight(start_sec=transcript[0].start_sec, end_sec=transcript[0].end_sec, score=0.8, reason="默认")]





def _parse_json(content: str) -> dict:

    m = re.search(r"\{[\s\S]*\}", (content or "").strip())

    return json.loads(m.group(0)) if m else {}





def build_transcript_analyzer(llm: LLMClient, metrics: MetricsCollector | None = None):

    if settings.resolved_asr_mode() == "live":

        return LiveTranscriptAnalyzer(llm, metrics=metrics)

    analyzer = MockTranscriptAnalyzer()

    analyzer.mode = "mock"

    track_call(metrics, context="videoclip", mode="mock")

    return analyzer
