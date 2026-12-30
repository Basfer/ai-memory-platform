from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

Visibility = Literal["public", "org", "restricted"]
SourceType = Literal["obsidian", "md", "jira", "confluence", "csv", "xlsx", "pdf", "docx"]


class AccessContext(BaseModel):
    principal: str
    ad_groups: list[str] = Field(default_factory=list)
    auth_method: Literal["kerberos", "spnego", "header", "dev"] = "kerberos"

    def normalized_groups(self) -> list[str]:
        return sorted({g.strip().lower() for g in self.ad_groups if g.strip()})


class NormalizedDocument(BaseModel):
    doc_uid: str
    source_id: str
    source_type: SourceType
    title: str
    uri: str
    body: str
    acl_groups: list[str] = Field(default_factory=list)
    visibility: Visibility = "restricted"
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def content_hash(self) -> str:
        payload = json.dumps(
            {
                "title": self.title,
                "uri": self.uri,
                "body": self.body,
                "metadata": self.metadata,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @property
    def acl_hash(self) -> str:
        payload = json.dumps(
            {
                "visibility": self.visibility,
                "acl_groups": sorted({g.strip().lower() for g in self.acl_groups if g.strip()}),
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class PlatformError(BaseModel):
    code: Literal["ACCESS_DENIED", "UPSTREAM_UNAVAILABLE", "INVALID_CONTRACT", "CONFLICT"]
    message: str
    retryable: bool = False