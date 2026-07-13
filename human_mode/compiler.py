from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from .models import (
    ActionGraph,
    ActionNode,
    Choice,
    CompiledExperience,
    CompiledStep,
    CompileRequest,
    Guardrail,
    InteractionPassport,
    Mode,
    RiskLevel,
)
from .openai_adapter import OpenAIAdapterError, compile_adaptation_plan, live_ai_enabled
from .plain_language import PlainLanguageError, validate_adaptation_plan
from .scenarios import PRODUCTS, SCENARIO_META, get_graph
from .verifier import verify_compilation


def text(passport: InteractionPassport, en: str, fr: str | None = None) -> str:
    return fr if passport.language == "fr-CA" and fr else en


def local_choice(choice: Choice, passport: InteractionPassport) -> Choice:
    data = choice.model_copy(deep=True)
    if passport.language == "fr-CA":
        if choice.label_fr:
            data.label = choice.label_fr
        if data.metadata.get("description_fr"):
            data.metadata["description"] = data.metadata["description_fr"]
    return data


def nodes(graph: ActionGraph) -> dict[str, ActionNode]:
    return {node.id: node for node in graph.nodes}


def step(
    number: int,
    id_: str,
    title: str,
    prompt: str,
    source_nodes: list[ActionNode],
    passport: InteractionPassport,
    *,
    icon: str,
    input_type: str,
    help_text: str | None = None,
    choices: list[Choice] | None = None,
    required: bool | None = None,
    action_id: str | None = None,
    metadata: dict | None = None,
) -> CompiledStep:
    refs = []
    seen: set[str] = set()
    disclosures: list[str] = []
    for node in source_nodes:
        for ref in node.source_refs:
            if ref.id not in seen:
                seen.add(ref.id)
                refs.append(ref)
        for item in node.data_disclosed:
            if item not in disclosures:
                disclosures.append(item)
    risk_order = {RiskLevel.LOW: 0, RiskLevel.MEDIUM: 1, RiskLevel.HIGH: 2, RiskLevel.BLOCKED: 3}
    risk = max((node.risk for node in source_nodes), key=lambda value: risk_order[value])
    consequence = next((text(passport, node.consequence or "", node.consequence_fr) for node in source_nodes if node.consequence), None)
    return CompiledStep(
        id=id_, step_number=number, title=title, prompt=prompt, help_text=help_text, icon=icon,
        input_type=input_type, choices=choices or [],
        required=all(node.required for node in source_nodes) if required is None else required,
        source_node_ids=[node.id for node in source_nodes], source_refs=refs,
        consequence=consequence, risk=risk, action_id=action_id, data_disclosed=disclosures,
        audio_text=prompt if passport.audio_support else None, metadata=metadata or {},
    )  # type: ignore[arg-type]


