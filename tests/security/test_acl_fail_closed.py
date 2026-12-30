from __future__ import annotations

from datetime import UTC, datetime, timedelta

from acl_ad.resolver import AclResolver, DirectoryLookupError
from core_contracts.models import AccessContext


class FakeDirectory:
    def __init__(self, groups_by_user: dict[str, list[str]], *, fail: bool = False) -> None:
        self._groups_by_user = groups_by_user
        self.fail = fail
        self.calls = 0

    def resolve_nested_groups(self, principal: str) -> list[str]:
        self.calls += 1
        if self.fail:
            raise DirectoryLookupError("LDAP/AD connection timeout")
        return list(self._groups_by_user.get(principal, []))


def test_empty_principal_is_fail_closed_access_denied() -> None:
    directory = FakeDirectory({"alice@corp.local": ["GRP_ENG"]})
    resolver = AclResolver(directory)

    ctx, err = resolver.resolve(AccessContext(principal="   ", auth_method="kerberos"))

    assert ctx is None
    assert err is not None
    assert err.code == "ACCESS_DENIED"
    assert err.retryable is False
    assert directory.calls == 0


def test_directory_exception_returns_upstream_unavailable_and_no_context() -> None:
    directory = FakeDirectory({}, fail=True)
    resolver = AclResolver(directory)

    ctx, err = resolver.resolve(
        AccessContext(
            principal="alice@corp.local",
            ad_groups=["GRP_ADMIN"],  # клиентские заголовки сами по себе не должны спасать при сбое
            auth_method="kerberos",
        )
    )

    assert ctx is None
    assert err is not None
    assert err.code == "UPSTREAM_UNAVAILABLE"
    assert err.retryable is True


def test_invalidate_revokes_cached_groups_immediately() -> None:
    directory = FakeDirectory({"alice@corp.local": ["GRP_ENG", "GRP_SEC"]})
    resolver = AclResolver(directory, ttl_seconds=600)
    t0 = datetime(2026, 12, 30, 10, 0, tzinfo=UTC)

    ctx1, err1 = resolver.resolve(AccessContext(principal="Alice@corp.local"), now=t0)
    assert err1 is None
    assert ctx1 is not None
    assert ctx1.normalized_groups() == ["grp_eng", "grp_sec"]
    assert directory.calls == 1

    # В пределах TTL повторный запрос берёт кэш (пока не случился отзыв прав)
    ctx2, err2 = resolver.resolve(
        AccessContext(principal="alice@corp.local"),
        now=t0 + timedelta(seconds=60),
    )
    assert err2 is None
    assert ctx2 is not None
    assert directory.calls == 1

    # Отзыв прав в источнике + инвалидация кэша
    directory._groups_by_user["alice@corp.local"] = ["GRP_ENG"]
    resolver.invalidate("ALICE@corp.local")

    ctx3, err3 = resolver.resolve(
        AccessContext(principal="alice@corp.local"),
        now=t0 + timedelta(seconds=61),
    )
    assert err3 is None
    assert ctx3 is not None
    assert ctx3.normalized_groups() == ["grp_eng"]
    assert directory.calls == 2