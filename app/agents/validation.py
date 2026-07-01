from sqlalchemy.orm import Session
from app.models import OfferBank, NeedBank
from app.config import load_s3_config

class ConceptValidationAgent:
    def __init__(self):
        # Load configurations from S3 bucket via helper
        self.scoring_config = load_s3_config("scoring.yaml")
        self.guardrails_config = load_s3_config("guardrails.yaml")
        self.prompts_config = load_s3_config("prompts.yaml")["agents"]["concept_validation"]

    def run(self, db: Session, workspace_id: str, archetype: str, region: str, components: list, problem_statement: str) -> dict:
        print(f"[{self.__class__.__name__}] Validating concept for archetype={archetype}, components={components}...")
        guardrail_flags = []

        # ----------------------------------------------------
        # 1. Differentiation Scoring (from S3 scoring.yaml)
        # ----------------------------------------------------
        criteria_list = self.scoring_config["differentiation"]["criteria"]
        thresholds = self.scoring_config["differentiation"]["thresholds"]

        sub_scores = {}

        import json
        from app.llm import is_ollama_available, call_ollama
        
        if not is_ollama_available():
            raise RuntimeError("Ollama service is offline or unavailable. Concept validation requires a running local LLM.")

        prompt = f"""Evaluate this new agronomic concept and calculate differentiation scores.
        Concept Description: {problem_statement}
        Archetype: {archetype}
        Region: {region}
        Components: {components}
        
        You must output a JSON object with these EXACT keys:
        - "customer_value": float between 0.0 and 1.0 (How much value this creates for the grower)
        - "defensibility": float between 0.0 and 1.0 (How hard it is for competitors to copy)
        - "simplicity": float between 0.0 and 1.0 (How simple it is to deploy and scale)
        - "compliance": float between 0.0 and 1.0 (ESG, safety and regulatory compliance)
        - "scaling_potential": float between 0.0 and 1.0 (Cross-region reach potential)
        - "guardrail_reasons": list of strings (reasons for legal reviews or warning flags, if any. Return empty list if safe)
        
        Output ONLY valid JSON. No Markdown block, no explanation.
        """
        model = self.prompts_config.get("model_id")
        temp = float(self.prompts_config.get("temperature", 0.0))
        system = self.prompts_config.get("system_prompt", "You are a senior agronomic compliance and risk assessment director at Syngenta.")
        
        llm_response = call_ollama(
            prompt,
            system_prompt=system,
            json_format=True,
            model=model,
            temperature=temp
        )
        
        if not llm_response:
            raise RuntimeError("Ollama model failed to generate a response.")

        try:
            data = json.loads(llm_response)
            
            # Map scores from dynamic LLM response with fuzzy matching
            keys_to_map = ["customer_value", "defensibility", "simplicity", "compliance", "scaling_potential"]
            for k in keys_to_map:
                matched_key = None
                for key_in_data in data.keys():
                    if key_in_data.lower().strip() == k.lower():
                        matched_key = key_in_data
                        break
                if not matched_key:
                    for key_in_data in data.keys():
                        clean_k = k.lower().replace("_", "").replace(" ", "")
                        clean_data_k = key_in_data.lower().replace("_", "").replace(" ", "")
                        if clean_k in clean_data_k or clean_data_k in clean_k or "simpl" in clean_data_k:
                            matched_key = key_in_data
                            break
                if matched_key and isinstance(data[matched_key], (int, float)):
                    sub_scores[k] = round(float(data[matched_key]), 2)
                else:
                    sub_scores[k] = 0.50
            
            # Capture guardrail flags if generated
            if "guardrail_reasons" in data and isinstance(data["guardrail_reasons"], list):
                for reason in data["guardrail_reasons"]:
                    if reason:
                        guardrail_flags.append({
                            "id": "llm_regulatory_warning",
                            "reason": reason,
                            "target_role": "regulatory_lead"
                        })
        except Exception as e:
            raise RuntimeError(f"Failed to parse or map Ollama scores: {e}. Raw response: {llm_response}")

        # Calculate weighted average
        differentiation_score = 0.0
        for criterion in criteria_list:
            crit_id = criterion["id"]
            weight = criterion["weight"]
            differentiation_score += sub_scores[crit_id] * weight

        differentiation_score = round(differentiation_score, 2)

        # ----------------------------------------------------
        # 2. Kill Filter Check (from S3 scoring.yaml)
        # ----------------------------------------------------
        kill_triggered = False
        kill_reasons = []

        # Rule A: No matching validated need (simulated check)
        if not problem_statement or "No active customer needs" in problem_statement:
            kill_triggered = True
            kill_reasons.append("no_validated_need")

        # Rule B: Score below baseline threshold
        if differentiation_score < thresholds["kill_below"]:
            kill_triggered = True
            kill_reasons.append("differentiation_below_threshold")

        # ----------------------------------------------------
        # 3. Duplicate Search via SQL Query
        # ----------------------------------------------------
        # Query all live offers in same region to compute similarity
        live_offers = (
            db.query(OfferBank)
            .filter(
                OfferBank.region == region,
                OfferBank.lifecycle_state == "live"
            )
            .all()
        )

        top_duplicates = []
        max_duplicate_score = 0.0

        for offer in live_offers:
            # Simple Jaccard similarity: Intersection / Union of component codes
            set_c = set(components)
            set_o = set(offer.component_codes)
            intersection = len(set_c.intersection(set_o))
            union = len(set_c.union(set_o))
            similarity = float(intersection) / float(union) if union > 0 else 0.0

            if similarity > 0.3:  # Only capture significant duplicates
                top_duplicates.append({
                    "offer_id": str(offer.offer_id),
                    "name": offer.name,
                    "similarity": round(similarity, 2)
                })
                if similarity > max_duplicate_score:
                    max_duplicate_score = similarity

        top_duplicates = sorted(top_duplicates, key=lambda x: x["similarity"], reverse=True)[:3]
        max_duplicate_score = round(max_duplicate_score, 2)

        # ----------------------------------------------------
        # 4. Guardrails Assessment (from S3 guardrails.yaml)
        # ----------------------------------------------------
        # guardrail_flags is already defined and populated by LLM if available
        
        # Check Rule 1: Legal review required (region is Continental/EU & component contains f)
        if region in ["Continental", "EU"] and "f" in components:
            guardrail_flags.append({
                "id": "legal_review_required",
                "reason": "Concept contains sustainability component 'f' in the European region.",
                "target_role": "legal_reviewer"
            })

        # Check Rule 2: Regional lead review (duplicate similarity >= 85%)
        if max_duplicate_score >= 0.85:
            guardrail_flags.append({
                "id": "regional_lead_review",
                "reason": f"High semantic similarity match ({int(max_duplicate_score * 100)}%) against existing offers.",
                "target_role": "regional_lead"
            })

        # ----------------------------------------------------
        # 5. Final Decision Routing
        # ----------------------------------------------------
        if kill_triggered:
            decision = "kill"
        elif guardrail_flags:
            decision = "escalate"
        elif thresholds["borderline_low"] <= differentiation_score <= thresholds["borderline_high"]:
            decision = "borderline"
        elif differentiation_score > thresholds["borderline_high"]:
            decision = "pass"
        else:
            decision = "reject"

        print(f"[{self.__class__.__name__}] Validation decision: {decision.upper()} (Score: {differentiation_score})")

        llm_source = "Ollama (Llama 3)"

        return {
            "differentiation_score": differentiation_score,
            "sub_scores": sub_scores,
            "kill_filter": {
                "triggered": kill_triggered,
                "criteria": kill_reasons
            },
            "duplicate_score": max_duplicate_score,
            "top_duplicates": top_duplicates,
            "guardrail_flags": guardrail_flags,
            "decision": decision,
            "evaluator_source": llm_source
        }
