import time
from dataclasses import dataclass

from app.core.errors import forbidden, unauthorized


@dataclass(frozen=True, slots=True)
class Principal:
    subject: str
    roles: frozenset[str]
    permissions: frozenset[str]
    expires_at: int

    def require(self, permission: str) -> None:
        if self.expires_at <= time.time():
            raise unauthorized()
        if permission not in self.permissions:
            raise forbidden()
