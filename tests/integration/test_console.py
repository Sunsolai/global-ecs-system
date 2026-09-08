"""控制台与行业配置集成测试."""





def test_console_overview(client) -> None:

    resp = client.get("/console/overview")

    assert resp.status_code == 200

    body = resp.json()

    for key in ("platform", "health", "llm_usage_ratio", "cost_by_tenant", "contexts"):

        assert key in body

    assert body["platform"]["llm_mode"] == "mock"

    assert body["health"]["database"] == "ok"

    names = {c["name"] for c in body["contexts"]}

    assert "creative" in names

    assert "videoclip" in names





def test_console_quotas(client) -> None:

    resp = client.get("/console/quotas")

    assert resp.status_code == 200

    body = resp.json()

    assert "quota" in body

    assert "cost_by_tenant" in body





def test_industry_list(client) -> None:

    resp = client.get("/industry/list")

    assert resp.status_code == 200

    body = resp.json()

    assert "travel_gear" in body["industries"]

    assert body["active"] == "travel_gear"





def test_industry_current(client) -> None:

    resp = client.get("/industry/current")

    assert resp.status_code == 200

    body = resp.json()

    assert body["id"] == "travel_gear"

    assert "branding" in body
