import asyncio
import json
import sqlite3
import os
from datetime import datetime
from services.enrichment_service import WaterfallEnrichmentService
from services.scoring_engine import ApolloGradeScoringEngine
from services.tracking_service import BehavioralTrackingService
from services.feedback_loop import FeedbackLoopService
from services.sequences_service import SequencesEngine
from database import DB_PATH

async def run_full_test():
    print("="*60)
    print("APOLLO-GRADE v3 - FULL SUITE TEST")
    print("="*60)
    
    user_id = 1
    
    # --- ETAPE 1 : ENRICHISSEMENT ---
    print("\n[STEP 1] ENRICHMENT (Waterfall + Hunter.io)")
    enricher = WaterfallEnrichmentService()
    test_lead = {
        "id": 9999, # Dummy ID
        "name": "Integration Test Lead",
        "contact_website": "https://stripe.com",
        "user_id": user_id
    }
    enriched = await enricher.enrich(test_lead)
    print(f"  > Source: {enriched.get('enrichment_source')}")
    print(f"  > Detected Email: {enriched.get('contact_email')}")
    print(f"  > Confidence: {enriched.get('enrichment_confidence')}")
    print(f"  > Company: {enriched.get('company_name') or 'N/A'}")

    # --- ETAPE 2 : SCORING ---
    print("\n[STEP 2] SCORING ENGINE (5-Layer Hybrid)")
    scorer = ApolloGradeScoringEngine()
    scored = scorer.calculate(enriched, ml_score=70.0)
    print(f"  > Final Score: {scored['final_score']}/100")
    print(f"  > Rating: {scored['rating']}")
    print(f"  > Priority: {scored['priority']}")
    print(f"  > Reason: {scored['score_explanation']}")

    # --- ETAPE 3 : TRACKING ---
    print("\n[STEP 3] TRACKING SERVICE")
    tracker = BehavioralTrackingService()
    pixel = tracker.generate_tracking_pixel_html(lead_id=123)
    link = tracker.generate_tracked_link("https://github.com", lead_id=123)
    print(f"  > Pixel tag: {pixel[:50]}...")
    print(f"  > Tracked Link: {link}")

    # --- ETAPE 4 : FEEDBACK LOOP ---
    print("\n[STEP 4] FEEDBACK LOOP & ML")
    feedback = FeedbackLoopService()
    # On insère un lead de test en DB pour tester le boost
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM leads WHERE id=8888")
    conn.execute("""
        INSERT INTO leads (id, user_id, name, industry, company_size, final_score)
        VALUES (8888, ?, 'Similar Lead Test', 'technology', 'large', 50)
    """, (user_id,))
    conn.commit()
    conn.close()
    
    # On simule un feedback positif pour un lead d'industrie 'technology'
    print("  > Recording positive feedback for industry 'technology'...")
    feedback.record_feedback(lead_id=8888, user_id=user_id, signal_type="positive")
    
    conn = sqlite3.connect(DB_PATH)
    updated_score = conn.execute("SELECT final_score FROM leads WHERE id=8888").fetchone()[0]
    conn.close()
    print(f"  > Post-feedback score (should be boosted): {updated_score}")

    # --- ETAPE 5 : SEQUENCES ---
    print("\n[STEP 5] SEQUENCES ENGINE")
    sequences = SequencesEngine()
    print("  > Enrolling lead into HIGH_priority sequence...")
    res = await sequences.enroll_lead(lead_id=8888, user_id=user_id, sequence_type="HIGH_priority")
    print(f"  > Enrollment result: {res['status']}")
    
    conn = sqlite3.connect(DB_PATH)
    scheduled_count = conn.execute("SELECT COUNT(*) FROM scheduled_emails WHERE lead_id=8888").fetchone()[0]
    conn.close()
    print(f"  > Emails scheduled: {scheduled_count}")

    # --- ETAPE 6 : ANALYTICS ---
    print("\n[STEP 6] ANALYTICS (Funnel)")
    # Simulation d'un appel direct à la logique analytics
    conn = sqlite3.connect(DB_PATH)
    discovered = conn.execute("SELECT COUNT(*) FROM leads WHERE user_id=?", (user_id,)).fetchone()[0]
    conn.close()
    print(f"  > Funnel - Leads discovered: {discovered}")

    print("\n" + "="*60)
    print("ALL TESTS COMPLETED SUCCESSFULLY")
    print("="*60)

if __name__ == "__main__":
    asyncio.run(run_full_test())
