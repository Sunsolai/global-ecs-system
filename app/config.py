"""Globex 应用配置."""



from pathlib import Path  # 导入路径处理模块



from pydantic_settings import BaseSettings, SettingsConfigDict  # 导入 Pydantic 配置基类与配置模型





# 应用全局配置类，从环境变量与 .env 文件加载

class Settings(BaseSettings):

    model_config = SettingsConfigDict(env_file=".env", env_prefix="GLOBEX_", extra="ignore")  # 指定 env 文件、前缀及忽略未知字段



    # LLM 大语言模型相关配置

    llm_api_key: str = ""  # LLM API 密钥，空则使用 mock 模式

    llm_base_url: str = "https://api.openai.com/v1"  # LLM API 基础地址

    llm_model: str = "gpt-4o-mini"  # 默认使用的 LLM 模型名称

    llm_mode: str = "auto"  # LLM 运行模式：auto/live/mock



    # Embedding 向量编码与 Rerank 重排序配置

    embedding_model: str = "text-embedding-v4"  # 嵌入模型名称

    embedding_mode: str = "auto"  # 嵌入模式：auto/live/mock

    reranker_url: str = ""  # 重排序服务 URL，可选

    reranker_mode: str = "auto"  # 重排模式：auto/live/mock



    # RAG 知识检索配置

    rag_enabled: bool = True  # 是否启用通用 RAG 知识检索

    knowledge_dir: Path = Path("./knowledge")  # 知识文档目录（行业包未指定时的兜底）

    industry_id: str = "travel_gear"  # 当前激活的行业包 id

    industry_dir: Path = Path("./industries")  # 行业配置包根目录

    rag_chunk_size: int = 400  # RAG 切分单块最大字符数

    rag_chunk_overlap: int = 80  # RAG 切分相邻块重叠字符数

    rag_top_k: int = 3  # RAG 默认召回块数

    rag_hybrid_alpha: float = 0.6  # RAG 混合检索语义通道权重

    asr_mode: str = "auto"  # ASR 模式：auto/live/mock

    asr_model: str = "whisper-1"  # Whisper 模型名

    ffmpeg_mode: str = "auto"  # FFmpeg 模式：auto/live/mock



    # HTTP 服务与数据目录配置

    host: str = "0.0.0.0"  # API 服务监听地址

    port: int = 8000  # API 服务监听端口

    cors_origins: str = ""  # 额外 CORS 允许来源，逗号分隔

    data_dir: Path = Path("./data")  # 本地数据存储目录

    db_url: str = "sqlite+aiosqlite:///./data/globex.db"  # 异步数据库连接 URL，支持 SQLite 与 PostgreSQL

    db_echo: bool = False  # 是否回显 SQL 语句，排障时开启

    db_pool_size: int = 10  # 连接池常驻连接数（PostgreSQL 等服务端数据库生效）

    db_max_overflow: int = 20  # 连接池溢出连接数上限

    db_pool_recycle: int = 1800  # 连接回收秒数，规避服务端主动断连

    db_busy_timeout_ms: int = 5000  # SQLite 写锁等待毫秒数，缓解 app 与 worker 并发写冲突

    db_auto_migrate: bool = True  # 启动时自动执行 Alembic 迁移；多副本部署应关闭并改由发布流程执行

    context_store: str = "sql"  # 限界上下文仓储：sql | json

    dataplatform_scorer: str = "mock"  # 数据质量评分：mock | rule

    worker_max_attempts: int = 3  # 异步任务失败后重新入队的次数上限

    worker_poll_interval: float = 1.0  # Worker 轮询间隔秒数



    # Redis 缓存（可选，无 Redis 时降级为内存缓存）

    redis_url: str = ""  # Redis 连接 URL，空则仅使用内存缓存



    # Agent 智能体迭代与上下文配置

    max_iterations: int = 12  # 主 Agent 最大 ReAct 迭代次数

    sub_agent_max_iterations: int = 6  # 子 Agent 最大迭代次数

    context_breakpoint_tokens: int = 4000  # 上下文压缩触发阈值（估算 token 数）



    # 混合检索权重：语义 / 全文 / 标签

    search_weight_semantic: float = 0.45  # 语义向量相似度权重

    search_weight_fulltext: float = 0.30  # 全文匹配权重

    search_weight_tags: float = 0.25  # 标签匹配权重



    # 工程治理：限流、重试、熔断与超时

    rate_limit_rpm: int = 60  # 每分钟请求限流上限

    retry_max_attempts: int = 3  # 失败重试最大次数

    circuit_breaker_threshold: int = 5  # 熔断器连续失败阈值

    circuit_breaker_timeout: float = 30.0  # 熔断器恢复等待时间（秒）

    tool_timeout: float = 15.0  # 工具调用超时时间（秒）

    tenant_quota_daily_calls: int = 10000  # 每租户 UTC 自然日 LLM 调用配额

    circuit_breaker_half_open_probes: int = 3  # 熔断半开态最大探测次数



    # 可观测性：成本核算与结构化日志

    llm_prompt_cost_per_1k: float = 0.00015  # 每 1K 输入 Token 美元成本（gpt-4o-mini 量级）

    llm_completion_cost_per_1k: float = 0.0006  # 每 1K 输出 Token 美元成本

    observability_json_logs: bool = True  # 是否输出结构化 JSON 日志到 stdout



    # 安全与鉴权：JWT + RBAC + 租户隔离

    auth_mode: str = "dev"  # 鉴权模式：dev 无 token 降级 | strict 强制 JWT

    jwt_secret: str = "globex-dev-secret-change-me"  # JWT 签名密钥，生产必须更换

    jwt_algorithm: str = "HS256"  # JWT 签名算法

    jwt_expire_minutes: int = 1440  # JWT 过期分钟数

    default_tenant_id: str = "default"  # dev 模式默认租户

    default_user_id: str = "default"  # dev 模式默认用户

    cache_ttl: int = 300  # 缓存默认过期时间（秒）



    # 事件总线 / AGUI Stream 配置

    event_stream_key: str = "globex:events"  # Redis Stream 键名

    event_stream_max_len: int = 10000  # Stream 最大保留条数

    stream_chunk_size: int = 8  # mock 流式输出每 chunk 字符数



    # Harness 评测底座：LLM 裁判、grounding 与回归基线

    eval_judge_enabled: bool = True  # 是否启用 LLM-as-Judge

    eval_judge_mode: str = "auto"  # 裁判模式：auto/live/mock

    eval_judge_min_score: float = 3.0  # 裁判最低通过分（1-5）

    eval_grounding_enabled: bool = True  # 是否启用 grounding 检查

    eval_baseline_dir: Path = Path("./data/eval_baselines")  # 回归基线目录

    eval_report_dir: Path = Path("./data/eval_reports")  # 评测报告目录

    eval_baseline_auto_save: bool = True  # 首次全通过时自动固化基线

    eval_regression_warn_pct: float = 0.0  # 通过率下降超过该值视为回归（百分点）

    eval_suite: str = "full"  # 套件模式：smoke | full | industry

    eval_parallelism: int = 1  # 契约用例并发度（advisory 仍串行）

    eval_job_async: bool = True  # 长跑套件是否异步 Job 执行

    eval_job_dir: Path = Path("./data/eval_jobs")  # EvalJob 持久化目录

    eval_gate_enabled: bool = True  # 微调完成后是否跑 Harness 门禁

    eval_gate_min_pass_rate: float = 95.0  # 门禁最低通过率（百分点）

    eval_gate_suite: str = "smoke"  # 门禁使用的套件模式

    eval_bulk_enabled: bool = False  # 是否并入 eval/bulk/*.jsonl 批量用例

    eval_bulk_max_cases: int = 1000  # 批量用例上限

    eval_reward_enabled: bool = True  # OpenJudge 风格多维奖励评分

    eval_reward_write_jsonl: bool = False  # 是否落盘 data/eval_rewards/*.jsonl

    eval_reward_dir: Path = Path("./data/eval_rewards")  # 奖励信号目录

    eval_reflection_enabled: bool = True  # 失败用例离线反思

    eval_reflection_dir: Path = Path("./data/eval_reflections")  # 反思 JSONL 目录



    # 解析实际 LLM 运行模式

    def resolved_llm_mode(self) -> str:

        if self.llm_mode != "auto":  # 非 auto 时直接使用配置值

            return self.llm_mode

        return "live" if self.llm_api_key else "mock"  # auto 模式：有 API Key 用 live，否则 mock



    # 解析实际 Embedding 运行模式

    def resolved_embedding_mode(self) -> str:

        if self.embedding_mode != "auto":  # 非 auto 时直接使用配置值

            return self.embedding_mode

        return "live" if self.llm_api_key else "mock"  # auto 模式：有 API Key 用 live，否则 mock



    # 解析实际 Reranker 运行模式

    def resolved_reranker_mode(self) -> str:

        if self.reranker_mode != "auto":  # 非 auto 时直接使用配置值

            return self.reranker_mode

        return "live" if self.reranker_url else "mock"  # auto 模式：有 URL 用 live，否则 mock



    # 解析实际 Eval Judge 运行模式

    def resolved_eval_judge_mode(self) -> str:

        if self.eval_judge_mode != "auto":  # 非 auto 时直接使用配置值

            return self.eval_judge_mode

        return "live" if self.llm_api_key else "mock"  # auto：有 Key 用 live，否则 mock



    # 解析实际 ASR 运行模式

    def resolved_asr_mode(self) -> str:

        if self.asr_mode != "auto":

            return self.asr_mode

        return "live" if self.llm_api_key else "mock"



    # 解析 FFmpeg 模式（auto 表示运行时探测）

    def resolved_ffmpeg_mode(self) -> str:

        return self.ffmpeg_mode



    # 确保数据目录及子目录存在

    def ensure_dirs(self) -> None:

        self.data_dir.mkdir(parents=True, exist_ok=True)  # 创建数据根目录

        (self.data_dir / "logs").mkdir(exist_ok=True)  # 创建日志目录

        (self.data_dir / "checkpoints").mkdir(exist_ok=True)  # 创建检查点目录

        self.eval_baseline_dir.mkdir(parents=True, exist_ok=True)  # 创建评测基线目录

        (self.eval_baseline_dir / "runs").mkdir(exist_ok=True)  # 创建基线 run 历史目录

        self.eval_report_dir.mkdir(parents=True, exist_ok=True)  # 创建评测报告目录

        self.eval_job_dir.mkdir(parents=True, exist_ok=True)  # 创建评测任务目录





settings = Settings()  # 实例化全局配置单例


