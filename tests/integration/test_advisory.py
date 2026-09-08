"""商品咨询上下文集成测试."""





def test_chat_product_search(client) -> None:

    resp = client.post("/chat", json={"message": "帮我找旅行背包"})

    assert resp.status_code == 200

    body = resp.json()

    assert body["answer"]

    assert body["iterations"] >= 1

    assert any(t.get("tool") == "product_search" for t in body.get("tool_trace", []))





def test_chat_preference_save(client) -> None:

    resp = client.post("/chat", json={"message": "记住我不喜欢塑料材质，预算500以内"})

    assert resp.status_code == 200

    body = resp.json()

    assert any(t.get("tool") == "remember_preference" for t in body.get("tool_trace", []))





def test_cart_and_checkout_flow(client) -> None:

    add = client.post(

        "/cart/items",

        json={"product_id": "p001", "quantity": 1},

    )

    assert add.status_code == 200

    cart = client.get("/cart")

    assert cart.status_code == 200

    assert cart.json().get("lines")

    checkout = client.post("/cart/checkout", json={})

    assert checkout.status_code == 200

    orders = client.get("/orders")

    assert orders.status_code == 200

    assert len(orders.json().get("orders", [])) >= 1
