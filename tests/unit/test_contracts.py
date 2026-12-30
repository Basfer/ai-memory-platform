from __future__ import annotations

from core_contracts.models import AccessContext, NormalizedDocument


def _make_doc(*, body: str = "Initial text", acl_groups: list[str] | None = None) -> NormalizedDocument:
    return NormalizedDocument(
        doc_uid="doc-1",
        source_id="obsidian-team",
        source_type="obsidian",
        title="ADR Draft",
        uri="obsidian://vault/adr-draft.md",
        body=body,
        acl_groups=["GRP_ENG"] if acl_groups is None else acl_groups,
        visibility="restricted",
    )


def test_body_change_updates_content_hash_but_keeps_acl_hash() -> None:
    doc_v1 = _make_doc(body="Version 1", acl_groups=["GRP_ENG"])
    doc_v2 = _make_doc(body="Version 2", acl_groups=["GRP_ENG"])

    assert doc_v1.content_hash != doc_v2.content_hash
    assert doc_v1.acl_hash == doc_v2.acl_hash


def test_acl_change_updates_acl_hash_but_keeps_content_hash() -> None:
    doc_v1 = _make_doc(body="Same text", acl_groups=["GRP_ENG"])
    doc_v2 = _make_doc(body="Same text", acl_groups=["GRP_ENG", "GRP_SEC"])

    assert doc_v1.acl_hash != doc_v2.acl_hash
    assert doc_v1.content_hash == doc_v2.content_hash


def test_acl_hash_ignores_order_case_and_whitespace() -> None:
    doc_a = _make_doc(acl_groups=["GRP_B", "grp_a"])
    doc_b = _make_doc(acl_groups=["  GRP_A  ", "grp_b "])

    assert doc_a.acl_hash == doc_b.acl_hash


def test_access_context_normalizes_and_deduplicates_groups() -> None:
    ctx = AccessContext(
        principal="alice@corp.local",
        ad_groups=[" GRP_ALPHA ", "grp_beta", "GRP_ALPHA", "", "   "],
        auth_method="kerberos",
    )

    assert ctx.normalized_groups() == ["grp_alpha", "grp_beta"]