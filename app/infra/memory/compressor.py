"""Cache Breakpoint 上下文压缩."""



from app.config import settings  # 导入全局配置





# 在 Prompt Cache 命中率与上下文窗口之间做折中

class ContextCompressor:

    """在 Prompt Cache 命中率与上下文窗口之间做折中."""



    # 初始化压缩断点 token 阈值

    def __init__(self, breakpoint_tokens: int | None = None) -> None:

        self.breakpoint = breakpoint_tokens or settings.context_breakpoint_tokens  # 使用传入值或配置默认值



    # 压缩消息列表：超出阈值时摘要旧消息，保留最近若干条

    def compress(self, messages: list[dict[str, str]], summary: str = "") -> tuple[list[dict[str, str]], str]:

        total = sum(len(m.get("content", "")) // 2 for m in messages)  # 估算当前消息总 token 数

        if total <= self.breakpoint:  # 未超阈值则无需压缩

            return messages, summary



        system_msgs = [m for m in messages if m["role"] == "system"]  # 保留全部 system 消息

        rest = [m for m in messages if m["role"] != "system"]  # 非 system 消息

        if len(rest) <= 6:  # 非 system 消息过少则不压缩

            return messages, summary



        old = rest[:-4]  # 待摘要的旧消息

        recent = rest[-4:]  # 保留最近 4 条

        new_summary = summary + "\n" + " | ".join(  # 将旧消息内容追加到摘要

            f"{m['role']}: {m['content'][:80]}" for m in old[-6:]  # 最多取旧消息最后 6 条，每条截断 80 字符

        )

        compressed = system_msgs.copy()  # 从 system 消息开始重建列表

        if new_summary.strip():  # 摘要非空时插入摘要 system 消息

            compressed.append({"role": "system", "content": f"[历史摘要]\n{new_summary.strip()}"})

        compressed.extend(recent)  # 追加最近消息

        return compressed, new_summary.strip()  # 返回压缩后消息与更新摘要


