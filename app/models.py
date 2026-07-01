from sqlalchemy import Column, String, Boolean, Numeric, DateTime, ForeignKey, ARRAY
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func
from app.database import Base

class NeedBank(Base):
    __tablename__ = "needs_bank"

    pain_id = Column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    crop = Column(String, nullable=False)
    country = Column(String(2), nullable=False)
    category = Column(String, nullable=False)
    pain_value_eur_per_ha = Column(Numeric(10, 2), nullable=False)
    description = Column(String, nullable=False)
    source = Column(String, nullable=False)
    validated_at = Column(DateTime(timezone=True))
    validator = Column(String)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class OfferBank(Base):
    __tablename__ = "offer_bank"

    offer_id = Column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    name = Column(String, nullable=False)
    archetype_code = Column(String, nullable=False)
    region = Column(String, nullable=False)
    country = Column(String(2))
    component_codes = Column(ARRAY(String), nullable=False)
    score = Column(Numeric(3, 2))
    status = Column(String, nullable=False, default="active")
    lifecycle_state = Column(String, nullable=False, default="live")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class Workspace(Base):
    __tablename__ = "workspaces"

    workspace_id = Column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    name = Column(String, nullable=False)
    owner_role = Column(String, nullable=False)
    archetype = Column(String, nullable=False)
    region = Column(String, nullable=False)
    country = Column(String(2))
    stage = Column(String, nullable=False, default="stage_1_active")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class WorkspaceEvent(Base):
    __tablename__ = "workspace_events"

    event_id = Column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.workspace_id", ondelete="CASCADE"), nullable=False)
    event_type = Column(String, nullable=False)
    payload = Column(JSONB)
    actor = Column(String, nullable=False)
    occurred_at = Column(DateTime(timezone=True), server_default=func.now())

class Concept(Base):
    __tablename__ = "concepts"

    concept_id = Column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    workspace_id = Column(UUID(as_uuid=True), ForeignKey("workspaces.workspace_id", ondelete="CASCADE"), nullable=False)
    problem_statement_ref = Column(UUID(as_uuid=True))
    differentiation_score = Column(JSONB)
    kill_filter_result = Column(JSONB)
    duplicate_score = Column(Numeric(3, 2))
    top_duplicates = Column(JSONB)
    guardrail_flags = Column(JSONB)
    decision = Column(String)
    decided_at = Column(DateTime(timezone=True))
    decided_by = Column(String)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
