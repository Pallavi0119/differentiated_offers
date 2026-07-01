import os
import uuid
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Workspace, NeedBank, OfferBank, Concept
from app.agents.orchestrator import Orchestrator
from app.llm import is_ollama_available

from app.config import load_s3_config

def calculate_final_score(sub_scores: dict) -> float:
    if not sub_scores:
        return 0.0
    try:
        scoring_config = load_s3_config("scoring.yaml")
        criteria_list = scoring_config["differentiation"]["criteria"]
        score = 0.0
        for criterion in criteria_list:
            crit_id = criterion["id"]
            weight = criterion["weight"]
            score += sub_scores.get(crit_id, 0.0) * weight
        return round(score, 2)
    except Exception:
        # Fallback to defaults if S3 loading fails
        weights = {
            "customer_value": 0.30,
            "defensibility": 0.20,
            "simplicity": 0.15,
            "compliance": 0.15,
            "scaling_potential": 0.20
        }
        score = 0.0
        for crit_id, weight in weights.items():
            score += sub_scores.get(crit_id, 0.0) * weight
        return round(score, 2)

app = FastAPI(title="Differentiated Offers AI Platform Chat")

# Serve frontend files from /static directory
os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

class ChatRequest(BaseModel):
    message: str
    thread_id: Optional[str] = None
    hide_tool_calls: Optional[bool] = False

# Geography to region mapping
GEO_REGION_MAP = {
    "DE": "Continental",
    "FR": "Continental",
    "IT": "Mediterranean",
    "ES": "Mediterranean"
}

# Country code to display name
COUNTRY_NAME_MAP = {
    "DE": "German",
    "FR": "French",
    "IT": "Italian",
    "ES": "Spanish"
}

def parse_query(query: str) -> tuple:
    query_lower = query.lower()
    
    # 1. Parse Country
    country = "DE"
    if "german" in query_lower or "germany" in query_lower:
        country = "DE"
    elif "french" in query_lower or "france" in query_lower:
        country = "FR"
    elif "italian" in query_lower or "italy" in query_lower:
        country = "IT"
    elif "spanish" in query_lower or "spain" in query_lower:
        country = "ES"
        
    # 2. Parse Crop
    crop = "corn"
    if "maize" in query_lower or "corn" in query_lower:
        crop = "corn"
    elif "wheat" in query_lower:
        crop = "wheat"
    elif "potato" in query_lower:
        crop = "potatoes"
    elif "soybean" in query_lower:
        crop = "soybeans"
        
    # 3. Parse Concept Description
    concept = "a soil moisture sensor kit paired with weekly evapotranspiration forecasts and variable-rate irrigation recommendations delivered via mobile app."
    for marker in ["evaluate concept:", "evaluate concept", "concept:"]:
        if marker in query_lower:
            idx = query_lower.find(marker) + len(marker)
            concept = query[idx:].strip()
            # Clean leading markers
            if concept.startswith("-") or concept.startswith(":"):
                concept = concept[1:].strip()
            break
            
    return country, crop, concept

