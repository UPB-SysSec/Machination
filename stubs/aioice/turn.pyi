import asyncio
from typing import Any, Callable, TypeVar

from _typeshed import Incomplete

from . import stun as stun
from .utils import random_transaction_id as random_transaction_id

logger: Incomplete
DEFAULT_CHANNEL_REFRESH_TIME: int
DEFAULT_ALLOCATION_LIFETIME: int
TCP_TRANSPORT: int
UDP_TRANSPORT: int
UDP_SOCKET_BUFFER_SIZE: int

def is_channel_data(data: bytes) -> bool: ...
def make_integrity_key(username: str, realm: str, password: str) -> bytes: ...

class TurnStreamMixin:
    datagram_received: Callable[..., Incomplete]
    transport: asyncio.BaseTransport
    buffer: bytes
    def data_received(self, data: bytes) -> None: ...

class TurnClientMixin:
    channel_refresh_at: Incomplete
    channel_to_peer: Incomplete
    peer_connect_waiters: Incomplete
    peer_to_channel: Incomplete
    channel_number: int
    channel_refresh_time: Incomplete
    integrity_key: Incomplete
    lifetime: Incomplete
    nonce: Incomplete
    password: Incomplete
    receiver: Incomplete
    realm: Incomplete
    refresh_task: Incomplete
    relayed_address: Incomplete
    server: Incomplete
    transactions: Incomplete
    username: Incomplete
    def __init__(
        self,
        server: tuple[str, int],
        username: str | None,
        password: str | None,
        lifetime: int,
        channel_refresh_time: int,
    ) -> None: ...
    async def channel_bind(self, channel_number: int, addr: tuple[str, int]) -> None: ...
    async def connect(self) -> tuple[str, int]: ...
    def connection_lost(self, exc: Exception | None) -> None: ...
    transport: Incomplete
    def connection_made(self, transport: Incomplete) -> None: ...
    def datagram_received(self, data: bytes | str, addr: Incomplete) -> None: ...
    async def delete(self) -> None: ...
    async def refresh(self, time_to_expiry: Incomplete) -> None: ...
    async def request(self, request: stun.Message) -> tuple[stun.Message, tuple[str, int]]: ...
    async def request_with_retry(self, request: stun.Message) -> tuple[stun.Message, tuple[str, int]]: ...
    async def send_data(self, data: bytes, addr: tuple[str, int]) -> None: ...
    def send_stun(self, message: stun.Message, addr: tuple[str, int]) -> None: ...

class TurnClientTcpProtocol(TurnClientMixin, TurnStreamMixin, asyncio.Protocol): ...
class TurnClientUdpProtocol(TurnClientMixin, asyncio.DatagramProtocol): ...

_ProtocolT = TypeVar("_ProtocolT")

class TurnTransport:
    protocol: Incomplete
    def __init__(self, protocol: Incomplete, inner_protocol: Incomplete) -> None: ...
    def close(self) -> None: ...
    def get_extra_info(self, name: str, default: Any = None) -> Any: ...
    def sendto(self, data: bytes, addr: tuple[str, int]) -> None: ...

async def create_turn_endpoint(
    protocol_factory: Callable[[], _ProtocolT],
    server_addr: tuple[str, int],
    username: str | None,
    password: str | None,
    lifetime: int = ...,
    channel_refresh_time: int = ...,
    ssl: bool = False,
    transport: str = "udp",
) -> tuple[TurnTransport, _ProtocolT]: ...
