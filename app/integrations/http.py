import asyncio

import httpx


def create_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(5, connect=2),
        limits=httpx.Limits(max_connections=30, max_keepalive_connections=10),
        follow_redirects=False,
        trust_env=False,
    )


async def get_with_retry(client: httpx.AsyncClient, url: str) -> httpx.Response:
    try:
        response = await client.get(url)
    except httpx.ConnectError, httpx.ConnectTimeout:
        await asyncio.sleep(0.2)
        response = await client.get(url)
    response.raise_for_status()
    return response