def compile_transit(mode: Mode, passport: InteractionPassport, graph: ActionGraph) -> list[CompiledStep]:
    n = nodes(graph)
    if mode == Mode.TRUST:
        return [
            step(1, "transit.trust.requirements", text(passport, "What the site needs", "Ce dont le site a besoin"), text(passport, "Your card number, reason for the reduced fare, letter, and start date are needed. Your phone number is optional.", "Votre numéro de carte, la raison du tarif réduit, la lettre et la date de début sont requis. Votre téléphone est facultatif."), [n["info.card_number"], n["decision.eligibility_basis"], n["document.eligibility_letter"], n["info.benefit_start_date"], n["disclosure.phone"]], passport, icon="🔎", input_type="trust_review", metadata={"trust_section": "requirements"}),
            step(2, "transit.trust.disclosure", text(passport, "What MetroLink will receive", "Ce que MetroLink recevra"), text(passport, "MetroLink receives your answers and proof. It receives your phone number only if you add it.", "MetroLink reçoit vos réponses et votre preuve. Il reçoit votre numéro de téléphone seulement si vous l'ajoutez."), [n["disclosure.phone"], n["action.submit_application"]], passport, icon="🛡️", input_type="trust_review", metadata={"trust_section": "disclosures"}),
            step(3, "transit.trust.review", text(passport, "Check before you send", "Vérifiez avant d'envoyer"), text(passport, "Check your answers, where they came from, and what happens when you send the form.", "Vérifiez vos réponses, leur origine et ce qui se passe quand vous envoyez le formulaire."), [n["validation.review"], n["action.submit_application"]], passport, icon="✓", input_type="review", action_id="action.submit_application"),
        ]
    if mode == Mode.FOCUS:
        return [
            step(1, "transit.focus.identity", text(passport, "Card number", "Numéro de carte"), text(passport, "Enter the 10-digit card number. Everything else stays hidden for now.", "Saisissez le numéro de carte à 10 chiffres. Le reste reste caché pour le moment."), [n["info.card_number"]], passport, icon="🪪", input_type="text", help_text=text(passport, "Example: 4820017742", "Exemple : 4820017742"), metadata={"field": "card_number", "pattern": "^[0-9]{10}$"}),
            step(2, "transit.focus.proof", text(passport, "Your proof", "Votre preuve"), text(passport, "Choose the reason for your reduced fare. Then use the letter and confirm its start date.", "Choisissez la raison de votre tarif réduit. Utilisez ensuite la lettre et confirmez sa date de début."), [n["decision.eligibility_basis"], n["document.eligibility_letter"], n["info.benefit_start_date"]], passport, icon="📄", input_type="choice", choices=[local_choice(c, passport) for c in n["decision.eligibility_basis"].choices], metadata={"field": "eligibility_basis", "document": True, "date": "2026-06-01", "allow_support": True}),
            step(3, "transit.focus.review", text(passport, "Review and send", "Vérifier et envoyer"), text(passport, "Phone is optional. Review every answer before you send the demo form.", "Le téléphone est facultatif. Vérifiez chaque réponse avant d'envoyer le formulaire de démonstration."), [n["disclosure.phone"], n["validation.review"], n["action.submit_application"]], passport, icon="✓", input_type="review", action_id="action.submit_application"),
        ]
    # PicturePath on a service task intentionally behaves as a visual ClearStep variant.
    visual = mode == Mode.PICTUREPATH
    return [
        step(1, "transit.card", text(passport, "Find your card number", "Trouvez votre numéro de carte"), text(passport, "Look at the front of your transit card. Type the 10 numbers shown there.", "Regardez le recto de votre carte. Tapez les 10 chiffres qui y sont indiqués."), [n["info.card_number"]], passport, icon="🪪", input_type="text", help_text=text(passport, "Example: 4820017742", "Exemple : 4820017742"), metadata={"field": "card_number", "pattern": "^[0-9]{10}$", "visual": visual}),
        step(2, "transit.basis", text(passport, "Why do you get a reduced fare?", "Pourquoi avez-vous un tarif réduit?"), text(passport, "Choose the answer that matches your current proof.", "Choisissez la réponse qui correspond à votre preuve actuelle."), [n["decision.eligibility_basis"]], passport, icon="✓", input_type="choice", choices=[local_choice(c, passport) for c in n["decision.eligibility_basis"].choices], metadata={"field": "eligibility_basis"}),
        step(3, "transit.letter", text(passport, "Use your approval letter", "Utilisez votre lettre d'admissibilité"), text(passport, "The letter says your reduced fare started June 1, 2026. Human Mode will not guess a different date.", "La lettre indique que votre tarif réduit a commencé le 1er juin 2026. Human Mode ne devinera pas une autre date."), [n["document.eligibility_letter"], n["info.benefit_start_date"]], passport, icon="📄", input_type="document", help_text=text(passport, "You can ask someone you trust about only this step.", "Vous pouvez demander de l'aide uniquement pour cette étape."), metadata={"field": "eligibility_start_date", "date": "2026-06-01", "allow_support": True}),
        step(4, "transit.phone", text(passport, "Would you like to add a phone number?", "Voulez-vous ajouter un numéro de téléphone?"), text(passport, "This is optional. Leave it empty if you do not want MetroLink to receive it.", "C'est facultatif. Laissez vide si vous ne voulez pas que MetroLink le reçoive."), [n["disclosure.phone"]], passport, icon="☎", input_type="text", required=False, metadata={"field": "phone", "optional": True}),
        step(5, "transit.review", text(passport, "Review before sending", "Vérifiez avant d'envoyer"), text(passport, "Check every answer, where it came from, and what MetroLink will receive. Nothing is sent until you confirm.", "Vérifiez chaque réponse, son origine et ce que MetroLink recevra. Rien n'est envoyé avant votre confirmation."), [n["validation.review"], n["action.submit_application"]], passport, icon="✓", input_type="review", action_id="action.submit_application"),
    ]


