from __future__ import annotations

from uuid import uuid4

from .models import GuardRequest, GuardResponse, Mode, RiskLevel, SupportShareRequest, SupportShareResponse
from .scenarios import get_graph


def evaluate_action(request: GuardRequest) -> GuardResponse:
    graph = get_graph(request.scenario_id)
    node = next((item for item in graph.nodes if item.id == request.action_id), None)
    if node is None:
        return GuardResponse(allowed=False, action_id=request.action_id, risk=RiskLevel.BLOCKED, reasons=["Action is not declared by the website task model."], required_confirmations=[])
    if request.action_id == "action.purchase_item":
        return GuardResponse(allowed=False, action_id=request.action_id, risk=RiskLevel.BLOCKED, reasons=["PicturePath never grants checkout or payment authority to the child session."], required_confirmations=["Parent must leave PicturePath and use a separate authenticated checkout flow."])
    reasons: list[str] = []
    if not request.review_complete:
        reasons.append("Complete the transaction review.")
    if not request.user_acknowledged:
        reasons.append("Acknowledge the consequence before continuing.")
    if request.action_id == "action.submit_application" and request.mode == Mode.PICTUREPATH:
        reasons.append("Public-service submission is not available in PicturePath.")
    return GuardResponse(allowed=not reasons, action_id=request.action_id, risk=node.risk, reasons=["All deterministic confirmation gates passed."] if not reasons else reasons, required_confirmations=["review_complete", "user_acknowledged"])


def create_scoped_share(request: SupportShareRequest) -> SupportShareResponse:
    if not request.consent_confirmed:
        return SupportShareResponse(accepted=False, reasons=["The user must confirm consent for this exact share."])
    valid_ids = {node.id for node in get_graph(request.scenario_id).nodes}
    if request.node_ids[0] not in valid_ids:
        return SupportShareResponse(accepted=False, reasons=[f"Unknown ActionGraph node: {request.node_ids[0]}"])
    return SupportShareResponse(accepted=True, share_id=f"share-{uuid4().hex[:12]}", visible_scope=request.node_ids, expires_in_minutes=30, reasons=["Only the selected question or field is visible to the supporter."])
