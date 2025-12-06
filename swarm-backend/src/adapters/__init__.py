# Series API Adapters

from src.adapters.series_adapter import (
    SeriesAdapter,
    get_series_adapter,
    close_series_adapter,
)

from src.adapters.intro_detector import (
    detect_intro_request,
    IntroRequestResult,
)

__all__ = [
    "SeriesAdapter",
    "get_series_adapter",
    "close_series_adapter",
    "detect_intro_request",
    "IntroRequestResult",
]
