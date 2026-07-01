from sqlalchemy.orm import Session
from app.models import NeedBank, OfferBank, Workspace
from app.config import load_s3_config

def get_crop_from_workspace(workspace: Workspace) -> str:
    name_lower = workspace.name.lower()
    if "corn" in name_lower or "maize" in name_lower:
        return "corn"
    elif "wheat" in name_lower:
        return "wheat"
    elif "potato" in name_lower:
        return "potatoes"
    elif "soybean" in name_lower:
        return "soybeans"
    return "corn"

class DiscoveryAgent:
    def __init__(self):
        # Load prompt configuration from S3 via helper
        self.config = load_s3_config("prompts.yaml")["agents"]["discovery"]

    def run(self, db: Session, workspace: Workspace) -> dict:
        crop = get_crop_from_workspace(workspace)
        print(f"[{self.__class__.__name__}] Querying database for crop={crop}, country={workspace.country}...")
        
        # 1. Fetch pain points from Needs Bank via SQL Query
        pains = (
            db.query(NeedBank)
            .filter(
                NeedBank.crop == crop,
                NeedBank.country == workspace.country,
                NeedBank.active == True
            )
            .order_by(NeedBank.pain_value_eur_per_ha.desc())
            .limit(3)
            .all()
        )
        
        # 2. Fetch existing offers from Offer Bank via SQL Query
        offers = (
            db.query(OfferBank)
            .filter(
                OfferBank.archetype_code == workspace.archetype,
                OfferBank.region == workspace.region
            )
            .limit(3)
            .all()
        )

        # 3. Format retrieved data for LLM context or Mock generation
        top_pains = [
            {
                "pain_id": str(p.pain_id),
                "description": p.description,
                "value_eur_per_ha": float(p.pain_value_eur_per_ha)
            }
            for p in pains
        ]

        existing_offers = [
            {
                "offer_id": str(o.offer_id),
                "name": o.name,
                "components": o.component_codes,
                "score": float(o.score) if o.score else 0.0
            }
            for o in offers
        ]

        print(f"[{self.__class__.__name__}] Found {len(top_pains)} matching pain points and {len(existing_offers)} existing offers.")

        # 4. Draft Problem Statement
        if not top_pains:
            problem_statement = f"No active customer needs found in Needs Bank matching crop '{crop}' and country '{workspace.country}'."
        else:
            primary_pain = top_pains[0]
            pain_ref = f"[{primary_pain['pain_id'][:8]}]"
            
            from app.llm import is_ollama_available, call_ollama
            
            if not is_ollama_available():
                raise RuntimeError("Ollama service is offline or unavailable. Concept discovery requires a running local LLM.")
                
            prompt = f"""You are an expert commercial agronomist evaluating market opportunities.
            Draft a single-paragraph problem statement for a commercial opportunity matching:
            Crop: {crop}
            Country: {workspace.country}
            Region: {workspace.region}
            
            Top Customer Pain Points from Database:
            {top_pains}
            
            Existing Competitors:
            {existing_offers}
            
            Synthesize this into a professional opportunity statement (maximum 3 sentences) describing the threat to growers and how existing offers leave value uncaptured. Make sure you include the primary pain ref: {pain_ref}.
            Do not include any JSON, preamble or metadata. Write ONLY the plain text opportunity statement.
            """
            
            model = self.config.get("model_id")
            temp = float(self.config.get("temperature", 0.2))
            system = self.config.get("system_prompt", "You are a professional, concise agronomic strategist at Syngenta.")
            
            llm_response = call_ollama(
                prompt,
                system_prompt=system,
                model=model,
                temperature=temp
            )
            
            if not llm_response:
                raise RuntimeError("Ollama model failed to generate a problem statement.")
                
            problem_statement = llm_response.strip()

        return {
            "top_pain_points": top_pains,
            "existing_offers_landscape": existing_offers,
            "problem_statement": problem_statement
        }
