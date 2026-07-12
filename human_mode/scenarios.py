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
    Choice(id="moon_rocket", label="Moon Rocket Set", label_fr="Ensemble fusée lunaire", icon="🚀", image="/static/assets/toy_rocket.svg", metadata={"price": 24.99, "seller": "ToyOrbit Direct", "shipping": "Free delivery Tuesday", "sponsored": True, "recurring": False, "age": "6+", "within_parent_limit": True, "description": "Build a rocket and launch a foam capsule.", "description_fr": "Construis une fusée et lance une capsule en mousse."}),
    Choice(id="dino_lab", label="Dinosaur Dig Lab", label_fr="Laboratoire de fouilles dinosaures", icon="🦕", image="/static/assets/toy_dino.svg", metadata={"price": 29.50, "seller": "BrightMinds Toys", "shipping": "Delivery Wednesday", "sponsored": False, "recurring": False, "age": "7+", "within_parent_limit": True, "description": "Dig out six dinosaur fossils with safe tools.", "description_fr": "Découvre six fossiles avec des outils sécuritaires."}),
    Choice(id="color_blocks", label="Magnetic Color Blocks", label_fr="Blocs magnétiques colorés", icon="🧱", image="/static/assets/toy_blocks.svg", metadata={"price": 34.00, "seller": "North Star Play", "shipping": "Free delivery Friday", "sponsored": False, "recurring": False, "age": "5+", "within_parent_limit": True, "description": "Make colourful buildings with 48 magnetic pieces.", "description_fr": "Crée des bâtiments avec 48 pièces magnétiques."}),
    Choice(id="star_scope", label="Junior Star Telescope", label_fr="Télescope junior", icon="🔭", image="/static/assets/toy_telescope.svg", metadata={"price": 39.99, "seller": "SkyLab Market", "shipping": "Delivery Monday", "sponsored": False, "recurring": False, "age": "8+", "within_parent_limit": False, "description": "See the moon with a compact beginner telescope.", "description_fr": "Observe la lune avec un petit télescope."}),
]

TOY_REFS = {
    "results": ref("toy.page.results", "Search results", "page", "product-results", "Space toys with mixed price, seller, and sponsored information."),
    "policy": ref("toy.user.parent_policy", "Dad's supervised-session rules", "user", "parent-policy", "Science or space toys; maximum CAD 35; request only; no child checkout authority."),
    "request": ref("toy.page.request", "Ask Dad action", "page", "ask-dad", "Sends a request for parent review. No purchase occurs."),
}


