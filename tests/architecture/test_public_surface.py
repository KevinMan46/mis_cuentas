from fastapi.routing import APIRoute
from starlette.routing import Mount, Route

from app.core.config import Settings
from app.core.dependencies import PUBLIC_HTTP_ROUTES, require_private
from app.main import create_app


def test_registered_http_routes_inherit_authentication_and_public_inventory() -> None:
    app = create_app(
        Settings(
            _env_file=None, app_profile="tasks", app_env="testing", docs_enabled=False
        )
    )
    public = set(PUBLIC_HTTP_ROUTES)
    for route in app.routes:
        assert not isinstance(route, Route) or isinstance(route, APIRoute), (
            "Use authenticated FastAPI routes"
        )
        assert not isinstance(route, Mount), (
            "Mounted apps require their own authentication and inventory"
        )
    # OpenAPI traverses router includes. The global dependency is also exercised on a
    # newly added route in test_policy.py using a real signed token and JWKS fixture.
    for path, operations in app.openapi()["paths"].items():
        for method in operations:
            if (method.upper(), path) in public:
                public.remove((method.upper(), path))
    assert not public
    for route in app.routes:
        if isinstance(route, APIRoute):
            assert any(
                dep.call is require_private for dep in route.dependant.dependencies
            )
