import asyncio
import json
from services.enrichment_service import WaterfallEnrichmentService
from services.scoring_engine import ApolloGradeScoringEngine
from services.schemas import ApolloLead

async def test_pipeline():
    print("--- Initializing Apollo-Grade Pipeline Test ---")
    
    # 1. Input Raw Data
    raw_lead = {
        "name": "Alex Johnson",
        "raw_content": "I'm looking for an automation solution for my SaaS. We just launched and need to scale our outreach ASAP. We are a team of 15 based in SF.",
        "source": "hackernews",
        "contact_website": "https://google.com", # Used for simulation
        "user_id": 1
    }
    
    # 2. Ingest into Service (Simulated step)
    enricher = WaterfallEnrichmentService()
    scorer = ApolloGradeScoringEngine()
    
    print("\n--- [STEP 1: ENRICHMENT] ---")
    enriched_data = await enricher.enrich(raw_lead)
    print(f"Enriched via: {enriched_data.get('enrichment_source')}")
    print(f"Detected Email: {enriched_data.get('contact_email')}")
    print(f"Company Size: {enriched_data.get('company_size')}")
    
    print("\n--- [STEP 2: SCORING] ---")
    # Simulate ML score for now
    final_result = scorer.calculate(enriched_data, user_pitch="B2B Sales automation tool", ml_score=65.0)
    
    # Merge for final object
    enriched_data.update(final_result)
    
    print(f"Final Score: {enriched_data['final_score']}")
    print(f"Rating: {enriched_data['rating']}")
    print(f"Priority: {enriched_data['priority']}")
    print(f"Explanation: {enriched_data['score_explanation']}")
    
    print("\n--- [FULL JSON OUTPUT] ---")
    print(json.dumps(enriched_data, indent=2))
    
    return enriched_data

if __name__ == "__main__":
    asyncio.run(test_pipeline())
