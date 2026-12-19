from datetime import datetime


class RunInfo:
    def __init__(
        self,
        term: str,
        status: str,
        started_at: datetime | None,
        finished_at: datetime | None,
        fetched: int | None,
        inserted: int | None,
        error: str | None,
    ):
        self._term = term
        self.status = status
        self.started_at = started_at
        self.finished_at = finished_at
        self.fetched = fetched
        self.inserted = inserted
        self.error = error

    @property
    def term(self) -> str:
        return self._term

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, status: str) -> None:
        if status not in ("running", "success", "failed"):
            raise ValueError("Invalid status value")

        self._status = status.capitalize()

    @property
    def started_at(self) -> str:
        if self._started_at is None:
            return "-"
        return self._started_at.strftime("%b %d, %H:%M")

    @started_at.setter
    def started_at(self, started_at: datetime | None) -> None:
        self._started_at = started_at

    @property
    def finished_at(self) -> str:
        if self._finished_at is None:
            return "-"
        return self._finished_at.strftime("%b %d, %H:%M:%S")

    @finished_at.setter
    def finished_at(self, finished_at: datetime | None) -> None:
        self._finished_at = finished_at

    @property
    def fetched(self) -> str:
        if self._fetched is None:
            return "-"
        return str(self._fetched)

    @fetched.setter
    def fetched(self, fetched: int | None) -> None:
        self._fetched = fetched

    @property
    def inserted(self) -> str:
        if self._inserted is None:
            return "-"
        return str(self._inserted)

    @inserted.setter
    def inserted(self, inserted: int | None) -> None:
        self._inserted = inserted

    @property
    def error(self) -> str:
        if not self._error:
            return "-"
        return self._error

    @error.setter
    def error(self, error: str | None) -> None:
        self._error = error