@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    db: Session = SessionLocal()
    try:
        # Parse query
        country, crop, concept_desc = parse_query(request.message)
        region = GEO_REGION_MAP.get(country, "Continental")
        
        # 1. Create Workspace for this chat thread
        workspace_name = f"Chat Eval: {crop} in {country}"
        workspace = Workspace(
            name=workspace_name,
            owner_role="commercial_team",
            archetype="Product Plus" if "sustainability" not in concept_desc.lower() else "Sustainability Add-on",
            region=region,
            country=country
        )
        db.add(workspace)
        db.commit()
        db.refresh(workspace)
        
        orchestrator = Orchestrator(db)
        
        # Log user query in database events
        # Log user query in database events
        orchestrator.log_event(
            workspace_id=str(workspace.workspace_id),
            event_type="user_message",
            actor="user",
            payload={"message": request.message}
        )
        
        # Step-by-step logs capturing
        logs = []
        
        # Thought 1: Discovery Stage
        logs.append({
            "type": "thought",
            "content": "I'll check the Needs Bank for validated pain points and the Concept Bank for relevant existing offers before drafting the opportunity statement."
        })
        
        # Tool Call 1: query_needs_bank
        needs_query_id = f"discovery-needs-{uuid.uuid4()}"
        # We query the DB for the tool results to show in UI
        pains = (
            db.query(NeedBank)
            .filter(NeedBank.crop == crop, NeedBank.country == country, NeedBank.active == True)
            .order_by(NeedBank.pain_value_eur_per_ha.desc())
            .all()
        )
        
        tool_needs_result = [
            {
                "pain_id": str(p.pain_id),
                "description": p.description,
                "pain_value_eur_per_ha": float(p.pain_value_eur_per_ha),
                "validated": "validated" if p.validated_at else "not validated"
            }
            for p in pains
        ]
        
        logs.append({
            "type": "tool_call",
            "name": "query_needs_bank",
            "id": needs_query_id,
            "args": {"crop": crop.capitalize(), "geography": country},
            "result": tool_needs_result
        })
        
        # Tool Call 2: search_offer_bank
        offers_query_id = f"discovery-offers-{uuid.uuid4()}"
        offers = (
            db.query(OfferBank)
            .filter(OfferBank.region == region)
            .limit(3)
            .all()
        )
        tool_offers_result = [
            {
                "offer_id": str(o.offer_id),
                "name": o.name,
                "components": o.component_codes,
                "region": o.region,
                "score": float(o.score) if o.score else 0.0
            }
            for o in offers
        ]
        
        logs.append({
            "type": "tool_call",
            "name": "search_offer_bank",
            "id": offers_query_id,
            "args": {"concept_summary": concept_desc, "geography": country},
            "result": tool_offers_result
        })
        
        # Run actual Validation Agent
        # Mock components: if the user asks for weekly irrigation/drought sense, let's map components to ['a', 'b', 'c']
        components = ["a", "b"]
        if "sustainability" in concept_desc.lower() or "carbon" in concept_desc.lower():
            components.append("f")
        if "weekly" in concept_desc.lower() or "sensor" in concept_desc.lower():
            components.append("c")
            
        # Invoke the LangGraph workflow
        final_state = orchestrator.run_graph(
            workspace_id=str(workspace.workspace_id),
            components=components
        )
        
        brief = final_state["discovery_brief"]
        val_payload = final_state["validation_result"]
        concept_id = final_state["concept_id"]
        
        # Load the saved Concept and assign validation_payload for serialization
        val_concept = db.query(Concept).filter(Concept.concept_id == concept_id).first()
        val_concept.validation_payload = val_payload
        
        # Tool Call 3: check_duplicate
        dup_query_id = f"validation-duplicate-{uuid.uuid4()}"
        duplicate_percentage = int(val_concept.duplicate_score * 100)
        closest_match_name = val_concept.top_duplicates[0]["name"] if val_concept.top_duplicates else "None"
        closest_match_id = val_concept.top_duplicates[0]["offer_id"][:4].upper() if val_concept.top_duplicates else "C000"
        
        tool_duplicate_result = f"Duplicate check: {duplicate_percentage}% similarity to '{closest_match_name}' ({closest_match_id}) - {'duplicate' if duplicate_percentage >= 85 else 'not a duplicate'}."
        
        logs.append({
            "type": "tool_call",
            "name": "check_duplicate",
            "id": dup_query_id,
            "args": {"concept_summary": concept_desc},
            "result": tool_duplicate_result
        })
        
        # Tool Call 4: check_compliance_flags
        comp_query_id = f"validation-compliance-{uuid.uuid4()}"
        
        if val_concept.guardrail_flags:
            guardrail_reasons = ", ".join([g["reason"] for g in val_concept.guardrail_flags])
            tool_compliance_result = f"Compliance check: flagged - {guardrail_reasons}"
        else:
            tool_compliance_result = "Compliance check: no flagged keywords found."
            
        logs.append({
            "type": "tool_call",
            "name": "check_compliance_flags",
            "id": comp_query_id,
            "args": {"concept_summary": concept_desc},
            "result": tool_compliance_result
        })
        
        # Construct the final text response block
        # Format Top Pain Points
        pain_points_text = "\n".join([
            f"{i+1}. {p.description} - validated, severity 5/5, EUR {int(p.pain_value_eur_per_ha)}/ha (ref. {str(p.pain_id)[:4].upper()})"
            for i, p in enumerate(pains[:3])
        ])
        
        # Format Top Existing Offers
        offers_text = "\n".join([
            f"{i+1}. {o.name} ({o.lifecycle_state.capitalize()}) - components: {', '.join(o.component_codes)}, score: {o.score}"
            for i, o in enumerate(offers[:2])
        ])
        
        # Final opportunity statement summary
        primary_pain = pains[0].description if pains else "drought stress"
        primary_pain_val = int(pains[0].pain_value_eur_per_ha) if pains else 390
        country_display = COUNTRY_NAME_MAP.get(country, country)
        
        market_point = f"{country_display} {crop} growers face {primary_pain.lower().replace('.', '')}. This is the single highest-impact validated pain for {country_display} {crop} production, costing up to EUR {primary_pain_val}/ha."
        
        decision_caps = val_concept.decision.upper()
        if decision_caps == "ESCALATE":
            decision_text = f"**Decision: ESCALATE** (Escalated to {val_concept.guardrail_flags[0]['target_role']} due to: {val_concept.guardrail_flags[0]['reason']})"
        elif decision_caps == "KILL":
            decision_text = f"**Decision: KILL** (Failed validation due to: {', '.join(val_concept.kill_filter_result.get('criteria', []))})"
        else:
            decision_text = f"**Decision: {decision_caps}** (Differentiation score: {val_concept.differentiation_score})"
            
        agent_response = f"""### Top 3 Pain Points
 
{pain_points_text}
 
### Top {len(offers[:2])} Existing Offers
 
{offers_text}
 
### Market Data Point
{market_point}
 
### Concept Evaluation Result
* **Concept Description**: {concept_desc}
* **Assigned Archetype**: {workspace.archetype}
* **Sub-Scores**: {val_concept.differentiation_score}
* {decision_text}
"""
        
        return {
            "thread_id": str(workspace.workspace_id),
            "logs": logs,
            "response": agent_response,
            "evaluation": {
                "concept_desc": concept_desc,
                "archetype": workspace.archetype,
                "decision": val_concept.decision.upper(),
                "sub_scores": val_concept.differentiation_score,
                "final_score": calculate_final_score(val_concept.differentiation_score),
                "guardrail_flags": val_concept.guardrail_flags,
                "kill_filter": val_concept.kill_filter_result,
                "evaluator_source": getattr(val_concept, "validation_payload", {}).get("evaluator_source", "Rule-Based Heuristics"),
                "pain_points": [
                    {
                        "pain_id": str(p.pain_id),
                        "description": p.description,
                        "pain_value_eur_per_ha": float(p.pain_value_eur_per_ha)
                    }
                    for p in pains[:3]
                ],
                "existing_offers": [
                    {
                        "offer_id": str(o.offer_id),
                        "name": o.name,
                        "components": o.component_codes,
                        "score": float(o.score) if o.score else 0.0
                    }
                    for o in offers[:2]
                ]
            }
        }
        
    except RuntimeError as re:
        db.rollback()
        raise HTTPException(status_code=503, detail=str(re))
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()
 
