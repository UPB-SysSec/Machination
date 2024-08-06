from enum import Enum

from _typeshed import Incomplete
from aiortc.utils import uint32_add as uint32_add
from aiortc.utils import uint32_gt as uint32_gt

BURST_DELTA_THRESHOLD_MS: int
MAX_ADAPT_OFFSET_MS: int
MIN_NUM_DELTAS: int
DELTA_COUNTER_MAX: int
MIN_FRAME_PERIOD_HISTORY_LENGTH: int
INTER_ARRIVAL_SHIFT: int
TIMESTAMP_GROUP_LENGTH_MS: int
TIMESTAMP_TO_MS: Incomplete

class BandwidthUsage(Enum):
    NORMAL: int
    UNDERUSING: int
    OVERUSING: int

class RateControlState(Enum):
    HOLD: int
    INCREASE: int
    DECREASE: int

class AimdRateControl:
    avg_max_bitrate_kbps: Incomplete
    var_max_bitrate_kbps: float
    current_bitrate: int
    current_bitrate_initialized: bool
    first_estimated_throughput_time: Incomplete
    last_change_ms: Incomplete
    near_max: bool
    latest_estimated_throughput: int
    rtt: int
    state: Incomplete
    def __init__(self) -> None: ...
    def feedback_interval(self) -> int: ...
    def set_estimate(self, bitrate: int, now_ms: int) -> None: ...
    def update(self, bandwidth_usage: BandwidthUsage, estimated_throughput: int | None, now_ms: int) -> int | None: ...

class TimestampGroup:
    arrival_time: Incomplete
    first_timestamp: Incomplete
    last_timestamp: Incomplete
    size: int
    def __init__(self, timestamp: int | None = None) -> None: ...

class InterArrivalDelta:
    timestamp: Incomplete
    arrival_time: Incomplete
    size: Incomplete
    def __init__(self, timestamp: int, arrival_time: int, size: int) -> None: ...

class InterArrival:
    group_length: Incomplete
    timestamp_to_ms: Incomplete
    current_group: Incomplete
    previous_group: Incomplete
    def __init__(self, group_length: int, timestamp_to_ms: float) -> None: ...
    def compute_deltas(self, timestamp: int, arrival_time: int, packet_size: int) -> InterArrivalDelta | None: ...
    def belongs_to_burst(self, timestamp: int, arrival_time: int) -> bool: ...
    def new_timestamp_group(self, timestamp: int, arrival_time: int) -> bool: ...
    def packet_out_of_order(self, timestamp: int) -> bool: ...

class OveruseDetector:
    hypothesis: Incomplete
    last_update_ms: Incomplete
    k_up: float
    k_down: float
    overuse_counter: int
    overuse_time: Incomplete
    overuse_time_threshold: int
    previous_offset: float
    threshold: float
    def __init__(self) -> None: ...
    def detect(self, offset: float, timestamp_delta_ms: float, num_of_deltas: int, now_ms: int) -> BandwidthUsage: ...
    def state(self) -> BandwidthUsage: ...
    def update_threshold(self, modified_offset: float, now_ms: int) -> None: ...

class OveruseEstimator:
    E: Incomplete
    previous_offset: float
    slope: Incomplete
    ts_delta_hist: Incomplete
    avg_noise: float
    var_noise: float
    process_noise: Incomplete
    def __init__(self) -> None: ...
    def num_of_deltas(self) -> int: ...
    def offset(self) -> float: ...
    def update(
        self,
        time_delta_ms: int,
        timestamp_delta_ms: float,
        size_delta: int,
        current_hypothesis: BandwidthUsage,
        now_ms: int,
    ) -> None: ...
    def update_min_frame_period(self, ts_delta: float) -> float: ...
    def update_noise_estimate(self, residual: float, ts_delta: float) -> None: ...

class RateBucket:
    count: int
    value: int
    def __init__(self, count: int = 0, value: int = 0) -> None: ...
    def __eq__(self, other: RateBucket) -> bool: ...  # type: ignore[override]

class RateCounter:
    def __init__(self, window_size: int, scale: int = 8000) -> None: ...
    def add(self, value: int, now_ms: int) -> None: ...
    def rate(self, now_ms: int) -> int | None: ...
    def reset(self) -> None: ...

class RemoteBitrateEstimator:
    incoming_bitrate: Incomplete
    incoming_bitrate_initialized: bool
    inter_arrival: Incomplete
    estimator: Incomplete
    detector: Incomplete
    rate_control: Incomplete
    last_update_ms: Incomplete
    ssrcs: Incomplete
    def __init__(self) -> None: ...
    def add(
        self, arrival_time_ms: int, abs_send_time: int, payload_size: int, ssrc: int
    ) -> tuple[int, list[int]] | None: ...
