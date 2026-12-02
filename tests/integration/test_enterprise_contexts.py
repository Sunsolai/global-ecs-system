"""企业级仓储、租户隔离与异步 Worker."""



import asyncio  # 导入事件循环



from app.composition import get_container  # 导入已启动容器

from app.infra.jobs.runner import drain_once  # 导入一轮消费





def _token(client, tenant_id: str) -> dict[str, str]:

    resp = client.post("/auth/token", json={"user_id": "u", "tenant_id": tenant_id, "roles": []})

    assert resp.status_code == 200

    return {"Authorization": f"Bearer {resp.json()['access_token']}"}





def test_knowledge_is_isolated_by_tenant(client) -> None:

    header_a = _token(client, "tenant_alpha")

    header_b = _token(client, "tenant_beta")

    created = client.post(

        "/knowledge/assets",

        headers=header_a,

        json={"title": "仅甲可见", "modality": "text", "content_uri": "mock://a"},

    )

    assert created.status_code == 200

    asset_id = created.json()["id"]

    listed_b = client.get("/knowledge/assets", headers=header_b)

    assert listed_b.status_code == 200

    assert all(item["id"] != asset_id for item in listed_b.json())

    hidden = client.post(f"/knowledge/assets/{asset_id}/approve", headers=header_b)

    assert hidden.status_code == 400





def test_pipeline_persists_parent_lineage(client) -> None:

    header = _token(client, "tenant_lineage_api")

    ingest = client.post(

        "/dataplatform/ingest",

        headers=header,

        json={"source_name": "api", "payloads": [{"sku": "BAG", "_type": "product"}]},

    )

    assert ingest.status_code == 200

    piped = client.post("/dataplatform/pipeline/run", headers=header, json={})

    assert piped.status_code == 200

    assert piped.json()["status"] == "ok"

    records = client.get("/dataplatform/records", headers=header, params={"layer": "dwd"})

    assert records.status_code == 200

    body = records.json()

    assert body["records"]

    assert body["records"][0]["parent_id"]





def test_async_sdd_completes_after_worker_drain(client) -> None:

    header = _token(client, "tenant_sdd_async")

    queued = client.post("/sdd/runs", headers=header, json={"spec_text": "用户登录", "async_run": True})

    assert queued.status_code == 202

    job_id = queued.json()["job_id"]

    pending = client.get(f"/jobs/{job_id}", headers=header)

    assert pending.status_code == 200

    assert pending.json()["status"] == "pending"

    asyncio.run(drain_once(get_container()))

    done = client.get(f"/jobs/{job_id}", headers=header)

    assert done.status_code == 200

    assert done.json()["status"] == "completed"

    runs = client.get("/sdd/runs", headers=header)

    assert runs.status_code == 200

    assert any(item["run_id"] == queued.json()["run_id"] and item["status"] == "completed" for item in runs.json()["runs"])





def test_other_tenant_cannot_read_job(client) -> None:

    owner = _token(client, "tenant_job_owner")

    other = _token(client, "tenant_job_other")

    queued = client.post("/sdd/runs", headers=owner, json={"spec_text": "隔离任务", "async_run": True})

    job_id = queued.json()["job_id"]

    hidden = client.get(f"/jobs/{job_id}", headers=other)

    assert hidden.status_code == 404