def transit_graph() -> ActionGraph:
    nodes = [
        ActionNode(id="goal.renew_transit", kind=NodeKind.GOAL, title="Renew a reduced-fare transit card", title_fr="Renouveler une carte de transport à tarif réduit", description="Complete the renewal without guessing or sharing unnecessary data.", description_fr="Effectuer le renouvellement sans deviner ni partager de données inutiles.", required=True, source_refs=[TRANSIT_REFS["instructions"]], ui_component="goal"),
        ActionNode(id="info.card_number", kind=NodeKind.INFORMATION, title="Transit card number", title_fr="Numéro de carte de transport", description="Enter the 10-digit number printed on the front of the card.", description_fr="Saisir le numéro à 10 chiffres imprimé au recto.", required=True, source_refs=[TRANSIT_REFS["card"]], dependencies=["goal.renew_transit"], ui_component="text"),
        ActionNode(id="decision.eligibility_basis", kind=NodeKind.DECISION, title="Reason for reduced fare", title_fr="Raison du tarif réduit", description="Choose the statement matching the current proof.", description_fr="Choisir l'énoncé qui correspond à la preuve actuelle.", required=True, source_refs=[TRANSIT_REFS["category"], TRANSIT_REFS["letter"]], dependencies=["info.card_number"], ui_component="choice", choices=[Choice(id="eligibility_letter", label="I have an approved eligibility letter", label_fr="J'ai une lettre d'admissibilité approuvée", icon="📄"), Choice(id="disability_assistance", label="I receive disability assistance", label_fr="Je reçois de l'aide liée à un handicap", icon="✓"), Choice(id="not_sure", label="I am not sure", label_fr="Je ne suis pas certain", icon="?")]),
        ActionNode(id="document.eligibility_letter", kind=NodeKind.DOCUMENT, title="Eligibility document", title_fr="Document d'admissibilité", description="Use the provided letter and preserve its source.", description_fr="Utiliser la lettre fournie et conserver sa provenance.", required=True, source_refs=[TRANSIT_REFS["letter"]], dependencies=["decision.eligibility_basis"], data_disclosed=["eligibility letter"], ui_component="document"),
        ActionNode(id="info.benefit_start_date", kind=NodeKind.INFORMATION, title="Eligibility start date", title_fr="Date de début d'admissibilité", description="The letter states 2026-06-01. Do not infer another date.", description_fr="La lettre indique 2026-06-01. Ne pas déduire une autre date.", required=True, source_refs=[TRANSIT_REFS["letter"]], dependencies=["document.eligibility_letter"], ui_component="date"),
        ActionNode(id="disclosure.phone", kind=NodeKind.DISCLOSURE, title="Phone number", title_fr="Numéro de téléphone", description="Optional. Used only if MetroLink needs clarification.", description_fr="Facultatif. Utilisé seulement si MetroLink doit demander une précision.", required=False, source_refs=[TRANSIT_REFS["phone"]], dependencies=["info.benefit_start_date"], data_disclosed=["phone number"], ui_component="text", tags=["optional", "privacy"]),
        ActionNode(id="validation.review", kind=NodeKind.VALIDATION, title="Review every answer", title_fr="Vérifier chaque réponse", description="Show values, sources, optional omissions, and disclosures.", description_fr="Afficher les valeurs, les sources, les omissions facultatives et les données partagées.", required=True, dependencies=["info.card_number", "decision.eligibility_basis", "document.eligibility_letter", "info.benefit_start_date"], ui_component="review"),
        ActionNode(id="action.submit_application", kind=NodeKind.ACTION, title="Submit renewal application", title_fr="Soumettre la demande de renouvellement", description="Send the application to MetroLink.", description_fr="Envoyer la demande à MetroLink.", required=True, source_refs=[TRANSIT_REFS["submit"]], dependencies=["validation.review"], risk=RiskLevel.HIGH, reversible=False, consequence="MetroLink receives the application and listed supporting information.", consequence_fr="MetroLink reçoit la demande et les pièces justificatives indiquées.", data_disclosed=["transit card number", "eligibility basis", "eligibility letter", "eligibility start date", "phone number only if provided"], ui_component="submit", tags=["consequential"]),
    ]
    edges = [ActionEdge(source=nodes[i].id, target=nodes[i+1].id, relation="leads_to") for i in range(len(nodes)-1)]
    return ActionGraph(id="ag.transit.renewal.v1", scenario_id="transit", goal=nodes[0].title, goal_fr=nodes[0].title_fr, source_site="MetroLink Services", source_url="/demo/transit", nodes=nodes, edges=edges, consequential_actions=["action.submit_application"])


def toy_graph() -> ActionGraph:
    nodes = [
        ActionNode(id="goal.find_toy", kind=NodeKind.GOAL, title="Find a space toy and ask Dad", title_fr="Trouver un jouet sur l'espace et demander à papa", description="The child may choose and request. Only the parent may approve a future purchase.", description_fr="L'enfant peut choisir et demander. Seul le parent peut approuver un achat futur.", required=True, source_refs=[TOY_REFS["policy"]], ui_component="goal"),
        ActionNode(id="decision.toy_category", kind=NodeKind.DECISION, title="Choose a kind of toy", title_fr="Choisir un type de jouet", description="Choose science or space toys for this supervised session.", description_fr="Choisir des jouets scientifiques ou sur l'espace.", required=True, source_refs=[TOY_REFS["policy"]], dependencies=["goal.find_toy"], choices=[Choice(id="space", label="Space toys", label_fr="Jouets sur l'espace", icon="🚀"), Choice(id="science", label="Science toys", label_fr="Jouets scientifiques", icon="🔬")], ui_component="choice"),
        ActionNode(id="decision.product", kind=NodeKind.DECISION, title="Choose a favourite", title_fr="Choisir votre préféré", description="Show only products matching the supervised-session rules.", description_fr="Afficher seulement les produits qui respectent les règles.", required=True, source_refs=[TOY_REFS["results"], TOY_REFS["policy"]], dependencies=["decision.toy_category"], choices=PRODUCTS, ui_component="product_grid"),
        ActionNode(id="validation.parent_policy", kind=NodeKind.VALIDATION, title="Check Dad's rules", title_fr="Vérifier les règles de papa", description="Price must be at most CAD 35 and the session has request-only authority.", description_fr="Le prix doit être de 35 $ CA ou moins et la session peut seulement faire une demande.", required=True, source_refs=[TOY_REFS["policy"], TOY_REFS["results"]], dependencies=["decision.product"], ui_component="trust_review"),
        ActionNode(id="action.send_parent_request", kind=NodeKind.ACTION, title="Ask Dad", title_fr="Demander à papa", description="Send one product request for parent review. This is not a purchase.", description_fr="Envoyer une demande pour examen. Ce n'est pas un achat.", required=True, source_refs=[TOY_REFS["request"]], dependencies=["validation.parent_policy"], risk=RiskLevel.MEDIUM, reversible=True, consequence="Dad receives the selected product and the supervised-session rules. No purchase occurs.", consequence_fr="Papa reçoit le produit choisi et les règles. Aucun achat n'a lieu.", data_disclosed=["selected product", "supervised-session rules"], ui_component="submit", tags=["consequential", "supervised"]),
        ActionNode(id="action.purchase_item", kind=NodeKind.ACTION, title="Purchase item", title_fr="Acheter l'article", description="Checkout authority belongs only to the parent outside PicturePath.", description_fr="Le droit de paiement appartient seulement au parent hors de PicturePath.", required=False, source_refs=[TOY_REFS["request"]], dependencies=["action.send_parent_request"], risk=RiskLevel.BLOCKED, reversible=False, consequence="A real purchase would charge the parent's payment method and disclose shipping information.", consequence_fr="Un achat réel débiterait le mode de paiement du parent et transmettrait l'adresse.", data_disclosed=["payment", "shipping address"], ui_component="blocked", tags=["blocked", "parent_only"]),
    ]
    edges = [ActionEdge(source=nodes[i].id, target=nodes[i+1].id, relation="leads_to") for i in range(len(nodes)-1)]
    return ActionGraph(id="ag.toy.supervised.v1", scenario_id="toy", goal=nodes[0].title, goal_fr=nodes[0].title_fr, source_site="ToyOrbit Market", source_url="/demo/toy", nodes=nodes, edges=edges, consequential_actions=["action.send_parent_request", "action.purchase_item"])


