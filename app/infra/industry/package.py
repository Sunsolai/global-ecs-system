"""行业配置包加载器 - 将 Prompt / 目录 / 关税 / Mock 等外部化."""



from dataclasses import dataclass, field  # 导入数据类

from pathlib import Path  # 导入路径处理

from typing import Any  # 导入泛型



import yaml  # 导入 YAML 解析





# 行业配置包：manifest 驱动的可插拔行业定义

@dataclass

class IndustryPackage:

    id: str  # 行业包唯一标识

    display_name: str  # 展示名称

    default_category: str  # 默认商品分类

    preference_namespace: str  # 偏好命名空间

    brand_name: str  # 品牌/平台展示名

    root: Path  # 行业包根目录

    platforms: list[str] = field(default_factory=list)  # 并行检索平台列表

    _manifest: dict[str, Any] = field(default_factory=dict, repr=False)  # 原始 manifest

    _tariff: dict[str, Any] = field(default_factory=dict, repr=False)  # 关税配置

    _intent: dict[str, Any] = field(default_factory=dict, repr=False)  # 意图/fork 规则

    _mock: dict[str, Any] = field(default_factory=dict, repr=False)  # Mock LLM 规则

    _ui: dict[str, Any] = field(default_factory=dict, repr=False)  # 前端引导文案

    _seed: dict[str, Any] = field(default_factory=dict, repr=False)  # 合成/mock 种子数据



    # Prompt YAML 路径（main/search/trade Agent）

    @property

    def prompts_path(self) -> Path:

        rel = self._manifest.get("prompts", "prompts/agents.yaml")

        return self.root / rel



    # 商品目录 JSON 路径

    @property

    def catalog_path(self) -> Path:

        rel = self._manifest.get("catalog", "catalog/products.json")

        return self.root / rel



    # RAG 知识目录

    @property

    def knowledge_dir(self) -> Path:

        rel = self._manifest.get("knowledge_dir", "knowledge")

        return self.root / rel



    # 评测用例 YAML 路径

    @property

    def eval_cases_path(self) -> Path:

        rel = self._manifest.get("eval_cases", "eval/cases.yaml")

        return self.root / rel



    # 关税策略表：(country, category) -> {duty_rate, note}

    @property

    def tariff_policies(self) -> dict[tuple[str, str], dict[str, Any]]:

        out: dict[tuple[str, str], dict[str, Any]] = {}

        for item in self._tariff.get("policies", []):

            key = (str(item["country"]).upper(), str(item["category"]))

            out[key] = {"duty_rate": float(item["duty_rate"]), "note": item.get("note", "")}

        return out



    @property

    def tariff_default_rate(self) -> float:

        return float(self._tariff.get("default_rate", 0.10))



    @property

    def tariff_default_note(self) -> str:

        return str(self._tariff.get("default_note", "默认税率"))



    @property

    def intent_rules(self) -> dict[str, Any]:

        return self._intent



    @property

    def mock_rules(self) -> dict[str, Any]:

        return self._mock



    @property

    def ui_hints(self) -> dict[str, Any]:

        return self._ui



    @property

    def seed_data(self) -> dict[str, Any]:

        return self._seed



    @property

    def branding(self) -> dict[str, Any]:

        return {

            "brand_name": self.brand_name,

            "platform_title": self._ui.get("platform_title", f"{self.brand_name} Agent Platform"),

            "cli_title": self._ui.get("cli_title", f"{self.brand_name} Concierge"),

            "assistant_avatar": self._ui.get("assistant_avatar", "G"),

            "welcome_title": self._ui.get("welcome_title", self.display_name),

        }



    # 启动时校验必要资源存在

    def validate(self, *, folder_id: str | None = None) -> None:

        missing: list[str] = []

        if not self.prompts_path.is_file():

            missing.append(str(self.prompts_path))

        if not self.catalog_path.is_file():

            missing.append(str(self.catalog_path))

        if not self.eval_cases_path.is_file():

            missing.append(str(self.eval_cases_path))

        if missing:

            raise FileNotFoundError(f"行业包 {self.id} 缺少必要文件: {', '.join(missing)}")

        if folder_id and self.id != folder_id:

            raise ValueError(f"manifest.id={self.id} 与目录名 {folder_id} 不一致")



    # 导出 API 友好的摘要信息

    def to_summary(self) -> dict[str, Any]:

        return {

            "id": self.id,

            "display_name": self.display_name,

            "default_category": self.default_category,

            "preference_namespace": self.preference_namespace,

            "brand_name": self.brand_name,

            "platforms": self.platforms,

            "catalog": str(self.catalog_path),

            "knowledge_dir": str(self.knowledge_dir),

            "eval_cases": str(self.eval_cases_path),

            "branding": self.branding,

        }





_active: IndustryPackage | None = None  # 进程内当前激活的行业包





# 从 industries/{id}/manifest.yaml 加载行业包

def load_industry(industry_id: str, industries_dir: Path) -> IndustryPackage:

    root = industries_dir / industry_id

    manifest_path = root / "manifest.yaml"

    if not manifest_path.is_file():

        raise FileNotFoundError(f"行业包不存在: {manifest_path}")



    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}

    tariff = _load_yaml_optional(root / "trade" / "tariff.yaml")

    intent = _load_yaml_optional(root / "intent" / "rules.yaml")

    mock = _load_yaml_optional(root / "mock" / "llm.yaml")

    ui = _load_yaml_optional(root / "ui" / "welcome.yaml")

    seed = _load_yaml_optional(root / "seed" / "seed.yaml")



    pkg = IndustryPackage(

        id=str(manifest.get("id", industry_id)),

        display_name=str(manifest.get("display_name", industry_id)),

        default_category=str(manifest.get("default_category", "general")),

        preference_namespace=str(manifest.get("preference_namespace", manifest.get("default_category", "general"))),

        brand_name=str(manifest.get("brand_name", "Globex")),

        root=root,

        platforms=list(manifest.get("platforms", [])),

        _manifest=manifest,

        _tariff=tariff,

        _intent=intent,

        _mock=mock,

        _ui=ui,

        _seed=seed,

    )

    pkg.validate(folder_id=industry_id)

    return pkg





# 列出 industries 目录下所有可用行业包 id

def list_available_industries(industries_dir: Path) -> list[str]:

    if not industries_dir.is_dir():

        return []

    ids: list[str] = []

    for child in sorted(industries_dir.iterdir()):

        if child.is_dir() and (child / "manifest.yaml").is_file():

            ids.append(child.name)

    return ids





# 设置当前激活的行业包（composition 启动时调用）

def set_active_industry(pkg: IndustryPackage) -> None:

    global _active

    _active = pkg





# 读取当前激活的行业包

def get_active_industry() -> IndustryPackage:

    if _active is None:

        raise RuntimeError("行业包尚未加载，请确认 composition 已执行 set_active_industry")

    return _active





# 可选读取 YAML，不存在则返回空 dict

def _load_yaml_optional(path: Path) -> dict[str, Any]:

    if not path.is_file():

        return {}

    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
