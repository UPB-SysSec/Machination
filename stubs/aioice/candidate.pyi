from _typeshed import Incomplete

def candidate_foundation(candidate_type: str, candidate_transport: str, base_address: str) -> str: ...
def candidate_priority(candidate_component: int, candidate_type: str, local_pref: int = 65535) -> int: ...

class Candidate:
    foundation: Incomplete
    component: Incomplete
    transport: Incomplete
    priority: Incomplete
    host: Incomplete
    port: Incomplete
    type: Incomplete
    related_address: Incomplete
    related_port: Incomplete
    tcptype: Incomplete
    generation: Incomplete
    def __init__(
        self,
        foundation: str,
        component: int,
        transport: str,
        priority: int,
        host: str,
        port: int,
        type: str,
        related_address: str | None = None,
        related_port: int | None = None,
        tcptype: str | None = None,
        generation: int | None = None,
    ) -> None: ...
    @classmethod
    def from_sdp(cls, sdp: str) -> Candidate: ...
    def to_sdp(self) -> str: ...
    def can_pair_with(self, other: Incomplete) -> bool: ...
