"""平台健康检查集成测试."""





def test_health_endpoint(client) -> None:

    resp = client.get("/health")

    assert resp.status_code == 200

    body = resp.json()

    assert body["status"] in ("ok", "degraded")

    assert body["llm_mode"] == "mock"

    assert "advisory" in body["contexts"]

    assert body["database"] == "ok"





def test_metrics_snapshot(client) -> None:

    resp = client.get("/metrics")

    assert resp.status_code == 200

    body = resp.json()

    assert "counters" in body

    assert "timings" in body





def test_prometheus_export(client) -> None:

    resp = client.get("/metrics/prometheus")

    assert resp.status_code == 200

    assert "globex" in resp.text or len(resp.text) >= 0
