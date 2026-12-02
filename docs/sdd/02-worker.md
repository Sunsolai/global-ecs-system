# SDD 02 — Worker 规格

## 任务

`platform_jobs` 是执行事实来源。事件总线只负责唤醒。内存总线重启后，Worker 仍扫描 `status=pending` 的行。

主题：

- `dataplatform.pipeline`
- `dataplatform.synthesize`
- `knowledge.vectorize`
- `videoclip.analyze`
- `videoclip.clip`
- `finetune.job`
- `sdd.run`

`GET /jobs/{job_id}` 按当前租户返回 `job_id`、`topic`、`status`、`attempts`、`result`、`error`、`resource_id`。其他租户返回 404。

## 状态机

1. 入队：`pending`，并 `publish(topic, {job_id, tenant_id})`。
2. 领取：仅 `pending` 可改为 `running`，同时 `attempts += 1`。`completed`、`failed`、`running` 不再执行处理函数。
3. 成功：`completed`，写入 `result`。
4. 失败：`attempts` 小于 `GLOBEX_WORKER_MAX_ATTEMPTS` 时回到 `pending`，否则 `failed`，并记录 `error`。

## 幂等

已完成任务再次出现在总线上时，领取直接跳过，处理函数调用次数不增加。

领域侧同样短路：

- SDD 运行已是 `completed` 时不再追加阶段。失败重试前清空 `stage_results`。
- 知识资产已是 `vectorized` 时直接返回。
- 视频项目已有转写时，分析不再覆盖。
- 微调任务已是 `completed` 或 `blocked` 时不再提交训练。

## 异步入队时的聚合

- SDD：先保存 `pending` 运行，再入队。
- 视频分析：先保存 `created` 项目，再入队。
- 微调：先保存 `pending` 任务，Worker 再调用训练器与既有 Harness 门禁。
- 数据中台管道、合成、视频切片、知识向量化：排队状态记在 `platform_jobs`，Worker 调用与同步路径相同的用例。

## 循环

`app/worker.py` 使用 `create_container()`，按 `worker_offsets` 增量读取事件，再扫描 pending 行，然后休眠 `GLOBEX_WORKER_POLL_INTERVAL`。测试调用同一次 `drain_once`，不启动死循环。
