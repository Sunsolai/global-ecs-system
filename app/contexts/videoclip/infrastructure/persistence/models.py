"""视频切片上下文 - ORM 模型."""



from sqlalchemy import JSON, Index, String  # 导入列类型与索引

from sqlalchemy.orm import Mapped, mapped_column  # 导入映射工具



from app.infra.persistence.base import Base, TimestampMixin  # 导入声明式基类与审计混入





# 视频项目

class VideoProjectModel(Base, TimestampMixin):

    """视频项目元数据。切片文件仍在磁盘."""



    __tablename__ = "vc_projects"  # 表名

    __table_args__ = (Index("ix_vc_projects_tenant_status", "tenant_id", "status"),)  # 按状态列表



    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 租户

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 项目 ID

    source_uri: Mapped[str] = mapped_column(String(1024), nullable=False)  # 源视频

    title: Mapped[str] = mapped_column(String(512), nullable=False)  # 标题

    status: Mapped[str] = mapped_column(String(32), nullable=False)  # 状态

    transcript: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # 转写

    highlights: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # 亮点

    clips: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # 切片元数据
