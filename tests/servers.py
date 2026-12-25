"""Real servers on 127.0.0.1 in place of Google Play and of a proxy.

They run in an event loop of their own thread, so that a test can use the client in the
usual way.
"""

import asyncio
import ssl
import threading
import time
from typing import Optional

from tests.fixtures import suggestions_rpc

BODY = suggestions_rpc("term").encode()


class LocalPlay:
    """Google Play with a local certificate. It answers every request with one suggestion."""

    def __init__(self, certificate: ssl.SSLContext):
        self._certificate = certificate
        # The time before each answer, in seconds.
        self.delay = 0.0
        # The number of answers that get lost, because the connection ends in place of them.
        self.lost_answers = 0
        self.requests = 0
        self.at_once = self.most_at_once = 0
        self.connections = 0
        self.open_connections = 0
        # The connections that did not come through a proxy.
        self.direct_connections = 0
        self.proxy = LocalProxy(self)
        self.tls_proxy = LocalProxy(self)
        self._started = threading.Event()
        self._thread = threading.Thread(target=asyncio.run, args=(self._run(),))

    def __enter__(self) -> "LocalPlay":
        self._thread.start()
        assert self._started.wait(10)
        return self

    def __exit__(self, *_: object) -> None:
        self._loop.call_soon_threadsafe(self._stop.set)
        self._thread.join(10)

    async def _run(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._stop = asyncio.Event()
        servers = [
            await asyncio.start_server(handler, "127.0.0.1", 0, ssl=certificate)
            for handler, certificate in [
                (self._serve, self._certificate),
                (self.proxy.serve, None),
                (self.tls_proxy.serve, self._certificate),
            ]
        ]
        ports = [server.sockets[0].getsockname()[1] for server in servers]
        self.port, self.proxy.port, self.tls_proxy.port = ports
        self._started.set()
        await self._stop.wait()
        for server in servers:
            server.close()

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.connections += 1
        self.open_connections += 1
        try:
            while head := await read_head(reader):
                await reader.readexactly(int(head["content-length"]))
                self.requests += 1
                if self.lost_answers:
                    self.lost_answers -= 1
                    break
                self.at_once += 1
                self.most_at_once = max(self.most_at_once, self.at_once)
                await asyncio.sleep(self.delay)
                self.at_once -= 1
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % len(BODY) + BODY)
        except ConnectionError:
            pass
        finally:
            self.open_connections -= 1
            writer.close()

    def all_closed(self) -> bool:
        """Whether the client has closed every connection. It takes a moment to arrive here."""
        end = time.monotonic() + 5
        while self.open_connections and time.monotonic() < end:
            time.sleep(0.005)
        return self.open_connections == 0


class LocalProxy:
    """A proxy that leads to the local Google Play, whatever the client asks for."""

    port: int

    def __init__(self, play: LocalPlay):
        self._play = play
        # The target and the credentials of each tunnel.
        self.tunnels: list[tuple[str, Optional[str]]] = []

    async def serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        head = await read_head(reader)
        self.tunnels.append((head["request"], head.get("proxy-authorization")))
        writer.write(b"HTTP/1.1 200 OK\r\n\r\n")
        play_reader, play_writer = await asyncio.open_connection("127.0.0.1", self._play.port)
        await asyncio.gather(copy(reader, play_writer), copy(play_reader, writer))


async def copy(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while data := await reader.read(65536):
            writer.write(data)
    except ConnectionError:
        pass
    finally:
        writer.close()


async def read_head(reader: asyncio.StreamReader) -> dict[str, str]:
    """Reads the head of a request. It is empty when the client closes the connection."""
    try:
        head = (await reader.readuntil(b"\r\n\r\n")).decode()
    except asyncio.IncompleteReadError:
        return {}
    request, *lines = head.strip().split("\r\n")
    fields = (line.split(": ", 1) for line in lines)
    return {"request": request, **{name.lower(): value for name, value in fields}}
