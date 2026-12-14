from dataclasses import dataclass


@dataclass
class ResourceLimits:
    time_limit_seconds: int = 5
    memory_limit_mb: int = 512
    cpu_limit: float = 1.0
    pids_limit: int = 64
    output_limit_bytes: int = 65536