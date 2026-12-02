"""持久化时间字段与租户匹配工具."""



from datetime import datetime, timezone  # 导入日期时间与 UTC 时区





# 将 ISO 时间字符串解析为带时区的 datetime

def parse_iso(value: str | None) -> datetime:

    if not value:  # 空值回退当前时间

        return datetime.now(timezone.utc)

    try:

        parsed = datetime.fromisoformat(value)  # 解析 ISO 8601

    except (TypeError, ValueError):

        return datetime.now(timezone.utc)  # 无法解析时回退

    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)  # 补齐时区





# 将数据库时间规范化为 ISO 字符串

def to_iso(value: datetime | None) -> str:

    if value is None:  # 缺失时回退当前时间

        return datetime.now(timezone.utc).isoformat()

    aware = value if value.tzinfo else value.replace(tzinfo=timezone.utc)  # SQLite 可能无时区

    return aware.isoformat()  # 序列化





# 判断实体是否属于指定租户；未传租户时视为匹配，供 JSON 旧调用兼容

def tenant_visible(entity_tenant: str, tenant_id: str | None) -> bool:

    if tenant_id is None:  # 调用方未限定租户

        return True

    return entity_tenant == tenant_id  # 必须同租户
