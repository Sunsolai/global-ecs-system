"""商品咨询上下文 - ORM 模型（租户隔离 + 审计字段）."""



from datetime import datetime  # 导入日期时间类型



from sqlalchemy import JSON, DateTime, Index, Numeric, String, Text  # 导入列类型与索引

from sqlalchemy.orm import Mapped, mapped_column  # 导入映射工具



from app.infra.persistence.base import Base, TimestampMixin  # 导入声明式基类与审计混入





# 用户长期偏好：以（租户, 用户）为主键，偏好内容以 JSON 存储

class PreferenceModel(Base, TimestampMixin):

    """用户长期偏好：以（租户, 用户）为主键，偏好内容以 JSON 存储."""



    __tablename__ = "preferences"  # 表名



    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 租户标识，多租户分区键

    user_id: Mapped[str] = mapped_column(String(128), primary_key=True)  # 用户标识

    data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)  # 分类 -> 键值 的偏好字典





# 订单：以（租户, 订单号）为主键，金额使用定点数避免浮点误差

class OrderModel(Base, TimestampMixin):

    """订单：以（租户, 订单号）为主键，金额使用定点数避免浮点误差."""



    __tablename__ = "orders"  # 表名



    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 租户标识

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 订单号

    user_id: Mapped[str] = mapped_column(String(128), nullable=False)  # 下单用户

    product_id: Mapped[str] = mapped_column(String(64), nullable=False)  # 商品标识

    product_title: Mapped[str] = mapped_column(String(512), nullable=False)  # 下单时的商品标题快照

    amount: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)  # 订单金额，定点数保证精度

    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="CNY")  # 结算币种

    status: Mapped[str] = mapped_column(String(32), nullable=False)  # 订单状态机当前状态

    placed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)  # 下单时间（业务时间，区别于审计时间）

    lines: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # 订单明细行 JSON

    shipping_address: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # 收货地址 JSON

    subtotal: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False, default=0)  # 商品小计

    tariff_amount: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False, default=0)  # 关税

    shipping_amount: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False, default=0)  # 运费

    total: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False, default=0)  # 应付总额

    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)  # 幂等键

    customs_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")  # 清关状态

    logistics_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")  # 物流状态

    tariff_note: Mapped[str] = mapped_column(String(512), nullable=False, default="")  # 关税说明



    __table_args__ = (

        Index("ix_orders_tenant_user", "tenant_id", "user_id"),  # 按租户与用户查询订单列表的覆盖索引

        Index("ix_orders_tenant_status", "tenant_id", "status"),  # 按状态统计与筛选

        Index("ix_orders_tenant_idempotency", "tenant_id", "idempotency_key", unique=True),  # 幂等键唯一

    )





# 购物车：以（租户, 用户）为主键，行项目 JSON 存储

class CartModel(Base, TimestampMixin):

    """购物车：以（租户, 用户）为主键."""



    __tablename__ = "carts"



    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)

    user_id: Mapped[str] = mapped_column(String(128), primary_key=True)

    lines: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # 购物车行 JSON





# 会话：以（租户, 会话）为主键，保存消息列表与压缩摘要以支撑重启恢复

class SessionModel(Base, TimestampMixin):

    """会话：以（租户, 会话）为主键，保存消息列表与压缩摘要以支撑重启恢复."""



    __tablename__ = "sessions"  # 表名



    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 租户标识

    session_id: Mapped[str] = mapped_column(String(128), primary_key=True)  # 会话标识

    user_id: Mapped[str] = mapped_column(String(128), nullable=False)  # 归属用户

    messages: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # 对话消息列表

    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")  # 上下文压缩摘要



    __table_args__ = (

        Index("ix_sessions_tenant_user", "tenant_id", "user_id"),  # 按租户与用户列出历史会话

    )
