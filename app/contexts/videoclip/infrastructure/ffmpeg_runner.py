"""视频切片上下文 - FFmpeg live + mock 双实现."""





import shutil  # 导入可执行文件探测

import subprocess  # 导入子进程

import uuid  # 导入 UUID 生成

from pathlib import Path  # 导入路径处理



from app.config import settings  # 导入全局配置

from app.contexts.videoclip.domain.project import ClipResult, PlatformSpec, PLATFORM_DIMENSIONS  # 导入实体





# 检测 ffmpeg 是否可用

def _ffmpeg_available() -> bool:

    return shutil.which("ffmpeg") is not None  # 系统 PATH 中是否存在





# FFmpeg 双模切片执行器

class FfmpegRunner:

    """优先使用 live ffmpeg，不可用时降级 mock."""





    # 生成平台适配切片

    async def generate_clip(

        self,

        *,

        source_uri: str,

        start_sec: float,

        end_sec: float,

        platform: str,

        output_dir: str,

    ) -> ClipResult:

        spec = PlatformSpec(platform) if platform in PlatformSpec._value2member_map_ else PlatformSpec.DOUYIN  # 解析平台

        dims = PLATFORM_DIMENSIONS[spec]  # 取规格参数

        duration = end_sec - start_sec  # 切片时长

        out_root = Path(output_dir)  # 输出目录

        out_root.mkdir(parents=True, exist_ok=True)  # 确保存在

        clip_id = str(uuid.uuid4())[:8]  # 短 ID

        output_path = out_root / f"clip_{clip_id}.mp4"  # 输出文件

        if settings.resolved_ffmpeg_mode() == "mock":  # 强制 mock

            return self._run_mock(

                output_path=output_path,

                spec=spec,

                clip_id=clip_id,

                duration=duration,

            )

        if settings.resolved_ffmpeg_mode() == "live":  # 强制 live

            if _ffmpeg_available() and Path(source_uri).exists():

                return await self._run_live(

                    source_uri=source_uri,

                    start_sec=start_sec,

                    end_sec=end_sec,

                    output_path=output_path,

                    spec=spec,

                    dims=dims,

                    clip_id=clip_id,

                    duration=duration,

                )

            return self._run_mock(

                output_path=output_path,

                spec=spec,

                clip_id=clip_id,

                duration=duration,

            )

        if _ffmpeg_available() and Path(source_uri).exists():  # auto：探测 live

            return await self._run_live(  # 调用 ffmpeg

                source_uri=source_uri,

                start_sec=start_sec,

                end_sec=end_sec,

                output_path=output_path,

                spec=spec,

                dims=dims,

                clip_id=clip_id,

                duration=duration,

            )

        return self._run_mock(  # 降级 mock

            output_path=output_path,

            spec=spec,

            clip_id=clip_id,

            duration=duration,

        )





    # live ffmpeg 切片

    async def _run_live(

        self,

        *,

        source_uri: str,

        start_sec: float,

        end_sec: float,

        output_path: Path,

        spec: PlatformSpec,

        dims: dict,

        clip_id: str,

        duration: float,

    ) -> ClipResult:

        cmd = [  # ffmpeg 命令

            "ffmpeg", "-y",

            "-ss", str(start_sec),

            "-to", str(end_sec),

            "-i", source_uri,

            "-vf", f"scale={dims['width']}:{dims['height']}",

            "-c:v", "libx264",

            "-c:a", "aac",

            str(output_path),

        ]

        subprocess.run(cmd, check=True, capture_output=True)  # 执行切片

        return ClipResult(  # 返回 live 结果

            clip_id=clip_id,

            output_path=str(output_path),

            platform=spec,

            duration_sec=round(duration, 2),

            mode="live",

        )





    # mock 切片：写入占位 manifest

    def _run_mock(

        self,

        *,

        output_path: Path,

        spec: PlatformSpec,

        clip_id: str,

        duration: float,

    ) -> ClipResult:

        manifest = output_path.with_suffix(".mock.json")  # mock 清单文件

        manifest.write_text(  # 写入占位信息

            f'{{"clip_id":"{clip_id}","platform":"{spec.value}","duration":{duration},"mode":"mock"}}',

            encoding="utf-8",

        )

        return ClipResult(  # 返回 mock 结果

            clip_id=clip_id,

            output_path=str(manifest),

            platform=spec,

            duration_sec=round(duration, 2),

            mode="mock",

        )





# Mock 转写与亮点分析器

class MockTranscriptAnalyzer:

    """内联 Mock 转写与亮点检测."""



    mode = "mock"





    async def analyze(self, source_uri: str) -> tuple:

        from app.contexts.videoclip.domain.project import Highlight, TranscriptSegment  # 延迟导入

        from app.infra.industry.seed_data import videoclip_seed  # 行业种子数据

        seed = videoclip_seed()

        transcript = [

            TranscriptSegment(start_sec=float(s["start_sec"]), end_sec=float(s["end_sec"]), text=str(s["text"]))

            for s in seed.get("transcript", [])

        ] or [TranscriptSegment(start_sec=0.0, end_sec=30.0, text="欢迎观看")]

        highlights = [

            Highlight(start_sec=float(h["start_sec"]), end_sec=float(h["end_sec"]), score=float(h["score"]), reason=str(h["reason"]))

            for h in seed.get("highlights", [])

        ] or [Highlight(start_sec=0.0, end_sec=30.0, score=0.8, reason="默认亮点")]

        return transcript, highlights  # 返回分析结果
