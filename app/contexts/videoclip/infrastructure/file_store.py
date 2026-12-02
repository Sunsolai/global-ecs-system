"""视频切片上下文 - JSON 项目仓储."""





import json  # 导入 JSON 序列化

from dataclasses import asdict  # 导入 dataclass 转字典

from pathlib import Path  # 导入路径处理



from app.contexts.videoclip.domain.project import (  # 导入领域实体

    ClipResult,

    Highlight,

    PlatformSpec,

    ProjectStatus,

    TranscriptSegment,

    VideoProject,

)





DEFAULT_STORE = Path("data/videoclip_projects")  # 项目 JSON 存储





# 项目实体转字典

def _project_to_dict(project: VideoProject) -> dict:

    return {  # 手动序列化

        "id": project.id,

        "source_uri": project.source_uri,

        "title": project.title,

        "status": project.status.value,

        "transcript": [asdict(t) for t in project.transcript],

        "highlights": [asdict(h) for h in project.highlights],

        "clips": [

            {

                "clip_id": c.clip_id,

                "output_path": c.output_path,

                "platform": c.platform.value,

                "duration_sec": c.duration_sec,

                "mode": c.mode,

            }

            for c in project.clips

        ],

        "created_at": project.created_at,

        "tenant_id": project.tenant_id,

    }





# 字典转项目实体

def _project_from_dict(data: dict) -> VideoProject:

    project = VideoProject(  # 重建项目

        id=data["id"],

        source_uri=data["source_uri"],

        title=data["title"],

        status=ProjectStatus(data.get("status", "created")),

        transcript=[TranscriptSegment(**t) for t in data.get("transcript", [])],

        highlights=[Highlight(**h) for h in data.get("highlights", [])],

        created_at=data.get("created_at", ""),

        tenant_id=data.get("tenant_id", "default"),

    )

    for c in data.get("clips", []):  # 重建切片

        project.clips.append(ClipResult(

            clip_id=c["clip_id"],

            output_path=c["output_path"],

            platform=PlatformSpec(c["platform"]),

            duration_sec=c["duration_sec"],

            mode=c["mode"],

        ))

    return project  # 返回实体





# JSON 文件项目仓储

class JsonProjectRepository:

    """将视频项目持久化到 data/videoclip_projects/."""





    def __init__(self, root: Path | None = None) -> None:

        self._root = root or DEFAULT_STORE  # 存储根目录

        self._root.mkdir(parents=True, exist_ok=True)  # 确保目录存在





    def _path(self, project_id: str) -> Path:

        return self._root / f"{project_id}.json"  # 一项目一文件





    async def save(self, project: VideoProject) -> None:

        self._path(project.id).write_text(  # 写入 JSON

            json.dumps(_project_to_dict(project), ensure_ascii=False, indent=2),

            encoding="utf-8",

        )





    async def get_by_id(self, project_id: str, tenant_id: str | None = None) -> VideoProject | None:

        path = self._path(project_id)  # 目标文件

        if not path.exists():

            return None  # 不存在

        project = _project_from_dict(json.loads(path.read_text(encoding="utf-8")))  # 反序列化

        if tenant_id is not None and project.tenant_id != tenant_id:  # 租户不匹配

            return None

        return project



    async def list_projects(self, tenant_id: str) -> list[VideoProject]:

        projects: list[VideoProject] = []  # 结果

        for path in sorted(self._root.glob("*.json")):  # 遍历文件

            project = _project_from_dict(json.loads(path.read_text(encoding="utf-8")))  # 反序列化

            if project.tenant_id == tenant_id:  # 仅本租户

                projects.append(project)

        return projects
