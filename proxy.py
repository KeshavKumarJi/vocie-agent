import asyncio
from aiohttp import web
import aiohttp
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] proxy: %(message)s")
logger = logging.getLogger("proxy")

async def handle_http(request):
    """Forward HTTP requests to Flask server on port 5000."""
    target_url = f"http://localhost:5000{request.path_qs}"
    data = await request.read()
    
    # Filter headers to prevent proxy issues
    headers = {k: v for k, v in request.headers.items() if k.lower() not in ("host", "content-length")}
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.request(
                method=request.method,
                url=target_url,
                headers=headers,
                data=data,
                allow_redirects=False
            ) as resp:
                body = await resp.read()
                response_headers = {k: v for k, v in resp.headers.items() if k.lower() not in ("content-encoding", "transfer-encoding")}
                return web.Response(body=body, status=resp.status, headers=response_headers)
        except Exception as e:
            logger.error(f"HTTP proxy error: {e}")
            return web.Response(text="Proxy Error", status=502)

async def handle_ws(request):
    """Forward WebSocket connections to WebSocket server on port 8765."""
    call_sid = request.match_info.get("call_sid", "")
    target_ws_url = f"ws://localhost:8765/ws/audio/{call_sid}"
    
    ws_client = web.WebSocketResponse()
    await ws_client.prepare(request)
    logger.info(f"WebSocket incoming connection for call {call_sid}, proxying to {target_ws_url}")
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.ws_connect(target_ws_url) as ws_server:
                async def client_to_server():
                    async for msg in ws_client:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            await ws_server.send_str(msg.data)
                        elif msg.type == aiohttp.WSMsgType.BINARY:
                            await ws_server.send_bytes(msg.data)
                        elif msg.type == aiohttp.WSMsgType.CLOSE:
                            await ws_server.close()
                            break

                async def server_to_client():
                    async for msg in ws_server:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            await ws_client.send_str(msg.data)
                        elif msg.type == aiohttp.WSMsgType.BINARY:
                            await ws_client.send_bytes(msg.data)
                        elif msg.type == aiohttp.WSMsgType.CLOSE:
                            await ws_client.close()
                            break

                await asyncio.gather(client_to_server(), server_to_client())
        except Exception as e:
            logger.error(f"WebSocket proxy connection error: {e}")
            if not ws_client.closed:
                await ws_client.close()

def main():
    app = web.Application()
    # Route websocket audio streams to websocket_server.py (port 8765)
    app.router.add_get("/ws/audio/{call_sid}", handle_ws)
    # Route all other endpoints (Swagger, Webhooks) to run.py (port 5000)
    app.router.add_route("*", "/{tail:.*}", handle_http)
    
    logger.info("Unified reverse proxy starting on port 9000...")
    web.run_app(app, host="0.0.0.0", port=9000)

if __name__ == "__main__":
    main()
