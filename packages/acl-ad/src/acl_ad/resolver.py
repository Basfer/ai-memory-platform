from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from core_contracts.models import AccessContext, PlatformError


class GroupDirectory(Protocol):
    """Абстракция источника групп AD/LDAP (в тестах — фейк, в проде — адаптер)."""

    def resolve_nested_groups(self, principal: str) -> list[str]: ...

class DirectoryLookupError(RuntimeError):
    """Ожидаемый сбой каталога AD/LDAP (таймаут, сеть, недоступность)."""


@dataclass
class _CacheEntry:
    groups: tuple[str, ...]
    expires_at: datetime


class AclResolver:
    """Fail-closed резолвер групп с TTL-кэшем."""

    def __init__(
        self,
        directory: GroupDirectory,
        *,
        ttl_seconds: int = 300,
    ) -> None:
        self._directory = directory
        self._ttl = timedelta(seconds=ttl_seconds)
        self._cache: dict[str, _CacheEntry] = {}

    def resolve(
        self,
        context: AccessContext,
        *,
        now: datetime | None = None,
    ) -> tuple[AccessContext | None, PlatformError | None]:
        principal = context.principal.strip().lower()
        if not principal:
            return None, PlatformError(
                code="ACCESS_DENIED",
                message="Empty principal: fail-closed",
                retryable=False,
            )

        current_time = now or datetime.now(UTC)
        cached = self._cache.get(principal)
        if cached is not None and cached.expires_at > current_time:
            merged = sorted(set(context.normalized_groups()) | set(cached.groups))
            return (
                AccessContext(
                    principal=principal,
                    ad_groups=merged,
                    auth_method=context.auth_method,
                ),
                None,
            )

        try:
            raw_groups = self._directory.resolve_nested_groups(principal)
        except DirectoryLookupError:
            # Fail-closed: при сбое каталога не отдаём старые/расширенные права молча
            return None, PlatformError(
                code="UPSTREAM_UNAVAILABLE",
                message="AD group resolution failed: fail-closed",
                retryable=True,
            )

        normalized = tuple(sorted({g.strip().lower() for g in raw_groups if g.strip()}))
        self._cache[principal] = _CacheEntry(
            groups=normalized,
            expires_at=current_time + self._ttl,
        )

        merged = sorted(set(context.normalized_groups()) | set(normalized))
        return (
            AccessContext(
                principal=principal,
                ad_groups=merged,
                auth_method=context.auth_method,
            ),
            None,
        )

    def invalidate(self, principal: str) -> None:
        self._cache.pop(principal.strip().lower(), None)