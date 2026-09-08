"""P3 限界上下文（creative/assessment/sdd/videoclip）集成测试."""





def test_creative_generate(client) -> None:

    resp = client.post(

        "/creative/generate",

        json={"product_name": "测试背包", "brand_tone": "专业"},

    )

    assert resp.status_code == 200

    body = resp.json()

    assert body["mode"] == "mock"

    assert len(body["variants"]) >= 1





def test_creative_compliance_check(client) -> None:

    resp = client.post(

        "/creative/compliance-check",

        json={"text": "全网最低价，绝对第一"},

    )

    assert resp.status_code == 200

    body = resp.json()

    assert body["mode"] == "mock"

    assert isinstance(body["passed"], bool)





def test_assessment_session_flow(client) -> None:

    create = client.post(

        "/assessment/sessions",

        json={"trainee_id": "pytest_user", "scenario": "travel_gear"},

    )

    assert create.status_code == 200

    sid = create.json()["session_id"]

    sim = client.post(

        f"/assessment/sessions/{sid}/simulate",

        json={"trainee_response": "您好，这款背包采用碳纤维材质，轻量耐用。"},

    )

    assert sim.status_code == 200

    assert sim.json()["mode"] == "mock"

    report = client.get(f"/assessment/sessions/{sid}/report")

    assert report.status_code == 200

    assert report.json()["mode"] == "mock"





def test_sdd_pipeline(client) -> None:

    resp = client.post("/sdd/runs", json={"spec_text": "用户登录功能：支持邮箱与 OAuth"})

    assert resp.status_code == 200

    body = resp.json()

    assert body["mode"] == "mock"

    assert body["stages_completed"] >= 1

    detail = client.get(f"/sdd/runs/{body['run_id']}")

    assert detail.status_code == 200

    assert detail.json()["stage_results"]





def test_videoclip_project_and_clip(client) -> None:

    create = client.post(

        "/videoclip/projects",

        json={"title": "pytest", "source_uri": "mock://test.mp4"},

    )

    assert create.status_code == 200

    body = create.json()

    assert body["analysis_mode"] == "mock"

    pid = body["project_id"]

    clip = client.post(f"/videoclip/projects/{pid}/clip", json={"platform": "douyin"})

    assert clip.status_code == 200

    assert clip.json().get("ffmpeg_mode") == "mock"
