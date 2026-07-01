from typing import TypedDict, List, Dict, Any
from sqlalchemy.orm import Session
from app.models import Workspace, WorkspaceEvent, Concept
from app.agents.discovery import DiscoveryAgent
from app.agents.validation import ConceptValidationAgent
from langgraph.graph import StateGraph, START, END

# Define the state schema
class AgentState(TypedDict):
    workspace_id: str
    components: List[str]
    problem_statement: str
    discovery_brief: Dict[str, Any]
    validation_result: Dict[str, Any]
    concept_id: str
    decision: str

class Orchestrator:
    def __init__(self, db: Session):
        self.db = db
        self.discovery_agent = DiscoveryAgent()
        self.validation_agent = ConceptValidationAgent()
        
        # Build the LangGraph
        self.graph = self._build_graph()

    def log_event(self, workspace_id: str, event_type: str, actor: str, payload: dict):
        event = WorkspaceEvent(
            workspace_id=workspace_id,
            event_type=event_type,
            actor=actor,
            payload=payload
        )
        self.db.add(event)
        self.db.commit()
        print(f"[Orchestrator] Event logged: '{event_type}' for Workspace {workspace_id[:8]}")

    def _discovery_node(self, state: AgentState) -> dict:
        workspace_id = state["workspace_id"]
        workspace = self.db.query(Workspace).filter(Workspace.workspace_id == workspace_id).first()
        if not workspace:
            raise ValueError(f"Workspace {workspace_id} not found.")

        # Run Discovery Agent
        brief_payload = self.discovery_agent.run(self.db, workspace)

        # Log event and update workspace stage
        self.log_event(
            workspace_id=str(workspace.workspace_id),
            event_type="discovery_brief_generated",
            actor="discovery_agent",
            payload=brief_payload
        )

        workspace.stage = "stage_1_complete"
        self.db.commit()
        print(f"[Orchestrator] Workspace stage transitioned to: {workspace.stage}")

        return {
            "problem_statement": brief_payload["problem_statement"],
            "discovery_brief": brief_payload
        }

    def _validation_node(self, state: AgentState) -> dict:
        workspace_id = state["workspace_id"]
        workspace = self.db.query(Workspace).filter(Workspace.workspace_id == workspace_id).first()
        if not workspace:
            raise ValueError(f"Workspace {workspace_id} not found.")

        # Run Concept Validation Agent
        validation_payload = self.validation_agent.run(
            db=self.db,
            workspace_id=str(workspace.workspace_id),
            archetype=workspace.archetype,
            region=workspace.region,
            components=state["components"],
            problem_statement=state["problem_statement"]
        )

        # Create Concept record in Database
        concept = Concept(
            workspace_id=workspace.workspace_id,
            differentiation_score=validation_payload["sub_scores"],
            kill_filter_result=validation_payload["kill_filter"],
            duplicate_score=validation_payload["duplicate_score"],
            top_duplicates=validation_payload["top_duplicates"],
            guardrail_flags=validation_payload["guardrail_flags"],
            decision=validation_payload["decision"],
            decided_by="concept_validation_agent"
        )
        self.db.add(concept)
        self.db.commit()
        self.db.refresh(concept)

        # Log validation event
        self.log_event(
            workspace_id=str(workspace.workspace_id),
            event_type="concept_validation_completed",
            actor="concept_validation_agent",
            payload=validation_payload
        )

        # Transition Stage based on agent decision
        old_stage = workspace.stage
        if validation_payload["decision"] == "kill":
            workspace.stage = "killed"
        elif validation_payload["decision"] in ["pass", "borderline"]:
            workspace.stage = "stage_2_complete"
        else:
            workspace.stage = "ideation"
            
        self.db.commit()
        print(f"[Orchestrator] Workspace stage transitioned: {old_stage} -> {workspace.stage}")

        return {
            "validation_result": validation_payload,
            "concept_id": str(concept.concept_id),
            "decision": validation_payload["decision"]
        }

    def _build_graph(self):
        builder = StateGraph(AgentState)
        
        # Add nodes
        builder.add_node("discovery", self._discovery_node)
        builder.add_node("validation", self._validation_node)
        
        # Add edges
        builder.add_edge(START, "discovery")
        builder.add_edge("discovery", "validation")
        builder.add_edge("validation", END)
        
        return builder.compile()

    def run_graph(self, workspace_id: str, components: list) -> dict:
        initial_state = {
            "workspace_id": workspace_id,
            "components": components,
            "problem_statement": "",
            "discovery_brief": {},
            "validation_result": {},
            "concept_id": "",
            "decision": ""
        }
        
        print(f"\n[Orchestrator] Starting LangGraph workflow for Workspace: {workspace_id}...")
        final_state = self.graph.invoke(initial_state)
        return final_state

    # Legacy wrapper methods for backwards compatibility
    def run_stage_1_discovery(self, workspace_id: str) -> dict:
        state = {"workspace_id": workspace_id}
        res = self._discovery_node(state)
        return res["discovery_brief"]

    def run_stage_2_validation(self, workspace_id: str, components: list, problem_statement: str) -> Concept:
        state = {
            "workspace_id": workspace_id,
            "components": components,
            "problem_statement": problem_statement
        }
        res = self._validation_node(state)
        concept = self.db.query(Concept).filter(Concept.concept_id == res["concept_id"]).first()
        concept.validation_payload = res["validation_result"]
        return concept
