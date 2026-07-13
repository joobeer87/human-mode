from __future__ import annotations

from uuid import uuid4

from .models import GuardRequest, GuardResponse, Mode, RiskLevel, SupportShareRequest, SupportShareResponse
from .scenarios import get_graph


def evaluate_action(request: GuardRequest) -> GuardResponse:
    graph = get_graph(request.scenario_id)
    node = next((item for item in graph.nodes if item.id == request.action_id), None)
    if node is None:
        return GuardResponse(allowed=False, action_id=request.action_id, risk=RiskLevel.BLOCKED, reasons=["Human Mode cannot use this website button."], required_confirmations=[])
    if request.action_id == "action.purchase_item":
        return GuardResponse(allowed=False, action_id=request.action_id, risk=RiskLevel.BLOCKED, reasons=["This child view cannot buy or pay for anything."], required_confirmations=["A parent must check out separately."])
    reasons: list[str] = []
    if not request.review_complete:
        reasons.append("Review the information before continuing.")
    if not request.user_acknowledged:
        reasons.append("Confirm that you understand what will happen.")
    if request.action_id == "action.submit_application" and request.mode == Mode.PICTUREPATH:
        reasons.append("This child view cannot send this application.")
    return GuardResponse(allowed=not reasons, action_id=request.action_id, risk=node.risk, reasons=["The checks are complete."] if not reasons else reasons, required_confirmations=["review_complete", "user_acknowledged"])


def create_scoped_share(request: SupportShareRequest) -> SupportShareResponse:
    if not request.consent_confirmed:
        return SupportShareResponse(accepted=False, reasons=["Check the box to create this local preview."])
    valid_ids = {node.id for node in get_graph(request.scenario_id).nodes}
    if request.node_ids[0] not in valid_ids:
        return SupportShareResponse(accepted=False, reasons=["That question is not available in this local preview."])
    return SupportShareResponse(accepted=True, share_id=f"share-{uuid4().hex[:12]}", visible_scope=request.node_ids, expires_in_minutes=30, reasons=["A local preview of this one question is ready on this device."])
