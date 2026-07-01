-- Enable pgcrypto for UUID generation just in case
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Needs Bank Table
CREATE TABLE IF NOT EXISTS needs_bank (
  pain_id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  crop                 text NOT NULL,
  country              char(2) NOT NULL,
  category             text NOT NULL CHECK (category IN ('a','b','c','d','e','f')),
  pain_value_eur_per_ha numeric(10,2) NOT NULL,
  description          text NOT NULL,
  source               text NOT NULL,
  validated_at         timestamptz,
  validator            text,
  active               boolean NOT NULL DEFAULT true,
  created_at           timestamptz NOT NULL DEFAULT now(),
  updated_at           timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_needs_crop_country ON needs_bank (crop, country);
CREATE INDEX IF NOT EXISTS idx_needs_category ON needs_bank (category);

-- 2. Offer Bank Table (MRP DB)
CREATE TABLE IF NOT EXISTS offer_bank (
  offer_id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name              text NOT NULL,
  archetype_code    text NOT NULL,
  region            text NOT NULL,
  country           char(2),
  component_codes   text[] NOT NULL,
  score             numeric(3,2),
  status            text NOT NULL DEFAULT 'active',
  lifecycle_state   text NOT NULL DEFAULT 'live'
                    CHECK (lifecycle_state IN ('draft','live','retired')),
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_offer_archetype_region ON offer_bank (archetype_code, region);
CREATE INDEX IF NOT EXISTS idx_offer_lifecycle ON offer_bank (lifecycle_state);
CREATE INDEX IF NOT EXISTS idx_offer_components ON offer_bank USING GIN (component_codes);

-- Helper function to make array_to_string immutable for use in indexes
CREATE OR REPLACE FUNCTION immutable_array_to_string(text[], text) 
RETURNS text AS $$
    SELECT array_to_string($1, $2);
$$ LANGUAGE sql IMMUTABLE;

-- Avoid duplicate index issues if it runs twice
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_class WHERE relname = 'unique_active_offer') THEN
        CREATE UNIQUE INDEX unique_active_offer
          ON offer_bank (archetype_code, region, (md5(immutable_array_to_string(component_codes,','))))
          WHERE lifecycle_state = 'live';
    END IF;
END
$$;

-- 3. Workspaces Table
CREATE TABLE IF NOT EXISTS workspaces (
  workspace_id  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name          text NOT NULL,
  owner_role    text NOT NULL,
  archetype     text NOT NULL,
  region        text NOT NULL,
  country       char(2),
  stage         text NOT NULL DEFAULT 'stage_1_active',
  created_at    timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now()
);

-- 4. Workspace Events Table
CREATE TABLE IF NOT EXISTS workspace_events (
  event_id     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id uuid NOT NULL REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
  event_type   text NOT NULL,
  payload      jsonb,
  actor        text NOT NULL,
  occurred_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_workspace_events_timeline ON workspace_events (workspace_id, occurred_at);

-- 5. Concepts Table
CREATE TABLE IF NOT EXISTS concepts (
  concept_id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id          uuid NOT NULL REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
  problem_statement_ref uuid,
  differentiation_score jsonb,
  kill_filter_result    jsonb,
  duplicate_score       numeric(3,2),
  top_duplicates        jsonb,
  guardrail_flags       jsonb,
  decision              text CHECK (decision IN ('pass','kill','borderline','escalate')),
  decided_at            timestamptz,
  decided_by            text,
  created_at            timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_concepts_workspace ON concepts (workspace_id);
CREATE INDEX IF NOT EXISTS idx_concepts_decision ON concepts (decision);

-- 6. Prototypes Table
CREATE TABLE IF NOT EXISTS prototypes (
  prototype_id      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  concept_id        uuid NOT NULL REFERENCES concepts(concept_id) ON DELETE CASCADE,
  mvp_card          jsonb NOT NULL,
  test_results      jsonb,
  field_validations jsonb,
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now()
);

-- ----------------------------------------------------
-- Seed Data Injection
-- ----------------------------------------------------

-- Seed Needs Bank with some representative pain points
INSERT INTO needs_bank (pain_id, crop, country, category, pain_value_eur_per_ha, description, source, validated_at, validator)
VALUES
  ('a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d', 'corn', 'FR', 'a', 38.00, 'Inconsistent corn N-uptake mid-season due to topsoil dry spells.', 'Europe customer needs bank.xlsx', now(), 'Steward'),
  ('b2c3d4e5-f67a-8b9c-0d1e-2f3a4b5c6d7e', 'corn', 'FR', 'b', 22.00, 'Late-season chlorosis from soil compaction and poor water infiltration.', 'Europe customer needs bank.xlsx', now(), 'Steward'),
  ('c3d4e5f6-7a8b-9c0d-1e2f-3a4b5c6d7e8f', 'corn', 'FR', 'b', 18.00, 'Narrow weather-window losses for foliar bio-stimulant spray application.', 'Europe customer needs bank.xlsx', now(), 'Steward'),
  ('d4e5f67a-8b9c-0d1e-2f3a-4b5c6d7e8f9a', 'wheat', 'DE', 'a', 45.00, 'Blackgrass resistance to traditional Group A/B ACCase inhibitors.', 'Europe customer needs bank.xlsx', now(), 'Steward'),
  ('e5f67a8b-9c0d-1e2f-3a4b-5c6d7e8f9a0b', 'wheat', 'DE', 'd', 30.00, 'High price volatility of wheat futures disrupting spring cash flows.', 'Europe customer needs bank.xlsx', now(), 'Steward'),
  ('f67a8b9c-0d1e-2f3a-4b5c-6d7e8f9a0b1c', 'potatoes', 'IT', 'f', 60.00, 'Need for certified soil carbon sequestration logs to qualify for local green premium.', 'Europe customer needs bank.xlsx', now(), 'Steward'),
  ('55555555-5555-5555-5555-555555555555', 'corn', 'DE', 'a', 390.00, 'Summer drought stress at silking stage limits kernel set.', 'Europe customer needs bank.xlsx', now(), 'Steward'),
  ('44444444-4444-4444-4444-444444444444', 'corn', 'DE', 'b', 210.00, 'Western corn rootworm pressure driving repeat applications and crop rotation disruption.', 'Europe customer needs bank.xlsx', now(), 'Steward'),
  ('66666666-6666-6666-6666-666666666666', 'corn', 'DE', 'b', 150.00, 'Late-season European corn borer tunnelling causes lodging and harvest losses.', 'Europe customer needs bank.xlsx', now(), 'Steward'),
  ('77777777-7777-7777-7777-777777777777', 'wheat', 'FR', 'a', 320.00, 'Septoria tritici leaf blotch reducing active photosynthetic area and yield.', 'Europe customer needs bank.xlsx', now(), 'Steward'),
  ('88888888-8888-8888-8888-888888888888', 'wheat', 'FR', 'c', 180.00, 'Orange wheat blossom midge damage to developing grains.', 'Europe customer needs bank.xlsx', now(), 'Steward')
ON CONFLICT (pain_id) DO NOTHING;

-- Seed Offer Bank with sample live offers
INSERT INTO offer_bank (offer_id, name, archetype_code, region, country, component_codes, score, status, lifecycle_state)
VALUES
  ('11111111-1111-1111-1111-111111111111', 'FoliarBio FR', 'Product Plus', 'Continental', 'FR', ARRAY['a', 'b'], 0.62, 'active', 'live'),
  ('22222222-2222-2222-2222-222222222222', 'WheatShield DE', 'Risk Share', 'Continental', 'DE', ARRAY['a', 'd'], 0.78, 'active', 'live'),
  ('33333333-3333-3333-3333-333333333333', 'CarbonFarm IT', 'Sustainability Add-on', 'Mediterranean', 'IT', ARRAY['a', 'f'], 0.85, 'active', 'live'),
  ('c0041111-1111-1111-1111-111111111111', 'DroughtSense Irrigation Bundle', 'Product Plus', 'Continental', 'DE', ARRAY['a', 'b', 'c'], 0.85, 'active', 'live'),
  ('c0052222-2222-2222-2222-222222222222', 'RootWorm Rx', 'Product Plus', 'Continental', 'DE', ARRAY['a', 'd'], 0.72, 'active', 'live')

ON CONFLICT (offer_id) DO NOTHING;

-- Seed Workspaces table with a starter workspace
INSERT INTO workspaces (workspace_id, name, owner_role, archetype, region, country, stage)
VALUES
  ('99999999-9999-9999-9999-999999999999', 'Foliar BioStim + Spray Assist for corn FR', 'commercial_team', 'Product Plus', 'Continental', 'FR', 'stage_1_active')
ON CONFLICT (workspace_id) DO NOTHING;

-- Seed Workspace Events with the initial creation event
INSERT INTO workspace_events (event_id, workspace_id, event_type, payload, actor)
VALUES
  ('88888888-8888-8888-8888-888888888888', '99999999-9999-9999-9999-999999999999', 'workspace_created', '{"archetype": "Product Plus", "region": "Continental", "country": "FR"}'::jsonb, 'commercial_team')
ON CONFLICT (event_id) DO NOTHING;
