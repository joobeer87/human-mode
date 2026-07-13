from __future__ import annotations

from copy import deepcopy
from typing import Any

from .models import ActionEdge, ActionGraph, ActionNode, Choice, NodeKind, RiskLevel, SourceRef


def ref(id_: str, label: str, source_type: str, locator: str, excerpt: str | None = None) -> SourceRef:
    return SourceRef(id=id_, label=label, source_type=source_type, locator=locator, excerpt=excerpt)  # type: ignore[arg-type]


TRANSIT_REFS = {
    "instructions": ref("transit.page.instructions", "Eligibility instructions", "page", "eligibility-instructions", "Applicants must provide current evidence."),
    "card": ref("transit.page.card", "Transit card illustration", "page", "card-number-help", "Use the 10-digit number printed on the front."),
    "category": ref("transit.page.category", "Eligibility category field", "page", "eligibility-category", "Select the category matching current proof."),
    "letter": ref("transit.document.letter", "Eligibility letter", "document", "/static/assets/transit_eligibility_letter.pdf", "Eligibility effective date: June 1, 2026."),
    "phone": ref("transit.page.phone", "Optional phone field", "page", "phone-field", "Telephone contact is optional."),
    "submit": ref("transit.page.submit", "Submit section", "page", "submit-section", "Submission sends the application to MetroLink."),
}

PRODUCTS = [
    Choice(id="moon_rocket", label="Moon Rocket Set", label_fr="Ensemble fusée lunaire", icon="🚀", image="/static/assets/toy_rocket.svg", metadata={"category": "space", "price": 24.99, "seller": "ToyOrbit Direct", "shipping": "Free delivery Tuesday", "sponsored": True, "recurring": False, "age": "6+", "within_parent_limit": True, "description": "Build a rocket and launch a foam capsule.", "description_fr": "Construis une fusée et lance une capsule en mousse."}),
    Choice(id="dino_lab", label="Dinosaur Dig Lab", label_fr="Laboratoire de fouilles dinosaures", icon="🦕", image="/static/assets/toy_dino.svg", metadata={"category": "science", "price": 29.50, "seller": "BrightMinds Toys", "shipping": "Delivery Wednesday", "sponsored": False, "recurring": False, "age": "7+", "within_parent_limit": True, "description": "Dig out six dinosaur fossils with safe tools.", "description_fr": "Découvre six fossiles avec des outils sécuritaires."}),
    Choice(id="color_blocks", label="Magnetic Color Blocks", label_fr="Blocs magnétiques colorés", icon="🧱", image="/static/assets/toy_blocks.svg", metadata={"category": "science", "price": 34.00, "seller": "North Star Play", "shipping": "Free delivery Friday", "sponsored": False, "recurring": False, "age": "5+", "within_parent_limit": True, "description": "Make colourful buildings with 48 magnetic pieces.", "description_fr": "Crée des bâtiments avec 48 pièces magnétiques."}),
    Choice(id="star_scope", label="Junior Star Telescope", label_fr="Télescope junior", icon="🔭", image="/static/assets/toy_telescope.svg", metadata={"category": "space", "price": 39.99, "seller": "SkyLab Market", "shipping": "Delivery Monday", "sponsored": False, "recurring": False, "age": "8+", "within_parent_limit": False, "description": "See the moon with a compact beginner telescope.", "description_fr": "Observe la lune avec un petit télescope."}),
]

TOY_REFS = {
    "results": ref("toy.page.results", "Search results", "page", "product-results", "Space toys with mixed price, seller, and sponsored information."),
    "policy": ref("toy.user.parent_policy", "Grown-up's rules", "user", "parent-policy", "Science or space toys; up to CAD 35; ask a trusted grown-up only; the child cannot buy anything."),
    "request": ref("toy.page.request", "Ask a grown-up button", "page", "ask-dad", "Prepares one choice for a trusted grown-up on the same device. It does not send or buy anything."),
}


