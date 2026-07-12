from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from .models import ActionReceipt, ReceiptRequest


def create_receipt(request: ReceiptRequest) -> ActionReceipt:
    created_at = datetime.now(timezone.utc).isoformat()
    canonical = {"created_at": created_at, **request.model_dump(mode="json")}
    digest = hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    statement = {
        "simulated_submitted": "The demo application was submitted to the simulated service portal.",
        "request_sent": "One supervised product request was sent to Dad. No purchase occurred.",
        "parent_approved": "Dad approved the simulated request. No real order or payment occurred.",
        "cancelled": "The action was cancelled before information was sent.",
    }[request.outcome]
    return ActionReceipt(receipt_id=f"hmr-{digest[:16]}", created_at=created_at, scenario_id=request.scenario_id, mode=request.mode, action_id=request.action_id, outcome=request.outcome, values=request.values, disclosures=request.disclosures, supporter_shares=request.supporter_shares, source_node_ids=request.source_node_ids, statement=statement, integrity_sha256=digest)
