"""素材生成上下文 - JSON 文案仓储."""



import json  # 导入 JSON 序列化

from pathlib import Path  # 导入路径



from app.contexts.creative.domain.copy import ComplianceResult, CopyTemplate, CopyVariant, GeneratedCopy  # 导入实体





# JSON 文案仓储，供 CONTEXT_STORE=json 使用

class JsonCopyRepository:

    """将文案历史写入 data/creative_copies/."""



    def __init__(self, root: Path | None = None) -> None:

        self._root = root or Path("data/creative_copies")  # 存储目录

        self._root.mkdir(parents=True, exist_ok=True)  # 确保目录存在



    def _path(self, request_id: str) -> Path:

        return self._root / f"{request_id}.json"  # 一文案一文件



    async def save(self, copy: GeneratedCopy) -> None:

        payload = {

            "request_id": copy.request_id,

            "product_name": copy.product_name,

            "tenant_id": copy.tenant_id,

            "template": copy.template,

            "brand_tone": copy.brand_tone,

            "keywords": list(copy.keywords or []),

            "variants": [

                {"variant_id": item.variant_id, "text": item.text, "template": item.template.value}

                for item in copy.variants

            ],

            "compliance": None if copy.compliance is None else {

                "passed": copy.compliance.passed,

                "violations": list(copy.compliance.violations),

                "suggestions": list(copy.compliance.suggestions),

            },

            "created_at": copy.created_at,

        }

        self._path(copy.request_id).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")  # 写入



    async def get(self, request_id: str, tenant_id: str | None = None) -> GeneratedCopy | None:

        path = self._path(request_id)  # 目标文件

        if not path.exists():

            return None

        copy = self._from_dict(json.loads(path.read_text(encoding="utf-8")))  # 反序列化

        if tenant_id is not None and copy.tenant_id != tenant_id:  # 租户不匹配

            return None

        return copy



    async def list_copies(self, tenant_id: str) -> list[GeneratedCopy]:

        copies: list[GeneratedCopy] = []  # 结果

        for path in sorted(self._root.glob("*.json")):  # 遍历文件

            copy = self._from_dict(json.loads(path.read_text(encoding="utf-8")))  # 反序列化

            if copy.tenant_id == tenant_id:  # 仅本租户

                copies.append(copy)

        return copies



    def _from_dict(self, data: dict) -> GeneratedCopy:

        compliance = None  # 默认可无合规结果

        if data.get("compliance"):

            raw = data["compliance"]

            compliance = ComplianceResult(

                passed=bool(raw.get("passed")),

                violations=list(raw.get("violations") or []),

                suggestions=list(raw.get("suggestions") or []),

            )

        template = data.get("template", "product_desc")  # 模板

        return GeneratedCopy(

            request_id=data["request_id"],

            product_name=data["product_name"],

            tenant_id=data.get("tenant_id", "default"),

            template=template,

            brand_tone=data.get("brand_tone", "professional"),

            keywords=list(data.get("keywords") or []),

            variants=[

                CopyVariant(

                    variant_id=item.get("variant_id", ""),

                    text=item.get("text", ""),

                    template=CopyTemplate(item.get("template", template)),

                )

                for item in data.get("variants") or []

            ],

            compliance=compliance,

            created_at=data.get("created_at", ""),

        )
