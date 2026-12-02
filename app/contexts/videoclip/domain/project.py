"""视频切片上下文 - 项目与切片领域实体."""





from dataclasses import dataclass, field  # 导入数据类与字段工厂

from datetime import datetime, timezone  # 导入日期时间与 UTC 时区

from enum import Enum  # 导入枚举基类





# 项目状态枚举

class ProjectStatus(str, Enum):

    CREATED = "created"  # 已创建

    TRANSCRIBED = "transcribed"  # 已转写

    CLIPPED = "clipped"  # 已切片





# 目标平台规格枚举

class PlatformSpec(str, Enum):

    DOUYIN = "douyin"  # 抖音 9:16

    XIAOHONGSHU = "xiaohongshu"  # 小红书 3:4

    YOUTUBE_SHORTS = "youtube_shorts"  # YouTube Shorts 9:16





# 平台规格参数映射

PLATFORM_DIMENSIONS = {  # 各平台分辨率与比例

    PlatformSpec.DOUYIN: {"width": 1080, "height": 1920, "max_duration": 60},

    PlatformSpec.XIAOHONGSHU: {"width": 1080, "height": 1440, "max_duration": 90},

    PlatformSpec.YOUTUBE_SHORTS: {"width": 1080, "height": 1920, "max_duration": 60},

}





# 转写片段

@dataclass

class TranscriptSegment:

    start_sec: float  # 起始秒

    end_sec: float  # 结束秒

    text: str  # 文本内容





# 亮点片段

@dataclass

class Highlight:

    start_sec: float  # 起始秒

    end_sec: float  # 结束秒

    score: float  # 亮点得分

    reason: str  # 检测原因





# 切片结果

@dataclass

class ClipResult:

    clip_id: str  # 切片 ID

    output_path: str  # 输出文件路径

    platform: PlatformSpec  # 目标平台

    duration_sec: float  # 时长秒

    mode: str  # live 或 mock





# 视频切片项目聚合根

@dataclass

class VideoProject:

    id: str  # 项目 ID

    source_uri: str  # 源视频 URI

    title: str  # 项目标题

    status: ProjectStatus = ProjectStatus.CREATED  # 项目状态

    transcript: list[TranscriptSegment] = field(default_factory=list)  # 转写片段

    highlights: list[Highlight] = field(default_factory=list)  # 亮点列表

    clips: list[ClipResult] = field(default_factory=list)  # 切片结果

    tenant_id: str = "default"  # 所属租户

    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())  # 创建时间





    # 绑定转写与亮点

    def set_transcript_and_highlights(

        self,

        transcript: list[TranscriptSegment],

        highlights: list[Highlight],

    ) -> None:

        if self.status == ProjectStatus.TRANSCRIBED and self.transcript:

            return  # 已有转写时不覆盖，保证分析可重入

        if self.status == ProjectStatus.CLIPPED and self.transcript:

            return  # 已切片的项目保留既有转写

        self.transcript = transcript  # 绑定转写

        self.highlights = highlights  # 绑定亮点

        self.status = ProjectStatus.TRANSCRIBED  # 流转状态





    # 追加切片结果

    def add_clip(self, clip: ClipResult) -> None:

        self.clips.append(clip)  # 追加切片

        self.status = ProjectStatus.CLIPPED  # 流转状态
