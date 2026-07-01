import os
import sys
from sqlalchemy.orm import Session
from app.database import SessionLocal, engine, Base
from app.models import Workspace, NeedBank, OfferBank, Concept, WorkspaceEvent
from app.agents.orchestrator import Orchestrator
import json

def format_json(data):
    return json.dumps(data, indent=2, default=str)

def main():
    print("=" * 60)
    print("        DIFFERENTIATED OFFERS AI AGENT RUNNER")
    print("=" * 60)
    
    # 1. Establish Database Session
    db: Session = SessionLocal()
    try:
        # Check database connection and verify seed data
        needs_count = db.query(NeedBank).count()
        offers_count = db.query(OfferBank).count()
        print(f"[Init] Connected to database successfully.")
        print(f"[Init] Needs Bank contains {needs_count} seeded pain points.")
        print(f"[Init] Offer Bank contains {offers_count} seeded live offers.")
        
        if needs_count == 0 or offers_count == 0:
            print("[Warning] Seed data is missing! Please run Docker compose to initialize database.")
            sys.exit(1)

        # Instantiate Orchestrator
        orchestrator = Orchestrator(db)

        # ----------------------------------------------------------------------
        # SCENARIO 1: Standard Flow (Corn in France - Passes Validation)
        # ----------------------------------------------------------------------
        print("\n" + "=" * 50)
        print("SCENARIO 1: Standard Flow (Passes Validation)")
        print("=" * 50)

        # Create Workspace
        ws1 = Workspace(
            name="Foliar BioStim + Spray Assist for corn FR",
            owner_role="commercial_team",
            archetype="Product Plus",
            region="Continental",
            country="FR"
        )
        db.add(ws1)
        db.commit()
        print(f"[Setup] Workspace 1 created: ID={ws1.workspace_id}")

        # Run evaluation via LangGraph
        # Let's submit a concept with components ['a', 'b'] (Foundation + Precision Advisor)
        final_state1 = orchestrator.run_graph(str(ws1.workspace_id), components=["a", "b"])
        brief1 = final_state1["discovery_brief"]
        concept1 = db.query(Concept).filter(Concept.concept_id == final_state1["concept_id"]).first()
        concept1.validation_payload = final_state1["validation_result"]

        print("\n--- STAGE 1 BRIEF OUTPUT ---")
        print(f"Top Pain Points Found:\n{format_json(brief1['top_pain_points'])}")
        print(f"Existing Offers Found:\n{format_json(brief1['existing_offers_landscape'])}")
        print(f"Problem Statement:\n{brief1['problem_statement']}")

        print("\n--- STAGE 2 VALIDATION OUTPUT ---")
        print(f"Concept ID: {concept1.concept_id}")
        print(f"Differentiation Score: {concept1.differentiation_score}")
        print(f"Duplicate Score Match: {concept1.duplicate_score}")
        print(f"Decision: {concept1.decision.upper()}")
        print(f"Guardrail Flags: {concept1.guardrail_flags}")


        # ----------------------------------------------------------------------
        # SCENARIO 2: Guardrail Escalation (Sustainability Component 'f' in EU)
        # ----------------------------------------------------------------------
        print("\n" + "=" * 50)
        print("SCENARIO 2: Legal Guardrail Triggered (f-component)")
        print("=" * 50)

        # Create Workspace in Continental/EU with Sustainability archetype
        ws2 = Workspace(
            name="Soil Carbon Sequestration Initiative for potatoes IT",
            owner_role="commercial_team",
            archetype="Sustainability Add-on",
            region="Continental",
            country="IT"
        )
        db.add(ws2)
        db.commit()
        print(f"[Setup] Workspace 2 created: ID={ws2.workspace_id}")

        # Run evaluation via LangGraph with components ['a', 'f'] ('f' = Sustainability)
        # This should trigger "legal_review_required" guardrail
        final_state2 = orchestrator.run_graph(str(ws2.workspace_id), components=["a", "f"])
        brief2 = final_state2["discovery_brief"]
        concept2 = db.query(Concept).filter(Concept.concept_id == final_state2["concept_id"]).first()
        concept2.validation_payload = final_state2["validation_result"]

        print("\n--- STAGE 2 VALIDATION OUTPUT ---")
        print(f"Concept ID: {concept2.concept_id}")
        print(f"Differentiation Score: {concept2.differentiation_score}")
        print(f"Decision: {concept2.decision.upper()} (Escalated to legal)")
        print(f"Guardrail Flags: {format_json(concept2.guardrail_flags)}")


        # ----------------------------------------------------------------------
        # SCENARIO 3: Kill Filter Flow (No Validated Need Found)
        # ----------------------------------------------------------------------
        print("\n" + "=" * 50)
        print("SCENARIO 3: Kill Filter Triggered (No matching needs)")
        print("=" * 50)

        # Create Workspace for Soybeans in Spain (no seeded pain points for this combo)
        ws3 = Workspace(
            name="Soybeans optimization Spain",
            owner_role="commercial_team",
            archetype="Product Plus",
            region="Mediterranean",
            country="ES"
        )
        db.add(ws3)
        db.commit()
        print(f"[Setup] Workspace 3 created: ID={ws3.workspace_id}")

        # Run evaluation via LangGraph
        final_state3 = orchestrator.run_graph(str(ws3.workspace_id), components=["a", "b"])
        brief3 = final_state3["discovery_brief"]
        concept3 = db.query(Concept).filter(Concept.concept_id == final_state3["concept_id"]).first()
        concept3.validation_payload = final_state3["validation_result"]

        print("\n--- STAGE 2 VALIDATION OUTPUT ---")
        print(f"Concept ID: {concept3.concept_id}")
        print(f"Decision: {concept3.decision.upper()}")
        print(f"Kill Filter Details: {format_json(concept3.kill_filter_result)}")

        print("\n" + "=" * 60)
        print("                  ALL RUNS COMPLETED")
        print("=" * 60)

    except Exception as e:
        print(f"\n[Error] Execution failed: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    main()
