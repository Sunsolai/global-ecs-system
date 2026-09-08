"""商品咨询上下文 - 表现层路由（REST + WebSocket）."""





import uuid  # 导入 UUID 生成模块



from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect  # 导入路由与 WebSocket 类型

from pydantic import BaseModel, Field  # 导入 Pydantic 模型与字段工厂



from app.composition import Container, get_container  # 导入依赖容器类型与提供者

from app.infra.agui.emitter import AGUIEmitter  # 导入 AGUI 发射器

from app.infra.agui.events import AGUIEventType, agent_status  # 导入 AGUI 事件工厂与类型

from app.infra.agui.manager import ConnectionManager  # 导入 WebSocket 连接管理器

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.security.dependencies import get_auth_context  # 导入 HTTP 鉴权依赖

from app.infra.security.exceptions import SecurityError  # 导入安全异常

from app.infra.security.tenant import TenantGuard  # 导出租户守卫





router = APIRouter(tags=["advisory"])  # 商品咨询上下文路由器

ws_manager = ConnectionManager()  # 本上下文的 WebSocket 连接管理器





# 聊天请求体模型（user_id 已废弃，身份由 JWT sub 提供）

class ChatRequest(BaseModel):

    message: str  # 用户消息

    session_id: str | None = None  # 可选会话 ID，缺省时由服务端生成





# 聊天响应体模型

class ChatResponse(BaseModel):

    session_id: str  # 会话 ID

    answer: str  # Agent 回答

    iterations: int  # ReAct 迭代次数

    product_cards: list[dict] = Field(default_factory=list)  # 商品卡片列表

    tool_trace: list[dict] = Field(default_factory=list)  # 工具调用轨迹

    metadata: dict = Field(default_factory=dict)  # 元数据





# 同步聊天端点：JWT 鉴权，user_id 取自 token.sub

@router.post("/chat", response_model=ChatResponse)

async def chat(

    req: ChatRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    session_id = req.session_id or str(uuid.uuid4())  # 无 session_id 时生成新会话

    ctx = auth_ctx.derive(session_id=session_id)  # 合并会话 ID，user_id 来自 JWT sub

    tenant_id = ctx.tenant_id  # 租户 ID 用于 WS 通道隔离



    await ws_manager.emit(tenant_id, session_id, agent_status(session_id, "main", "thinking"))  # 推送思考中状态



    emitter = AGUIEmitter(tenant_id, session_id, ws_manager, container.event_bus)  # 绑定 AGUI 双通道发射器

    result_payload: dict = {}  # 从 done 事件收集完整结果

    async for event in container.orchestrator.run_stream(ctx, req.message, emitter):  # 真流式执行

        if event.type == AGUIEventType.DONE:

            result_payload = event.data  # 记录 done 负载



    return ChatResponse(  # 构造并返回聊天响应

        session_id=session_id,

        answer=result_payload.get("answer", ""),

        iterations=result_payload.get("iterations", 0),

        product_cards=result_payload.get("product_cards", []),

        tool_trace=result_payload.get("tool_trace", []),

        metadata={k: v for k, v in result_payload.items() if k not in ("answer", "iterations", "tool_trace", "product_cards")},

    )





# WebSocket 端点：token 鉴权 + 租户隔离通道

@router.websocket("/ws/{session_id}")

async def websocket_endpoint(

    ws: WebSocket,

    session_id: str,

    token: str | None = Query(default=None),

):

    container = get_container()  # 读取依赖容器

    auth = container.auth  # 鉴权服务

    header = ws.headers.get("Authorization")  # 也支持 Authorization 头

    raw_token = token or auth._extract_bearer(header)  # 优先 query token



    try:

        ctx = auth.resolve_token(raw_token)  # 解析 JWT 或 dev 降级

        ctx = ctx.derive(session_id=session_id)  # 绑定会话 ID

        await TenantGuard.assert_session_access(ctx, container.sessions, session_id)  # 会话归属校验

    except SecurityError:

        await ws.close(code=4401, reason="unauthorized")  # 鉴权失败关闭连接

        return



    await ws_manager.connect(ctx.tenant_id, session_id, ws)  # 注册到租户隔离通道

    try:

        while True:

            await ws.receive_text()  # 消费客户端消息（心跳）以保持连接

    except WebSocketDisconnect:

        ws_manager.disconnect(ctx.tenant_id, session_id, ws)  # 断开时清理连接





# Agent 注册表查询端点（AI Infra 统一管理）

@router.get("/agents")

async def list_agents(container: Container = Depends(get_container)):

    return {"agents": container.agent_registry.snapshot(), "event_bus": container.event_bus.backend_mode}





# 购物车：查询

@router.get("/cart")

async def get_cart(

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    cart = await container.cart_uc.get_cart(auth_ctx)

    return cart.to_dict()





# 购物车：添加商品

class CartAddRequest(BaseModel):

    product_id: str

    quantity: int = 1





@router.post("/cart/items")

async def add_cart_item(

    req: CartAddRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    try:

        cart = await container.cart_uc.add_item(auth_ctx, req.product_id, req.quantity)

        return cart.to_dict()

    except ValueError as exc:

        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail=str(exc)) from exc





# 购物车：移除商品

@router.delete("/cart/items/{product_id}")

async def remove_cart_item(

    product_id: str,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    cart = await container.cart_uc.remove_item(auth_ctx, product_id)

    return cart.to_dict()





# 购物车：清空

@router.delete("/cart")

async def clear_cart(

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    cart = await container.cart_uc.clear_cart(auth_ctx)

    return cart.to_dict()





# 购物车结账

class CheckoutRequest(BaseModel):

    idempotency_key: str | None = None





@router.post("/cart/checkout")

async def checkout_cart(

    req: CheckoutRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    try:

        order = await container.checkout_uc.checkout_cart(

            auth_ctx,

            idempotency_key=req.idempotency_key,

        )

        return order.to_dict()

    except ValueError as exc:

        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail=str(exc)) from exc





# 订单中心：列表

@router.get("/orders")

async def list_orders(

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    orders = await container.checkout_uc.query_orders(auth_ctx)

    return {"orders": [o.to_dict() for o in orders]}

