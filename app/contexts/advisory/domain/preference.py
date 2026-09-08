"""领域层 - 用户偏好."""



from dataclasses import dataclass, field  # 导入数据类及字段工厂

from typing import Any  # 导入任意类型注解





# 用户偏好领域模型，按分类存储键值对

@dataclass

class UserPreference:

    user_id: str  # 用户唯一标识

    preferences: dict[str, dict[str, Any]] = field(default_factory=dict)  # 分类 -> 键值 的嵌套字典



    # 设置指定分类下的偏好键值

    def set(self, category: str, key: str, value: Any) -> None:

        self.preferences.setdefault(category, {})[key] = value  # 确保分类存在后写入键值



    # 获取指定分类下的全部偏好项

    def get_category(self, category: str) -> dict[str, Any]:

        return self.preferences.get(category, {})  # 不存在时返回空字典



    # 将偏好转换为可读的用户画像文本

    def to_profile_text(self) -> str:

        if not self.preferences:  # 无偏好时返回空字符串

            return ""

        lines = ["用户画像："]  # 画像文本首行标题

        for cat, items in self.preferences.items():  # 遍历各分类

            for k, v in items.items():  # 遍历分类内各键值

                lines.append(f"- [{cat}] {k}: {v}")  # 追加格式化偏好行

        return "\n".join(lines)  # 合并为多行文本