def transit_graph() -> ActionGraph:
    nodes = [
        ActionNode(id="goal.renew_transit", kind=NodeKind.GOAL, title="Renew a reduced-fare transit card", title_fr="Renouveler une carte de transport à tarif réduit", description="Finish the renewal without guessing or sharing more than needed.", description_fr="Terminer le renouvellement sans deviner ni partager plus que nécessaire.", required=True, source_refs=[TRANSIT_REFS["instructions"]], ui_component="goal"),
        ActionNode(id="info.card_number", kind=NodeKind.INFORMATION, title="Transit card number", title_fr="Numéro de carte de transport", description="Enter the 10-digit number printed on the front of the card.", description_fr="Saisir le numéro à 10 chiffres imprimé au recto.", required=True, source_refs=[TRANSIT_REFS["card"]], dependencies=["goal.renew_transit"], ui_component="text"),
        ActionNode(id="decision.eligibility_basis", kind=NodeKind.DECISION, title="Reason for reduced fare", title_fr="Raison du tarif réduit", description="Choose the answer that matches your current document.", description_fr="Choisir la réponse qui correspond à votre document actuel.", required=True, source_refs=[TRANSIT_REFS["category"], TRANSIT_REFS["letter"]], dependencies=["info.card_number"], ui_component="choice", choices=[Choice(id="eligibility_letter", label="I have an approved letter for the reduced fare", label_fr="J'ai une lettre approuvée pour le tarif réduit", icon="📄"), Choice(id="disability_assistance", label="I receive disability assistance", label_fr="Je reçois de l'aide liée à un handicap", icon="✓"), Choice(id="not_sure", label="I am not sure", label_fr="Je ne suis pas certain", icon="?")]),
        ActionNode(id="document.eligibility_letter", kind=NodeKind.DOCUMENT, title="Approval letter", title_fr="Lettre d'approbation", description="Use the letter provided for this step.", description_fr="Utiliser la lettre fournie pour cette étape.", required=True, source_refs=[TRANSIT_REFS["letter"]], dependencies=["decision.eligibility_basis"], data_disclosed=["approval letter"], ui_component="document"),
        ActionNode(id="info.benefit_start_date", kind=NodeKind.INFORMATION, title="Reduced-fare start date", title_fr="Date de début du tarif réduit", description="The letter says June 1, 2026. Use that date.", description_fr="La lettre indique le 1er juin 2026. Utiliser cette date.", required=True, source_refs=[TRANSIT_REFS["letter"]], dependencies=["document.eligibility_letter"], ui_component="date"),
        ActionNode(id="disclosure.phone", kind=NodeKind.DISCLOSURE, title="Phone number", title_fr="Numéro de téléphone", description="Optional. MetroLink uses it only if they have a question.", description_fr="Facultatif. MetroLink l'utilise seulement s'il a une question.", required=False, source_refs=[TRANSIT_REFS["phone"]], dependencies=["info.benefit_start_date"], data_disclosed=["phone number"], ui_component="text", tags=["optional", "privacy"]),
        ActionNode(id="validation.review", kind=NodeKind.VALIDATION, title="Review every answer", title_fr="Vérifier chaque réponse", description="Check your answers, where they came from, what you skipped, and what the real task would send.", description_fr="Vérifier les réponses, leur source, les éléments laissés vides et ce que la vraie demande enverrait.", required=True, dependencies=["info.card_number", "decision.eligibility_basis", "document.eligibility_letter", "info.benefit_start_date"], ui_component="review"),
        ActionNode(id="action.submit_application", kind=NodeKind.ACTION, title="Send renewal form", title_fr="Envoyer le formulaire de renouvellement", description="In the real task, this sends the form to MetroLink. This demo sends nothing.", description_fr="Dans la vraie demande, ceci envoie le formulaire à MetroLink. Cette démo n'envoie rien.", required=True, source_refs=[TRANSIT_REFS["submit"]], dependencies=["validation.review"], risk=RiskLevel.HIGH, reversible=False, consequence="In the real task, MetroLink would receive your answers, letter, and phone number if you added it. This demo sends nothing.", consequence_fr="Dans la vraie demande, MetroLink recevrait vos réponses, votre lettre et votre numéro de téléphone si vous l'avez ajouté. Cette démo n'envoie rien.", data_disclosed=["transit card number", "reason for reduced fare", "approval letter", "reduced-fare start date", "phone number only if provided"], ui_component="submit", tags=["consequential"]),
    ]
    edges = [ActionEdge(source=nodes[i].id, target=nodes[i+1].id, relation="leads_to") for i in range(len(nodes)-1)]
    return ActionGraph(id="ag.transit.renewal.v1", scenario_id="transit", goal=nodes[0].title, goal_fr=nodes[0].title_fr, source_site="MetroLink Services", source_url="/demo/transit", nodes=nodes, edges=edges, consequential_actions=["action.submit_application"])