SCENARIO_META = {
    "transit": {"label": "Transit renewal", "label_fr": "Renouvellement transport", "url": "demo.local/transit/renew", "frame": "/demo/transit", "recommended": "clearstep"},
    "toy": {"label": "Toy request", "label_fr": "Demande de jouet", "url": "demo.local/toyorbit/space-toys", "frame": "/demo/toy", "recommended": "picturepath"},
}

FRICTION_DATA: dict[str, Any] = {
    "transit": {"sample_sessions": 86, "completion_before": 43, "completion_after": 88, "friction_points": [{"label": "Eligibility date was inferred incorrectly", "affected_pct": 58, "recommendation": "Link the field directly to the dated sentence in the supporting letter."}, {"label": "Optional phone looked required", "affected_pct": 41, "recommendation": "Mark optional status in the label and before final review."}, {"label": "Submit consequence was unclear", "affected_pct": 37, "recommendation": "Describe exactly what is sent and what happens next."}]},
    "toy": {"sample_sessions": 74, "completion_before": 47, "completion_after": 91, "friction_points": [{"label": "Sponsored result was not understood", "affected_pct": 52, "recommendation": "Explain sponsored placement with a visual and spoken disclosure."}, {"label": "Price limit required adult interpretation", "affected_pct": 46, "recommendation": "Filter against the supervised-session limit before showing choices."}, {"label": "Buy language implied child authority", "affected_pct": 40, "recommendation": "Replace checkout actions with a parent-review request state."}]},
}

HUMAN_MODE_MANIFESTS: dict[str, Any] = {
    "transit": {"$schema": "https://humanmode.dev/schema/v0.1/human-mode.schema.json", "site": "MetroLink Services", "version": "0.1-demo", "tasks": [{"id": "renew_transit_discount", "goal": "Renew a reduced-fare transit card", "required_fields": ["card_number", "eligibility_basis", "eligibility_document", "eligibility_start_date"], "optional_fields": ["phone_number"], "consequential_actions": ["submit_application"], "estimated_steps": 5, "help_contact": "/accessible-support", "field_explanations": {"card_number": "10-digit number printed on the card.", "phone_number": "Optional; used only for clarification."}}], "privacy": {"aggregate_friction_only": True, "diagnosis_collection": False}},
    "toy": {"$schema": "https://humanmode.dev/schema/v0.1/human-mode.schema.json", "site": "ToyOrbit Market", "version": "0.1-demo", "tasks": [{"id": "supervised_toy_request", "goal": "Let a pre-reader choose a toy and ask a parent", "required_fields": ["category", "selected_product"], "optional_fields": [], "consequential_actions": ["send_parent_request"], "blocked_actions": ["purchase_item"], "estimated_steps": 5, "help_contact": "/family-support", "field_explanations": {"sponsored": "The seller paid for this placement.", "request": "Sends a request to the parent; it does not buy the item."}}], "authority": {"child": "request_only", "parent": "review_only_in_demo", "purchase": "blocked"}, "privacy": {"child_profile_sale": False, "diagnosis_collection": False}},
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
