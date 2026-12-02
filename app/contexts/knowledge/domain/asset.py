"""知识平台上下文 - 多模态资产领域实体."""





from dataclasses import dataclass, field  # 导入数据类与字段工厂

from datetime import datetime, timezone  # 导入日期时间与 UTC 时区

from enum import Enum  # 导入枚举基类





# 资产模态类型枚举

class AssetModality(str, Enum):

    TEXT = "text"  # 文本

    IMAGE = "image"  # 图片

    VIDEO = "video"  # 视频





# 资产审核状态枚举

class AssetReviewStatus(str, Enum):

    DRAFT = "draft"  # 草稿

    PENDING = "pending"  # 待审核

    APPROVED = "approved"  # 已通过

    REJECTED = "rejected"  # 已驳回

    VECTORIZED = "vectorized"  # 已向量化





# 知识资产领域实体

@dataclass

class KnowledgeAsset:

    id: str  # 资产唯一标识

    title: str  # 资产标题

    modality: AssetModality  # 模态类型

    content_uri: str  # 内容存储路径或 URI

    metadata: dict = field(default_factory=dict)  # 扩展元数据

    version: int = 1  # 版本号

    review_status: AssetReviewStatus = AssetReviewStatus.DRAFT  # 审核状态

    vector_id: str | None = None  # 向量索引 ID

    tenant_id: str = "default"  # 所属租户，缺省兼容旧数据

    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())  # 创建时间

    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())  # 更新时间





    # 提交审核：草稿或驳回状态可提交

    def submit_for_review(self) -> None:

        if self.review_status not in (AssetReviewStatus.DRAFT, AssetReviewStatus.REJECTED):

            raise ValueError(f"当前状态 {self.review_status} 不可提交审核")

        self.review_status = AssetReviewStatus.PENDING  # 流转为待审核

        self.updated_at = datetime.now(timezone.utc).isoformat()  # 刷新更新时间





    # 审核通过

    def approve(self) -> None:

        if self.review_status != AssetReviewStatus.PENDING:

            raise ValueError("仅待审核资产可通过审核")

        self.review_status = AssetReviewStatus.APPROVED  # 标记已通过

        self.updated_at = datetime.now(timezone.utc).isoformat()  # 刷新更新时间





    # 标记已向量化

    def mark_vectorized(self, vector_id: str) -> None:

        if self.review_status == AssetReviewStatus.VECTORIZED and self.vector_id:

            return  # 已向量化则保持幂等

        if self.review_status != AssetReviewStatus.APPROVED:

            raise ValueError("仅已审核通过的资产可向量化")

        self.vector_id = vector_id  # 绑定向量 ID

        self.review_status = AssetReviewStatus.VECTORIZED  # 流转为已向量化

        self.updated_at = datetime.now(timezone.utc).isoformat()  # 刷新更新时间