def toy_graph() -> ActionGraph:
    nodes = [
        ActionNode(id="goal.find_toy", kind=NodeKind.GOAL, title="Choose a toy and ask your grown-up", title_fr="Choisir un jouet et demander à ton adulte", description="Choose one toy and ask a trusted grown-up on the same device. Nothing is sent or bought.", description_fr="Choisis un jouet et demande à un adulte de confiance sur le même appareil. Rien n'est envoyé ni acheté.", required=True, source_refs=[TOY_REFS["policy"]], ui_component="goal"),
        ActionNode(id="decision.toy_category", kind=NodeKind.DECISION, title="Choose a kind of toy", title_fr="Choisir un type de jouet", description="Choose space or science toys.", description_fr="Choisis des jouets sur l'espace ou des jouets scientifiques.", required=True, source_refs=[TOY_REFS["policy"]], dependencies=["goal.find_toy"], choices=[Choice(id="space", label="Space toys", label_fr="Jouets sur l'espace", icon="🚀"), Choice(id="science", label="Science toys", label_fr="Jouets scientifiques", icon="🔬")], ui_component="choice"),
        ActionNode(id="decision.product", kind=NodeKind.DECISION, title="Choose a favourite", title_fr="Choisir ton préféré", description="Show toys that follow your grown-up's rules.", description_fr="Montre les jouets qui respectent les règles de ton adulte.", required=True, source_refs=[TOY_REFS["results"], TOY_REFS["policy"]], dependencies=["decision.toy_category"], choices=PRODUCTS, ui_component="product_grid"),
        ActionNode(id="validation.parent_policy", kind=NodeKind.VALIDATION, title="Check the grown-up's rules", title_fr="Vérifier les règles de l'adulte", description="The toy must cost CAD 35 or less. You can ask your grown-up, but you cannot buy it.", description_fr="Le jouet doit coûter 35 $ CA ou moins. Tu peux demander à ton adulte, mais tu ne peux pas l'acheter.", required=True, source_refs=[TOY_REFS["policy"], TOY_REFS["results"]], dependencies=["decision.product"], ui_component="trust_review"),
        ActionNode(id="action.send_parent_request", kind=NodeKind.ACTION, title="Ask your grown-up", title_fr="Demander à ton adulte", description="Show one toy to your grown-up on this device. This does not send or buy anything.", description_fr="Montre un jouet à ton adulte sur cet appareil. Cela n'envoie et n'achète rien.", required=True, source_refs=[TOY_REFS["request"]], dependencies=["validation.parent_policy"], risk=RiskLevel.MEDIUM, reversible=True, consequence="Your grown-up sees the toy and the rules on this device. Nothing is sent or bought.", consequence_fr="Ton adulte voit le jouet et les règles sur cet appareil. Rien n'est envoyé ni acheté.", data_disclosed=[], ui_component="submit", tags=["consequential", "supervised"]),
        ActionNode(id="action.purchase_item", kind=NodeKind.ACTION, title="Buy this toy", title_fr="Acheter ce jouet", description="Only a parent can buy the toy. This child view cannot.", description_fr="Seul un parent peut acheter le jouet. Cette vue pour enfant ne le peut pas.", required=False, source_refs=[TOY_REFS["request"]], dependencies=["action.send_parent_request"], risk=RiskLevel.BLOCKED, reversible=False, consequence="Buying it would charge the parent's payment method and share the shipping address.", consequence_fr="L'achat débiterait le mode de paiement du parent et transmettrait l'adresse de livraison.", data_disclosed=["payment information", "shipping address"], ui_component="blocked", tags=["blocked", "parent_only"]),
    ]
    edges = [ActionEdge(source=nodes[i].id, target=nodes[i+1].id, relation="leads_to") for i in range(len(nodes)-1)]
    return ActionGraph(id="ag.toy.supervised.v1", scenario_id="toy", goal=nodes[0].title, goal_fr=nodes[0].title_fr, source_site="ToyOrbit Market", source_url="/demo/toy", nodes=nodes, edges=edges, consequential_actions=["action.send_parent_request", "action.purchase_item"])


