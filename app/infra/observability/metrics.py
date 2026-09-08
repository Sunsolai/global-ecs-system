"""指标收集：计数器、直方图、成本与 Prometheus 导出."""





import threading  # 导入线程锁

import time  # 导入时间模块

from typing import Any  # 导入类型注解



from app.infra.observability.cost import CostTracker  # 导入成本追踪器





# 指标收集器：线程安全计数 + 耗时直方图 + 成本累计

class MetricsCollector:

    """平台级指标收集器，支持标签维度与 Prometheus 文本导出."""



    def __init__(self) -> None:

        self._lock = threading.Lock()  # 线程互斥锁

        self.counters: dict[str, float] = {}  # 计数器 name -> value

        self.histograms: dict[str, list[float]] = {}  # 直方图 name -> 秒级观测值列表

        self.cost = CostTracker()  # Token 成本追踪器



    # 将指标名与标签编码为唯一键

    @staticmethod

    def _metric_key(name: str, labels: dict[str, str] | None = None) -> str:

        if not labels:  # 无标签

            return name

        parts = ",".join(f'{k}="{v}"' for k, v in sorted(labels.items()))  # 排序保证稳定

        return f"{name}{{{parts}}}"  # Prometheus 风格键



    # 递增计数器

    def inc(self, name: str, v: float = 1, *, labels: dict[str, str] | None = None) -> None:

        key = self._metric_key(name, labels)  # 编码键

        with self._lock:

            self.counters[key] = self.counters.get(key, 0.0) + v  # 原子累加



    # 记录耗时观测值（秒）

    def observe(self, name: str, seconds: float, *, labels: dict[str, str] | None = None) -> None:

        key = self._metric_key(name, labels)  # 编码键

        with self._lock:

            self.histograms.setdefault(key, []).append(seconds)  # 追加观测



    # 生成 JSON 快照（兼容旧 /metrics 端点）

    def snapshot(self) -> dict[str, Any]:

        with self._lock:

            timings: dict[str, dict[str, float | int]] = {}  # 耗时统计

            for key, vals in self.histograms.items():  # 遍历直方图

                if not vals:  # 无数据跳过

                    continue

                timings[key] = {

                    "count": len(vals),  # 样本数

                    "avg_ms": round(sum(vals) / len(vals) * 1000, 2),  # 平均毫秒

                    "max_ms": round(max(vals) * 1000, 2),  # 最大毫秒

                }

            return {

                "counters": dict(self.counters),  # 计数器副本

                "timings": timings,  # 耗时统计

                "cost": self.cost.snapshot(),  # 成本快照

            }



    # 导出 Prometheus 文本格式

    def prometheus_text(self) -> str:

        lines: list[str] = []  # 输出行缓冲

        with self._lock:

            for key, value in sorted(self.counters.items()):  # 计数器

                metric, labels = self._split_key(key)  # 解析名与标签

                lines.append(f"# TYPE {metric} counter")  # TYPE 声明（重复无害）

                lines.append(self._format_line(metric, value, labels))  # 样本行



            for key, vals in sorted(self.histograms.items()):  # 直方图以 summary 近似

                if not vals:  # 无样本跳过

                    continue

                metric, labels = self._split_key(key)  # 解析名与标签

                count = len(vals)  # 样本数

                total = sum(vals)  # 总秒数

                lines.append(f"# TYPE {metric} summary")

                lines.append(self._format_line(f"{metric}_count", count, labels))

                lines.append(self._format_line(f"{metric}_sum", total, labels))



            cost = self.cost.snapshot()  # 成本快照

            lines.append("# TYPE globex_llm_tokens_total counter")

            lines.append(f'globex_llm_tokens_total{{kind="prompt"}} {cost["total_prompt_tokens"]}')

            lines.append(f'globex_llm_tokens_total{{kind="completion"}} {cost["total_completion_tokens"]}')

            lines.append("# TYPE globex_llm_cost_usd counter")

            lines.append(f"globex_llm_cost_usd {cost['total_cost_usd']}")



        return "\n".join(lines) + "\n"  # 末尾换行符合 Prometheus 惯例



    # 从编码键拆出指标名与标签

    @staticmethod

    def _split_key(key: str) -> tuple[str, dict[str, str]]:

        if "{" not in key:  # 无标签

            return key, {}

        name, rest = key.split("{", 1)  # 拆分名称与标签段

        label_str = rest.rstrip("}")  # 去掉右花括号

        labels: dict[str, str] = {}  # 标签字典

        if label_str:  # 有标签内容

            for part in label_str.split(","):  # 逐段解析

                k, v = part.split("=", 1)  # 键值对

                labels[k] = v.strip('"')  # 去掉引号

        return name, labels  # 返回拆分结果



    # 格式化单行 Prometheus 样本

    @staticmethod

    def _format_line(metric: str, value: float | int, labels: dict[str, str]) -> str:

        if not labels:  # 无标签

            return f"{metric} {value}"

        label_str = ",".join(f'{k}="{v}"' for k, v in sorted(labels.items()))  # 标签串

        return f"{metric}{{{label_str}}} {value}"  # 带标签样本行

