import sys
import random
import uuid
import hashlib
import itertools
from uuid import UUID
from app.database import SessionLocal
from app.models import NeedBank, OfferBank

def seed_database():
    print("[Seeder] Starting database enrichment...")
    db = SessionLocal()
    try:
        # 1. Existing Needs Bank entries (hand-crafted)
        existing_needs = [
            {
                "pain_id": UUID("55555555-5555-5555-5555-555555555555"),
                "crop": "corn",
                "country": "DE",
                "category": "a",
                "pain_value_eur_per_ha": 390.00,
                "description": "Summer drought stress at silking stage limits kernel set.",
                "source": "Europe customer needs bank.xlsx",
                "validator": "Steward",
                "active": True
            },
            {
                "pain_id": UUID("44444444-4444-4444-4444-444444444444"),
                "crop": "corn",
                "country": "DE",
                "category": "b",
                "pain_value_eur_per_ha": 210.00,
                "description": "Western corn rootworm pressure driving repeat applications and crop rotation disruption.",
                "source": "Europe customer needs bank.xlsx",
                "validator": "Steward",
                "active": True
            },
            {
                "pain_id": UUID("66666666-6666-6666-6666-666666666666"),
                "crop": "corn",
                "country": "DE",
                "category": "b",
                "pain_value_eur_per_ha": 150.00,
                "description": "Late-season European corn borer tunnelling causes lodging and harvest losses.",
                "source": "Europe customer needs bank.xlsx",
                "validator": "Steward",
                "active": True
            },
            {
                "pain_id": UUID("77777777-7777-7777-7777-777777777777"),
                "crop": "wheat",
                "country": "FR",
                "category": "a",
                "pain_value_eur_per_ha": 320.00,
                "description": "Septoria tritici leaf blotch reducing active photosynthetic area and yield.",
                "source": "Europe customer needs bank.xlsx",
                "validator": "Steward",
                "active": True
            },
            {
                "pain_id": UUID("88888888-8888-8888-8888-888888888888"),
                "crop": "wheat",
                "country": "FR",
                "category": "c",
                "pain_value_eur_per_ha": 180.00,
                "description": "Orange wheat blossom midge damage to developing grains.",
                "source": "Europe customer needs bank.xlsx",
                "validator": "Steward",
                "active": True
            },
            {
                "pain_id": UUID("a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d"),
                "crop": "corn",
                "country": "FR",
                "category": "a",
                "pain_value_eur_per_ha": 38.00,
                "description": "Inconsistent corn N-uptake mid-season due to topsoil dry spells.",
                "source": "Europe customer needs bank.xlsx",
                "validator": "Steward",
                "active": True
            },
            {
                "pain_id": UUID("b2c3d4e5-f67a-8b9c-0d1e-2f3a4b5c6d7e"),
                "crop": "corn",
                "country": "FR",
                "category": "b",
                "pain_value_eur_per_ha": 22.00,
                "description": "Late-season chlorosis from soil compaction and poor water infiltration.",
                "source": "Europe customer needs bank.xlsx",
                "validator": "Steward",
                "active": True
            },
            {
                "pain_id": UUID("c3d4e5f6-7a8b-9c0d-1e2f-3a4b5c6d7e8f"),
                "crop": "corn",
                "country": "FR",
                "category": "b",
                "pain_value_eur_per_ha": 18.00,
                "description": "Narrow weather-window losses for foliar bio-stimulant spray application.",
                "source": "Europe customer needs bank.xlsx",
                "validator": "Steward",
                "active": True
            },
            {
                "pain_id": UUID("d4e5f67a-8b9c-0d1e-2f3a-4b5c6d7e8f9a"),
                "crop": "wheat",
                "country": "DE",
                "category": "a",
                "pain_value_eur_per_ha": 45.00,
                "description": "Blackgrass resistance to traditional Group A/B ACCase inhibitors.",
                "source": "Europe customer needs bank.xlsx",
                "validator": "Steward",
                "active": True
            },
            {
                "pain_id": UUID("e5f67a8b-9c0d-1e2f-3a4b-5c6d7e8f9a0b"),
                "crop": "wheat",
                "country": "DE",
                "category": "d",
                "pain_value_eur_per_ha": 30.00,
                "description": "High price volatility of wheat futures disrupting spring cash flows.",
                "source": "Europe customer needs bank.xlsx",
                "validator": "Steward",
                "active": True
            },
            {
                "pain_id": UUID("f67a8b9c-0d1e-2f3a-4b5c-6d7e8f9a0b1c"),
                "crop": "potatoes",
                "country": "IT",
                "category": "f",
                "pain_value_eur_per_ha": 60.00,
                "description": "Need for certified soil carbon sequestration logs to qualify for local green premium.",
                "source": "Europe customer needs bank.xlsx",
                "validator": "Steward",
                "active": True
            }
        ]

        # Insert original hand-crafted needs first
        needs_added = 0
        for need_data in existing_needs:
            exists = db.query(NeedBank).filter(NeedBank.pain_id == need_data["pain_id"]).first()
            if not exists:
                need = NeedBank(**need_data)
                db.add(need)
                needs_added += 1

        # Programmatically generate up to a total of 70 needs
        crops = ["corn", "wheat", "potatoes", "soybeans"]
        countries = ["DE", "FR", "IT", "ES"]
        categories = ["a", "b", "c", "d", "e", "f"]
        
        pests = ["wireworm", "aphid", "cutworm", "spider mite", "nematode", "stem borer", "flea beetle", "thrips"]
        symptoms = ["chlorosis", "stunting", "leaf wilting", "root rot", "lodging", "foliar lesions", "premature leaf drop"]
        processes = ["nitrogen uptake", "early-stage germination", "tasseling development", "flowering vigor", "photosynthetic efficiency"]
        weeds = ["blackgrass", "wild oat", "ryegrass", "chickweed", "cleaver", "fat-hen"]
        diseases = ["fusarium head blight", "yellow rust", "powdery mildew", "early blight", "common scab", "leaf blotch"]
        weather = ["extended dry spells", "prolonged waterlogging", "sudden temperature swings", "late frost", "hail damage"]

        descriptions_templates = [
            "Severe infestation of {pest} causing {symptom} and reducing yields.",
            "Inconsistent {crop} {process} mid-season due to {weather}.",
            "High susceptibility to {disease} under humid spring conditions leading to quality degradation.",
            "Soil compaction and poor water drainage causing root stunting.",
            "Increased resistance of {weed} to standard chemical crop protection products.",
            "Extreme {weather} causing lodging and disrupting harvest schedules.",
            "Poor soil microbial activity reducing nutrient availability for the crop.",
            "Early-season emergence issues and seed rot due to cold soil temperatures."
        ]

        current_needs_count = db.query(NeedBank).count() + needs_added
        target_needs_count = 70
        
        while current_needs_count < target_needs_count:
            tpl = random.choice(descriptions_templates)
            desc = tpl.format(
                pest=random.choice(pests),
                symptom=random.choice(symptoms),
                crop=random.choice(crops),
                process=random.choice(processes),
                weed=random.choice(weeds),
                disease=random.choice(diseases),
                weather=random.choice(weather)
            )
            # Capitalize first letter properly in python
            if desc:
                desc = desc[0].upper() + desc[1:]
            
            # Avoid duplicate descriptions
            exists = db.query(NeedBank).filter(NeedBank.description == desc).first()
            if exists:
                continue
                
            need_data = {
                "pain_id": uuid.uuid4(),
                "crop": random.choice(crops),
                "country": random.choice(countries),
                "category": random.choice(categories),
                "pain_value_eur_per_ha": round(random.uniform(15.0, 450.0), 2),
                "description": desc,
                "source": "Europe customer needs bank.xlsx",
                "validator": "Steward",
                "active": True
            }
            need = NeedBank(**need_data)
            db.add(need)
            needs_added += 1
            current_needs_count += 1

        # 2. Existing Offer Bank entries (hand-crafted)
        existing_offers = [
            {
                "offer_id": UUID("11111111-1111-1111-1111-111111111111"),
                "name": "FoliarBio FR",
                "archetype_code": "Product Plus",
                "region": "Continental",
                "country": "FR",
                "component_codes": ["a", "b"],
                "score": 0.62,
                "status": "active",
                "lifecycle_state": "live"
            },
            {
                "offer_id": UUID("22222222-2222-2222-2222-222222222222"),
                "name": "WheatShield DE",
                "archetype_code": "Risk Share",
                "region": "Continental",
                "country": "DE",
                "component_codes": ["a", "d"],
                "score": 0.78,
                "status": "active",
                "lifecycle_state": "live"
            },
            {
                "offer_id": UUID("33333333-3333-3333-3333-333333333333"),
                "name": "CarbonFarm IT",
                "archetype_code": "Sustainability Add-on",
                "region": "Mediterranean",
                "country": "IT",
                "component_codes": ["a", "f"],
                "score": 0.85,
                "status": "active",
                "lifecycle_state": "live"
            },
            {
                "offer_id": UUID("c0041111-1111-1111-1111-111111111111"),
                "name": "DroughtSense Irrigation Bundle",
                "archetype_code": "Product Plus",
                "region": "Continental",
                "country": "DE",
                "component_codes": ["a", "b", "c"],
                "score": 0.85,
                "status": "active",
                "lifecycle_state": "live"
            },
            {
                "offer_id": UUID("c0052222-2222-2222-2222-222222222222"),
                "name": "RootWorm Rx",
                "archetype_code": "Product Plus",
                "region": "Continental",
                "country": "DE",
                "component_codes": ["a", "d"],
                "score": 0.72,
                "status": "active",
                "lifecycle_state": "live"
            }
        ]

        offers_added = 0
        for offer_data in existing_offers:
            exists = db.query(OfferBank).filter(OfferBank.offer_id == offer_data["offer_id"]).first()
            if not exists:
                offer = OfferBank(**offer_data)
                db.add(offer)
                offers_added += 1

        # Programmatically generate up to a total of 87 offers
        # Keep track of unique (archetype_code, region, md5(components)) combinations to respect the DB constraint!
        existing_combos = set()
        
        def get_combo_hash(archetype, region, components):
            components_str = ",".join(sorted(components))
            m = hashlib.md5()
            m.update(components_str.encode('utf-8'))
            components_md5 = m.hexdigest()
            return (archetype, region, components_md5)

        # Query all existing offers to seed the combos set
        db_offers = db.query(OfferBank).all()
        for o in db_offers:
            existing_combos.add(get_combo_hash(o.archetype_code, o.region, o.component_codes))

        brand_prefixes = ["Bio", "Crop", "Terra", "Yield", "Aqua", "Phyto", "Eco", "Nutri", "Agro", "Green", "Active", "Smart", "Flora", "Vigor", "Omni", "Natur"]
        brand_suffixes = ["Shield", "Boost", "Max", "Care", "Pro", "Guard", "Force", "Vital", "Sense", "Rx", "Sync", "Flow", "Link", "Zone", "Core", "Trust"]
        
        archetypes = ["Product Plus", "Risk Share", "Sustainability Add-on"]
        regions = ["Continental", "Mediterranean", "Nordic", "Atlantic"]
        country_region_map = {
            "Continental": ["DE", "FR"],
            "Mediterranean": ["IT", "ES"],
            "Nordic": [None],
            "Atlantic": [None]
        }
        
        all_components = ["a", "b", "c", "d", "e", "f"]

        current_offers_count = len(db_offers) + offers_added
        target_offers_count = 87
        
        # Pre-generate valid combinations that aren't in existing_combos
        available_combos = []
        for arch in archetypes:
            for reg in regions:
                for r in range(1, 4):
                    for combo in itertools.combinations(all_components, r):
                        combo_hash = get_combo_hash(arch, reg, combo)
                        if combo_hash not in existing_combos:
                            available_combos.append((arch, reg, list(combo)))

        random.shuffle(available_combos)

        while current_offers_count < target_offers_count and available_combos:
            arch, reg, comp_list = available_combos.pop()
            
            # Generate a nice name
            name = f"{random.choice(brand_prefixes)}{random.choice(brand_suffixes)}"
            # Avoid duplicate names
            while db.query(OfferBank).filter(OfferBank.name == name).first() or name in [o["name"] for o in existing_offers]:
                name = f"{random.choice(brand_prefixes)}{random.choice(brand_suffixes)}"
                
            country_options = country_region_map.get(reg, [None])
            c_code = random.choice(country_options)
            
            offer_data = {
                "offer_id": uuid.uuid4(),
                "name": name,
                "archetype_code": arch,
                "region": reg,
                "country": c_code,
                "component_codes": comp_list,
                "score": round(random.uniform(0.50, 0.95), 2),
                "status": "active",
                "lifecycle_state": "live"
            }
            
            offer = OfferBank(**offer_data)
            db.add(offer)
            offers_added += 1
            current_offers_count += 1
            existing_combos.add(get_combo_hash(arch, reg, comp_list))

        db.commit()
        print(f"[Seeder] Enrichment complete. Added {needs_added} needs and {offers_added} offers.")
        print(f"[Seeder] Total Needs in DB: {db.query(NeedBank).count()}")
        print(f"[Seeder] Total Offers in DB: {db.query(OfferBank).count()}")

    except Exception as e:
        print(f"[Seeder] Error seeding database: {e}")
        db.rollback()
        raise e
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()