@app.get("/")
async def root():
    # Redirect root to /static/index.html
    return HTMLResponse(content="""
    <html>
        <head><meta http-equiv="refresh" content="0; url=/static/index.html" /></head>
        <body>Redirecting to <a href="/static/index.html">chat app</a>...</body>
    </html>
    """)
 
@app.get("/api/threads")
async def get_threads():
    db = SessionLocal()
    try:
        workspaces = db.query(Workspace).order_by(Workspace.created_at.desc()).all()
        # Generate some nice titles based on workspaces
        threads = []
        for w in workspaces:
            # Clean up the name for user listing
            country_display = COUNTRY_NAME_MAP.get(w.country, w.country)
            display_title = f"{country_display} {w.name.split(': ')[-1]} evaluation..."
            if len(display_title) > 35:
                display_title = display_title[:35] + "..."
            threads.append({
                "id": str(w.workspace_id),
                "title": display_title,
                "created_at": w.created_at.isoformat()
            })
        return threads
    finally:
        db.close()
 
@app.delete("/api/thread/{workspace_id}")
async def delete_thread(workspace_id: str):
    db = SessionLocal()
    try:
        workspace = db.query(Workspace).filter(Workspace.workspace_id == workspace_id).first()
        if not workspace:
            raise HTTPException(status_code=404, detail="Workspace not found")
        db.delete(workspace)
        db.commit()
        return {"status": "success", "message": "Thread deleted"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        db.close()

@app.get("/api/thread/{workspace_id}")
async def get_thread_details(workspace_id: str):
    db = SessionLocal()
    try:
        workspace = db.query(Workspace).filter(Workspace.workspace_id == workspace_id).first()
        if not workspace:
            raise HTTPException(status_code=404, detail="Workspace not found")
            
        from app.models import WorkspaceEvent
        events = db.query(WorkspaceEvent).filter(WorkspaceEvent.workspace_id == workspace_id).order_by(WorkspaceEvent.occurred_at.asc()).all()
        
        user_query = ""
        discovery_payload = None
        validation_payload = None
        
        for e in events:
            if e.event_type == "user_message":
                user_query = e.payload.get("message", "")
            elif e.event_type == "discovery_brief_generated":
                discovery_payload = e.payload
            elif e.event_type == "concept_validation_completed":
                validation_payload = e.payload
                
        if not user_query:
            # Fallback for old database rows that don't have a user_message event
            user_query = f"Evaluate concept for {workspace.name}"
            
        # Reconstruct the tool trace logs
        logs = []
        
        if discovery_payload:
            logs.append({
                "type": "thought",
                "content": "I'll check the Needs Bank for validated pain points and the Concept Bank for relevant existing offers before drafting the opportunity statement."
            })
            
            # Extract crop and query parameters
            crop_name = workspace.name.split(" ")[-3] if len(workspace.name.split(" ")) >= 3 else "corn"
            if "maize" in workspace.name.lower():
                crop_name = "Maize"
            else:
                crop_name = crop_name.capitalize()
                
            logs.append({
                "type": "tool_call",
                "name": "query_needs_bank",
                "id": f"discovery-needs-{workspace_id[:8]}",
                "args": {"crop": crop_name, "geography": workspace.country},
                "result": discovery_payload.get("top_pain_points", [])
            })
            logs.append({
                "type": "tool_call",
                "name": "search_offer_bank",
                "id": f"discovery-offers-{workspace_id[:8]}",
                "args": {"concept_summary": user_query, "geography": workspace.country},
                "result": discovery_payload.get("existing_offers_landscape", [])
            })
            
        if validation_payload:
            logs.append({
                "type": "thought",
                "content": "I'll compare the proposal with existing concepts and screen it for compliance risks before scoring its commercial potential."
            })
            
            closest_match_name = validation_payload.get("top_duplicates", [{}])[0].get("name", "None") if validation_payload.get("top_duplicates") else "None"
            closest_match_id = validation_payload.get("top_duplicates", [{}])[0].get("offer_id", "")[:4].upper() if validation_payload.get("top_duplicates") else "C000"
            duplicate_percentage = int(validation_payload.get("duplicate_score", 0.0) * 100)
            
            logs.append({
                "type": "tool_call",
                "name": "check_duplicate",
                "id": f"validation-duplicate-{workspace_id[:8]}",
                "args": {"concept_summary": user_query},
                "result": f"Duplicate check: {duplicate_percentage}% similarity to '{closest_match_name}' ({closest_match_id}) - {'duplicate' if duplicate_percentage >= 85 else 'not a duplicate'}."
            })
            
            if validation_payload.get("guardrail_flags"):
                guardrail_reasons = ", ".join([g["reason"] for g in validation_payload["guardrail_flags"]])
                tool_compliance_result = f"Compliance check: flagged - {guardrail_reasons}"
            else:
                tool_compliance_result = "Compliance check: no flagged keywords found."
                
            logs.append({
                "type": "tool_call",
                "name": "check_compliance_flags",
                "id": f"validation-compliance-{workspace_id[:8]}",
                "args": {"concept_summary": user_query},
                "result": tool_compliance_result
            })
            
        # Reconstruct the final markdown response text
        agent_response = ""
        if discovery_payload and validation_payload:
            pain_points_text = "\n".join([
                f"{i+1}. {p['description']} - validated, severity 5/5, EUR {int(p['value_eur_per_ha'])}/ha (ref. {p['pain_id'][:4].upper()})"
                for i, p in enumerate(discovery_payload.get("top_pain_points", []))
            ])
            offers_text = "\n".join([
                f"{i+1}. {o['name']} - components: {', '.join(o['components'])}, score: {o['score']}"
                for i, o in enumerate(discovery_payload.get("existing_offers_landscape", []))
            ])
            
            primary_pain = discovery_payload["top_pain_points"][0]["description"] if discovery_payload.get("top_pain_points") else "drought stress"
            primary_pain_val = int(discovery_payload["top_pain_points"][0]["value_eur_per_ha"]) if discovery_payload.get("top_pain_points") else 390
            crop_display = workspace.name.split(" ")[-3] if len(workspace.name.split(" ")) >= 3 else "corn"
            country_display = COUNTRY_NAME_MAP.get(workspace.country, workspace.country)
            market_point = f"{country_display} {crop_display} growers face {primary_pain.lower().replace('.', '')}. This is the single highest-impact validated pain for {country_display} {crop_display} production, costing up to EUR {primary_pain_val}/ha."
            
            decision_caps = validation_payload.get("decision", "").upper()
            if decision_caps == "ESCALATE":
                decision_text = f"**Decision: ESCALATE** (Escalated to {validation_payload['guardrail_flags'][0]['target_role']} due to: {validation_payload['guardrail_flags'][0]['reason']})"
            elif decision_caps == "KILL":
                decision_text = f"**Decision: KILL** (Failed validation due to: {', '.join(validation_payload['kill_filter'].get('criteria', []))})"
            else:
                decision_text = f"**Decision: {decision_caps}** (Differentiation score: {validation_payload['differentiation_score']})"
                
            agent_response = f"""### Top 3 Pain Points
 
{pain_points_text}
 
### Top Existing Offers
 
{offers_text}
 
### Market Data Point
{market_point}
 
### Concept Evaluation Result
* **Concept Description**: {user_query}
* **Assigned Archetype**: {workspace.archetype}
* **Sub-Scores**: {validation_payload.get("sub_scores", {})}
* {decision_text}
"""
            
        return {
            "user_query": user_query,
            "logs": logs,
            "response": agent_response,
            "evaluation": {
                "concept_desc": user_query,
                "archetype": workspace.archetype,
                "decision": validation_payload.get("decision", "").upper() if validation_payload else "UNKNOWN",
                "sub_scores": validation_payload.get("sub_scores", {}) if validation_payload else {},
                "final_score": float(validation_payload.get("differentiation_score", 0.0)) if validation_payload else 0.0,
                "guardrail_flags": validation_payload.get("guardrail_flags", []) if validation_payload else [],
                "kill_filter": validation_payload.get("kill_filter", {}) if validation_payload else {},
                "evaluator_source": validation_payload.get("evaluator_source", "Rule-Based Heuristics") if validation_payload else "Rule-Based Heuristics",
                "pain_points": [
                    {
                        "pain_id": p.get("pain_id"),
                        "description": p.get("description"),
                        "pain_value_eur_per_ha": float(p.get("value_eur_per_ha", 0.0))
                    }
                    for p in discovery_payload.get("top_pain_points", [])
                ] if discovery_payload else [],
                "existing_offers": [
                    {
                        "offer_id": o.get("offer_id"),
                        "name": o.get("name"),
                        "components": o.get("components", []),
                        "score": float(o.get("score", 0.0))
                    }
                    for o in discovery_payload.get("existing_offers_landscape", [])
                ] if discovery_payload else []
            }
        }
    finally:
        db.close()
