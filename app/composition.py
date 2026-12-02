"""依赖注入容器 - API 与 Worker 共享."""



from dataclasses import dataclass  # 导入数据类装饰器

from pathlib import Path  # 导入路径处理模块



from app.config import settings  # 导入全局配置

from app.contexts.advisory.application.agents.main_agent import MainAgent  # 导入主 Agent

from app.contexts.advisory.application.agents.orchestrator import Orchestrator  # 导入编排器

from app.contexts.advisory.application.agents.search_agent import SearchAgent  # 导入搜索子 Agent

from app.contexts.advisory.application.agents.session_registry import SessionRegistry  # 导入会话注册表

from app.contexts.advisory.application.agents.trade_agent import TradeAgent  # 导入交易子 Agent

from app.contexts.advisory.application.usecases.cart_usecases import CartUseCases  # 导入购物车用例

from app.contexts.advisory.application.usecases.checkout_usecase import CheckoutUseCase  # 导入结账用例

from app.contexts.advisory.application.usecases.catalog_search import CatalogSearchUseCase  # 导入商品检索用例

from app.contexts.advisory.infrastructure.catalog.product_catalog import ProductCatalog  # 导入商品目录

from app.contexts.advisory.infrastructure.persistence.repositories import (  # 导入按聚合划分的仓储实现

    SqlCartRepository,

    SqlOrderRepository,

    SqlPreferenceRepository,

    SqlSessionRepository,

)

from app.contexts.advisory.infrastructure.search.hybrid_engine import HybridSearchEngine  # 导入混合检索引擎

from app.infra.cache.backend import CacheBackend  # 导入缓存后端

from app.infra.governance.hub import GovernanceHub  # 导入工程治理门面

from app.infra.llm.client import LLMClient  # 导入 LLM 客户端

from app.infra.messaging.event_bus import EventBus  # 导入事件总线

from app.infra.observability.logger import MetricsCollector, TraceLogger  # 导入指标收集与追踪日志

from app.infra.observability.structured import StructuredLogger  # 导入结构化日志

from app.infra.persistence.engine import Database  # 导入数据库门面

from app.infra.persistence.migrator import run_migrations  # 导入迁移执行入口

from app.infra.registry.agent_registry import AgentRegistry  # 导入 Agent 注册表

from app.infra.industry import IndustryPackage, load_industry, set_active_industry  # 导入行业包

from app.contexts.advisory.domain.tariff import configure_tariff  # 导入关税配置

from app.contexts.bundle import ContextBundle, build_context_bundle  # 导入限界上下文装配

from app.infra.embedding.encoder import TripleTowerEncoder  # 导入三塔编码器

from app.infra.rag.engine import RagEngine  # 导入通用 RAG 引擎

from app.infra.security.audit import AuditLogger  # 导入审计日志

from app.infra.security.auth import AuthService  # 导入鉴权服务

from app.infra.security.jwt import JWTService  # 导入 JWT 服务





# 依赖注入容器，持有应用核心组件引用

@dataclass

class Container:

    llm: LLMClient  # LLM 客户端实例

    db: Database  # 数据库门面（引擎 + 连接池 + 会话工厂）

    preferences: SqlPreferenceRepository  # 用户偏好仓储

    orders: SqlOrderRepository  # 订单仓储

    sessions: SqlSessionRepository  # 会话仓储

    orchestrator: Orchestrator  # 编排器实例

    main_agent: MainAgent  # 主 Agent 实例

    metrics: MetricsCollector  # 指标收集器实例

    trace: TraceLogger  # 追踪日志器实例

    governance: GovernanceHub  # 工程治理门面

    jwt: JWTService  # JWT 签发与校验

    audit: AuditLogger  # 安全审计日志

    auth: AuthService  # 鉴权服务

    event_bus: EventBus  # Redis Stream 事件总线（可降级内存）

    agent_registry: AgentRegistry  # AI Infra Agent 注册表

    industry: IndustryPackage  # 当前激活的行业配置包

    cart_uc: CartUseCases  # 购物车用例

    checkout_uc: CheckoutUseCase  # 结账用例

    bundle: ContextBundle  # 各限界上下文仓储与平台任务



    # 释放外部资源（连接池等），供应用关闭时调用

    async def dispose(self) -> None:

        await self.db.dispose()  # 关闭数据库连接池





# 异步工厂函数：组装并返回完整依赖容器

