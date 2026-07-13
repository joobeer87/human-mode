from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from .models import ActionReceipt, ReceiptRequest


def create_receipt(request: ReceiptRequest, *, created_at: str | None = None) -> ActionReceipt:
    created_at = created_at if created_at is not None else datetime.now(timezone.utc).isoformat()
    canonical = {"created_at": created_at, **request.model_dump(mode="json")}
    digest = hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    statement = {
        "simulated_submitted": "The demo shows the application as sent. No real information was sent.",
        "request_sent": "The demo request is ready for your grown-up. Nothing was sent or bought.",
        "parent_approved": "The grown-up approved the demo request. No real request, order, or payment happened.",
        "cancelled": "You cancelled before anything was sent.",
    }[request.outcome]
    return ActionReceipt(receipt_id=f"hmr-{digest[:16]}", created_at=created_at, scenario_id=request.scenario_id, mode=request.mode, action_id=request.action_id, outcome=request.outcome, values=request.values, disclosures=request.disclosures, supporter_shares=request.supporter_shares, source_node_ids=request.source_node_ids, statement=statement, integrity_sha256=digest)