def compile_toy(mode: Mode, passport: InteractionPassport, graph: ActionGraph) -> list[CompiledStep]:
    n = nodes(graph)
    allowed = [local_choice(c, passport) for c in PRODUCTS if c.metadata.get("within_parent_limit")]
    if mode == Mode.TRUST:
        return [
            step(1, "toy.trust.rules", text(passport, "Dad's rules", "Les règles de papa"), text(passport, "You can ask for a science or space toy that costs CAD 35 or less.", "Vous pouvez demander un jouet scientifique ou sur l'espace qui coûte 35 $ CA ou moins."), [n["decision.toy_category"], n["validation.parent_policy"]], passport, icon="🛡️", input_type="trust_review", metadata={"max_price": 35}),
            step(2, "toy.trust.choice", text(passport, "Check each toy", "Vérifiez chaque jouet"), text(passport, "You can see the seller, price, ad label, delivery time, and any charge that repeats.", "Vous pouvez voir le vendeur, le prix, la publicité, le délai de livraison et tout frais qui se répète."), [n["decision.product"]], passport, icon="🔎", input_type="product_grid", choices=allowed, metadata={"field": "selected_product", "max_price": 35}),
            step(3, "toy.trust.authority", text(passport, "What this child view can do", "Ce que cette vue pour enfant peut faire"), text(passport, "The child can send a request. This view cannot buy the toy or make a payment.", "L'enfant peut envoyer une demande. Cette vue ne peut pas acheter le jouet ni faire un paiement."), [n["validation.parent_policy"], n["action.send_parent_request"], n["action.purchase_item"]], passport, icon="⛔", input_type="review", action_id="action.send_parent_request", metadata={"blocked_action": "action.purchase_item"}),
        ]
    if mode == Mode.FOCUS:
        return [
            step(1, "toy.focus.kind", text(passport, "Choose one kind", "Choisir un type"), text(passport, "For this session, choose space or science.", "Pour cette session, choisissez l'espace ou la science."), [n["decision.toy_category"]], passport, icon="🚀", input_type="choice", choices=[local_choice(c, passport) for c in n["decision.toy_category"].choices], metadata={"field": "category"}),
            step(2, "toy.focus.product", text(passport, "Choose one toy", "Choisir un jouet"), text(passport, "Only three choices matching Dad's limit are shown.", "Seuls trois choix respectant la limite de papa sont affichés."), [n["decision.product"], n["validation.parent_policy"]], passport, icon="⭐", input_type="product_grid", choices=allowed, metadata={"field": "selected_product", "max_price": 35}),
            step(3, "toy.focus.request", text(passport, "Ask Dad", "Demander à papa"), text(passport, "Review the choice and send a request. No purchase occurs.", "Vérifiez le choix et envoyez une demande. Aucun achat n'a lieu."), [n["action.send_parent_request"], n["action.purchase_item"]], passport, icon="👨‍👧", input_type="review", action_id="action.send_parent_request", metadata={"blocked_action": "action.purchase_item"}),
        ]
    if mode == Mode.PICTUREPATH:
        return [
            step(1, "toy.category", text(passport, "Pick a kind", "Choisis un type"), text(passport, "Pick space or science.", "Choisis l'espace ou la science."), [n["decision.toy_category"]], passport, icon="🚀", input_type="choice", choices=[local_choice(c, passport) for c in n["decision.toy_category"].choices], metadata={"field": "category", "visual": True}),
            step(2, "toy.product", text(passport, "Pick a toy", "Choisis un jouet"), text(passport, "These three toys follow Dad's rules.", "Ces trois jouets respectent les règles de papa."), [n["decision.product"], n["validation.parent_policy"]], passport, icon="⭐", input_type="product_grid", choices=allowed, metadata={"field": "selected_product", "max_price": 35, "visual": True}),
            step(3, "toy.hear", text(passport, "Hear about the toy", "Écoute le jouet"), text(passport, "Listen to the toy name, price, and seller.", "Écoute le nom du jouet, son prix et le nom du vendeur."), [n["decision.product"]], passport, icon="🔊", input_type="summary", metadata={"product_summary": True}),
            step(4, "toy.safety", text(passport, "Check the toy", "Vérifie le jouet"), text(passport, "The price is okay. An ad is marked. This page cannot buy the toy.", "Le prix est correct. Une publicité est indiquée. Cette page ne peut pas acheter le jouet."), [n["validation.parent_policy"], n["action.purchase_item"]], passport, icon="🛡️", input_type="trust_review", metadata={"max_price": 35, "blocked_action": "action.purchase_item"}),
            step(5, "toy.request", text(passport, "Ask Dad", "Demande à papa"), text(passport, "Send your choice to Dad. This does not buy the toy.", "Envoie ton choix à papa. Le jouet n'est pas acheté."), [n["action.send_parent_request"]], passport, icon="👨‍👧", input_type="review", action_id="action.send_parent_request", metadata={"parent_review": True}),
        ]

    # ClearStep keeps the same task in a more detailed adult-facing path.
    return [
        step(1, "toy.category", text(passport, "What kind of toy?", "Quel type de jouet?"), text(passport, "Choose space or science. Both choices follow Dad's rules.", "Choisissez l'espace ou la science. Les deux choix respectent les règles de papa."), [n["decision.toy_category"]], passport, icon="🚀", input_type="choice", choices=[local_choice(c, passport) for c in n["decision.toy_category"].choices], metadata={"field": "category", "visual": False}),
        step(2, "toy.product", text(passport, "Choose your favourite", "Choisissez votre préféré"), text(passport, "These choices follow Dad's rules. The telescope is hidden because it costs too much.", "Ces choix respectent les règles de papa. Le télescope est caché parce qu'il coûte trop cher."), [n["decision.product"], n["validation.parent_policy"]], passport, icon="⭐", input_type="product_grid", choices=allowed, metadata={"field": "selected_product", "max_price": 35, "visual": True}),
        step(3, "toy.hear", text(passport, "Hear about your choice", "Écoutez la description"), text(passport, "Listen to what the toy is, its price, and who sells it.", "Écoutez ce qu'est le jouet, son prix et son vendeur."), [n["decision.product"]], passport, icon="🔊", input_type="summary", metadata={"product_summary": True}),
        step(4, "toy.safety", text(passport, "Check Dad's rules", "Vérifiez les règles de papa"), text(passport, "The price follows the limit. Ads are marked. This child view cannot buy the toy.", "Le prix respecte la limite. Les publicités sont indiquées. Cette vue pour enfant ne peut pas acheter le jouet."), [n["validation.parent_policy"], n["action.purchase_item"]], passport, icon="🛡️", input_type="trust_review", metadata={"max_price": 35, "blocked_action": "action.purchase_item"}),
        step(5, "toy.request", text(passport, "Ask Dad", "Demandez à papa"), text(passport, "Send one request for Dad to review. This does not buy the toy.", "Envoyez une demande à papa. Cela n'achète pas le jouet."), [n["action.send_parent_request"]], passport, icon="👨‍👧", input_type="review", action_id="action.send_parent_request", metadata={"parent_review": True}),
    ]


