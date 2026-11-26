from __future__ import annotations

from datetime import datetime, timedelta


class SystemClock:
    """Wall clock plus an in-process offset.

    `set_now` keeps the offset instead of changing the OS clock, so it works without root
    (laptop/mock mode). The Pi adapter must also write the OS clock and the RTC.
    """

    def __init__(self) -> None:
        self._offset = timedelta()

    def now(self) -> datetime:
        return datetime.now().astimezone() + self._offset

    def set_now(self, moment: datetime) -> None:
        self._offset = moment - datetime.now().astimezone()
