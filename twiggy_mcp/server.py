import os
from contextlib import asynccontextmanager

import httpx2
from fastapi import FastAPI
from mcp.server import MCPServer
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings
from starlette.routing import Route

from twiggy_mcp.tools import register_tools


class CommerceVerifier:
    def __init__(self, commerce: FastAPI):
        self.transport = httpx2.ASGITransport(app=commerce)

    async def verify_token(self, token: str) -> AccessToken | None:
        # Use the commerce HTTP contract without a second network hop.
        async with httpx2.AsyncClient(
            transport=self.transport, base_url="http://twiggy"
        ) as client:
            response = await client.get(
                "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
            )
        if response.status_code != 200:
            return None
        return AccessToken(
            token=token,
            client_id="twiggy",
            subject=str(response.json()["id"]),
            scopes=[],
        )


def mount_mcp(app: FastAPI) -> None:
    deployment_hosts = [
        host for name in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL")
        if (host := os.getenv(name))
    ]
    origin = (
        os.getenv("PUBLIC_API_URL")
        or (f"https://{deployment_hosts[-1]}" if deployment_hosts else None)
        or "http://127.0.0.1:8000"
    ).rstrip("/")
    verifier = CommerceVerifier(app)
    server = MCPServer(
        "Twiggy",
        auth=AuthSettings(issuer_url=origin, resource_server_url=None),
        token_verifier=verifier,
    )
    register_tools(server, verifier.transport)
    security = TransportSecuritySettings(
        allowed_hosts=[
            "localhost:*",
            "127.0.0.1:*",
            "[::1]:*",
            httpx2.URL(origin).host,
            *deployment_hosts,
        ],
        allowed_origins=[
            "http://localhost:*",
            "http://127.0.0.1:*",
            "http://[::1]:*",
            origin,
            *(f"https://{host}" for host in deployment_hosts),
        ],
    )
    transport = server.streamable_http_app(
        stateless_http=True, json_response=True, transport_security=security
    )
    # Route the exact URL without a trailing-slash redirect.
    app.router.routes.append(Route("/mcp", endpoint=transport))

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        async with server.session_manager.run():
            yield

    app.router.lifespan_context = lifespan
