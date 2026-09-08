"""RequestContext 单元测试."""

from app.infra.context import RequestContext, bind_context, current_context, reset_context, use_context





def test_has_role() -> None:

    ctx = RequestContext(roles=("admin", "user"))

    assert ctx.has_role("admin") is True

    assert ctx.has_role("guest") is False





def test_derive_overrides_fields() -> None:

    base = RequestContext(user_id="u1", tenant_id="t1")

    derived = base.derive(user_id="u2", session_id="s1")

    assert derived.user_id == "u2"

    assert derived.tenant_id == "t1"

    assert derived.session_id == "s1"

    assert base.user_id == "u1"





def test_use_context_binds_and_restores() -> None:

    outer = RequestContext(user_id="outer")

    inner = RequestContext(user_id="inner")

    with use_context(outer):

        assert current_context().user_id == "outer"

        with use_context(inner):

            assert current_context().user_id == "inner"

        assert current_context().user_id == "outer"

    assert current_context().user_id == "default"





def test_bind_context_token_reset() -> None:

    token = bind_context(RequestContext(user_id="bound"))

    assert current_context().user_id == "bound"

    reset_context(token)

    assert current_context().user_id == "default"
