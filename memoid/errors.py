from datetime import datetime
from typing import Any, Dict, Optional

from .types import parse_datetime


class MemoidError(Exception):
    """Raised when a request fails. status_code is None when no response arrived."""

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        body: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.body: Dict[str, Any] = body or {}
        self.kind: Optional[str] = self.body.get("kind")
        self.used: Optional[int] = self.body.get("used")
        self.limit: Optional[int] = self.body.get("limit")
        self.plan: Optional[str] = self.body.get("plan")
        self.resets_at: Optional[datetime] = parse_datetime(self.body.get("resets_at"))

    def __str__(self) -> str:
        if self.status_code is None:
            return self.message
        return f"{self.status_code}: {self.message}"