SCENARIO_META = {
    "transit": {"label": "Transit renewal", "label_fr": "Renouvellement transport", "url": "demo.local/transit/renew", "frame": "/demo/transit", "recommended": "clearstep"},
    "toy": {"label": "Toy request", "label_fr": "Demande de jouet", "url": "demo.local/toyorbit/space-toys", "frame": "/demo/toy", "recommended": "picturepath"},
}

FRICTION_DATA: dict[str, Any] = {
    "transit": {"sample_sessions": 86, "completion_before": 43, "completion_after": 88, "friction_points": [{"label": "The start date was wrong", "affected_pct": 58, "recommendation": "Use the date written in the letter."}, {"label": "The optional phone number looked required", "affected_pct": 41, "recommendation": "Clearly mark the phone number as optional."}, {"label": "It was not clear what Send would do", "affected_pct": 37, "recommendation": "Say what will be sent and what happens next."}]},
    "toy": {"sample_sessions": 74, "completion_before": 47, "completion_after": 91, "friction_points": [{"label": "People did not know why one result was an ad", "affected_pct": 52, "recommendation": "Show and say when a seller paid to show a result."}, {"label": "The CAD 35 limit was hard to apply", "affected_pct": 46, "recommendation": "Show only choices that fit the grown-up's CAD 35 limit."}, {"label": "The Buy button made it look like the child could buy the toy", "affected_pct": 40, "recommendation": "Let the child ask a grown-up. Do not show a Buy button."}]},
}

HUMAN_MODE_MANIFESTS: dict[str, Any] = {
    "transit": {"$schema": "https://humanmode.dev/schema/v0.1/human-mode.schema.json", "site": "MetroLink Services", "version": "0.1-demo", "tasks": [{"id": "renew_transit_discount", "goal": "Renew a reduced-fare transit card", "required_fields": ["card_number", "eligibility_basis", "eligibility_document", "eligibility_start_date"], "optional_fields": ["phone_number"], "consequential_actions": ["submit_application"], "estimated_steps": 5, "help_contact": "/accessible-support", "field_explanations": {"card_number": "10-digit number printed on the card.", "phone_number": "Optional; used only for clarification."}}], "privacy": {"aggregate_friction_only": True, "diagnosis_collection": False}},
    "toy": {"$schema": "https://humanmode.dev/schema/v0.1/human-mode.schema.json", "site": "ToyOrbit Market", "version": "0.1-demo", "tasks": [{"id": "supervised_toy_request", "goal": "Let a child choose a toy and ask a trusted grown-up", "required_fields": ["category", "selected_product"], "optional_fields": [], "consequential_actions": ["send_parent_request"], "blocked_actions": ["purchase_item"], "estimated_steps": 3, "help_contact": "/family-support", "field_explanations": {"sponsored": "The seller paid to show this result.", "request": "Shows one choice to the grown-up on the same device. It does not send or buy anything."}}], "authority": {"child": "request_only", "parent": "review_only_in_demo", "purchase": "blocked"}, "privacy": {"child_profile_sale": False, "diagnosis_collection": False}},
}


def get_graph(scenario_id: str) -> ActionGraph:
    if scenario_id == "transit":
        return transit_graph()
    if scenario_id == "toy":
        return toy_graph()
    raise KeyError(f"Unknown scenario: {scenario_id}")


def get_manifest(scenario_id: str) -> dict[str, Any]:
    if scenario_id not in HUMAN_MODE_MANIFESTS:
        raise KeyError(f"Unknown scenario: {scenario_id}")
    return deepcopy(HUMAN_MODE_MANIFESTS[scenario_id])