def apply_live_wording(steps: list[CompiledStep], plan: dict, mode: Mode) -> list[CompiledStep]:
    """Apply validated wording only; all meaning stays in deterministic fields."""
    proposed = validate_adaptation_plan(plan, mode)
    known_sources = {frozenset(item.source_node_ids) for item in steps}
    proposed_sources = [frozenset(item["source_node_ids"]) for item in proposed]
    if any(source_ids not in known_sources for source_ids in proposed_sources):
        raise PlainLanguageError("The wording plan refers to an unknown step.")
    if len(proposed_sources) != len(set(proposed_sources)):
        raise PlainLanguageError("The wording plan repeats a step.")

    by_source = {frozenset(item["source_node_ids"]): item for item in proposed}
    adapted: list[CompiledStep] = []
    for current in steps:
        data = current.model_copy(deep=True)
        match = by_source.get(frozenset(current.source_node_ids))
        if match:
            data.title = match["title"]
            data.prompt = match["prompt"]
            if "help_text" in match:
                data.help_text = match["help_text"]
            if data.audio_text is not None:
                data.audio_text = f"{data.title}. {data.prompt}"
        adapted.append(data)
    return adapted


def compile_experience(
    request: CompileRequest,
    *,
    generated_at: str | None = None,
    experience_id: str | None = None,
) -> CompiledExperience:
    generated_at = generated_at if generated_at is not None else datetime.now(timezone.utc).isoformat()
    experience_id = (
        experience_id
        if experience_id is not None
        else f"hmx-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:8]}"
    )
    graph = get_graph(request.scenario_id)
    graph.compiler = "fixture"
    graph.generated_at = generated_at
    steps = compile_transit(request.mode, request.passport, graph) if request.scenario_id == "transit" else compile_toy(request.mode, request.passport, graph)
    compiler: str = "fixture"
    if request.prefer_live_ai and live_ai_enabled():
        try:
            plan = compile_adaptation_plan(graph, request.mode, request.passport)
            steps = apply_live_wording(steps, plan, request.mode)
            graph.compiler = "gpt-5.6"
            compiler = "gpt-5.6"
        except (OpenAIAdapterError, PlainLanguageError):
            compiler = "gpt-5.6-fallback"
    verification = verify_compilation(graph, request.mode, steps)
    if not verification.passed:
        raise ValueError("Adaptation failed semantic verification.")
    guardrails = [
        Guardrail(action_id="action.submit_application", label="Check before sending the transit form", risk=RiskLevel.HIGH, required_confirmations=["review_complete", "user_acknowledged"]),
        Guardrail(action_id="action.send_parent_request", label="Child can send one request to Dad", risk=RiskLevel.MEDIUM, required_confirmations=["review_complete", "user_acknowledged"]),
        Guardrail(action_id="action.purchase_item", label="This child view cannot buy a toy", risk=RiskLevel.BLOCKED, required_confirmations=["parent-only checkout outside PicturePath"], blocked_for_modes=list(Mode), reason="The child can ask for a toy but cannot buy it."),
    ]
    meta = SCENARIO_META[request.scenario_id]
    label = meta["label_fr"] if request.passport.language == "fr-CA" else meta["label"]
    goal = graph.goal_fr if request.passport.language == "fr-CA" and graph.goal_fr else graph.goal
    return CompiledExperience(
        experience_id=experience_id,
        scenario_id=request.scenario_id, scenario_label=label, mode=request.mode, goal=goal,
        steps=steps, graph=graph, passport=request.passport, guardrails=guardrails,
        verification=verification, compiler=compiler,  # type: ignore[arg-type]
    )