async def create_container() -> Container:

    settings.ensure_dirs()  # 确保数据目录存在

    app_root = Path(__file__).resolve().parent  # 获取 app 包根目录

    project_root = app_root.parent  # 获取项目根目录

    industries_dir = project_root / settings.industry_dir  # 行业包根目录

    industry = load_industry(settings.industry_id, industries_dir)  # 加载当前行业包

    set_active_industry(industry)  # 写入全局引用供各模块读取

    configure_tariff(  # 注入行业关税策略

        industry.tariff_policies,

        default_rate=industry.tariff_default_rate,

        default_note=industry.tariff_default_note,

    )

    prompts = industry.prompts_path  # Prompt 模板来自行业包

    catalog_path = industry.catalog_path  # 商品目录来自行业包

    knowledge_dir = industry.knowledge_dir if industry.knowledge_dir.is_dir() else project_root / settings.knowledge_dir  # 知识目录优先行业包



    if settings.db_auto_migrate:  # 开发与单副本部署下自动迁移到最新 schema

        await run_migrations(settings.db_url)  # 执行 Alembic 迁移



    db = Database(  # 创建数据库门面并按方言配置连接池

        settings.db_url,

        echo=settings.db_echo,

        pool_size=settings.db_pool_size,

        max_overflow=settings.db_max_overflow,

        pool_recycle=settings.db_pool_recycle,

        busy_timeout_ms=settings.db_busy_timeout_ms,

    )

    if not settings.db_auto_migrate:  # 关闭自动迁移时兜底建表，保证开发环境仍可直接启动

        await db.create_all()



    preferences = SqlPreferenceRepository(db)  # 创建用户偏好仓储

    orders_repo = SqlOrderRepository(db)  # 创建订单仓储

    carts_repo = SqlCartRepository(db)  # 创建购物车仓储

    sessions_repo = SqlSessionRepository(db)  # 创建会话仓储

    bundle = build_context_bundle(db)  # 装配其余限界上下文仓储与平台任务



    catalog = ProductCatalog(catalog_path)  # 商品目录与 SKU 库存



    trace = TraceLogger(settings.data_dir / "logs", structured=StructuredLogger())  # 创建追踪日志器

    metrics = MetricsCollector()  # 创建指标收集器

    jwt = JWTService()  # 创建 JWT 服务

    audit = AuditLogger(settings.data_dir / "logs")  # 创建审计日志器

    auth = AuthService(jwt, audit)  # 创建鉴权服务

    governance = GovernanceHub(metrics=metrics, trace=trace)  # 创建工程治理门面

    llm = LLMClient(governance=governance, metrics=metrics)  # 创建 LLM 客户端并注入治理与指标

    event_bus = EventBus(settings.redis_url, stream_max_len=settings.event_stream_max_len)  # 创建事件总线

    cache = CacheBackend(settings.redis_url, settings.cache_ttl)  # 创建缓存后端

    encoder = TripleTowerEncoder()  # 创建三塔编码器

    rag = RagEngine(encoder=encoder, knowledge_dir=knowledge_dir)  # 创建 RAG 引擎并指向行业知识目录

    await rag.load_sources()  # 加载 Markdown 知识并建立向量索引

    engine = HybridSearchEngine(catalog_path, encoder=encoder)  # 创建混合检索引擎

    catalog_uc = CatalogSearchUseCase(engine, cache, rag=rag, prefs=preferences)  # 创建商品检索用例并接入 RAG 与偏好

    catalog_uc.default_category = industry.default_category  # 注入行业默认分类

    checkout_uc = CheckoutUseCase(orders_repo, carts_repo, catalog)  # 跨境结账用例

    cart_uc = CartUseCases(carts_repo, catalog)  # 购物车用例

    session_registry = SessionRegistry(sessions_repo)  # 创建会话注册表并注入仓储以支持恢复



    search_agent = SearchAgent(llm, catalog_uc, trace, prompts)  # 组装搜索子 Agent

    trade_agent = TradeAgent(llm, checkout_uc, cart_uc, trace, prompts)  # 组装交易子 Agent

    main_agent = MainAgent(  # 组装主 Agent，注入偏好与会话两个领域端口

        llm, catalog_uc, preferences, sessions_repo, search_agent, trade_agent, session_registry, trace, prompts

    )

    orchestrator = Orchestrator(main_agent, trace=trace, metrics=metrics)  # 创建编排器并注入追踪与指标



    agent_registry = AgentRegistry()  # 创建 Agent 注册表

    agent_registry.register(

        "main",

        description="CommerceConcierge 超级调度器",

        context="advisory",

        instance=main_agent,

        tags=["orchestrator", "supervisor"],

    )

    agent_registry.register(

        "search",

        description="商品目录混合检索子 Agent",

        context="advisory",

        instance=search_agent,

        tags=["search", "worker"],

    )

    agent_registry.register(

        "trade",

        description="订单交易子 Agent",

        context="advisory",

        instance=trade_agent,

        tags=["trade", "worker"],

    )



    return Container(  # 返回容器实例

        llm=llm,

        db=db,

        preferences=preferences,

        orders=orders_repo,

        sessions=sessions_repo,

        orchestrator=orchestrator,

        main_agent=main_agent,

        metrics=metrics,

        trace=trace,

        governance=governance,

        jwt=jwt,

        audit=audit,

        auth=auth,

        event_bus=event_bus,

        agent_registry=agent_registry,

        industry=industry,

        cart_uc=cart_uc,

        checkout_uc=checkout_uc,

        bundle=bundle,

    )





_container: Container | None = None  # 进程内全局容器引用，由 ASGI 生命周期在启动时写入




# 保存全局容器引用，供各上下文路由共享

def set_container(instance: Container) -> None:

    global _container  # 声明写入模块级变量

    _container = instance  # 保存容器引用




# 读取全局容器引用，作为 FastAPI 依赖注入的提供者

def get_container() -> Container:

    if _container is None:  # 容器尚未初始化时给出明确错误

        raise RuntimeError("依赖容器尚未初始化，请确认 ASGI 生命周期已启动")  # 替代裸 assert，便于定位

    return _container  # 返回容器实例
