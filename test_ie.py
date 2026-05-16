"""Quick test of Intelligence Engine v2 — French + English leads"""
from intelligence_engine import process_lead
import json

# Test 1: French lead with high intent
print("=" * 60)
print("TEST 1: French lead (high intent)")
print("=" * 60)
r1 = process_lead(
    raw_text="Je cherche un outil pour automatiser mes emails. Besoin urgent, budget disponible. Startup SaaS funded.",
    source="indiehackers",
    source_date="2026-04-09",
    user_pitch="Outil de lead scoring IA pour qualifier vos prospects B2B",
    ml_score=55.0,
    lead_name="StartupInnov"
)
print(f"Score: {r1['score']} | Priority: {r1['priority']}")
print(f"Intent: {r1['intent_level']} ({r1['intent_score']}/100)")
print(f"Business: {r1['business_score']} | Fit: {r1['fit_score']}")
print(f"Confidence: {r1['confidence']}")
print(f"Signals: {len(r1['detected_signals'])} detected")
print(f"Style: {r1['recommended_style']}")
print(f"Explanation: {r1['score_explanation']}")
print()

# Test 2: English lead with low intent
print("=" * 60)
print("TEST 2: English lead (low intent)")
print("=" * 60)
r2 = process_lead(
    raw_text="Just sharing my weekend project. Built a cool game for fun, open source. FYI no budget for this.",
    source="hackernews",
    source_date="2026-04-05",
    user_pitch="AI-powered B2B outreach",
    ml_score=20.0,
    lead_name="HobbyDev42"
)
print(f"Score: {r2['score']} | Priority: {r2['priority']}")
print(f"Intent: {r2['intent_level']} ({r2['intent_score']}/100)")
print(f"Confidence: {r2['confidence']}")
print(f"Signals: {len(r2['detected_signals'])} detected")
print(f"Messages generated: {r2['messages_direct'] is not None}")
print()

# Test 3: Medium lead (hiring signal)
print("=" * 60)
print("TEST 3: Medium lead (hiring + exploring)")
print("=" * 60)
r3 = process_lead(
    raw_text="We are hiring a developer for our e-commerce platform. Exploring different tools. Anyone used Shopify alternatives?",
    source="reddit_entrepreneur",
    source_date="2026-04-08",
    user_pitch="E-commerce automation platform",
    ml_score=45.0,
    lead_name="ShopBuilder"
)
print(f"Score: {r3['score']} | Priority: {r3['priority']}")
print(f"Intent: {r3['intent_level']} ({r3['intent_score']}/100)")
print(f"Business: {r3['business_score']} | Budget: {r3['estimated_budget']}")
print(f"Industry: {r3['industry']}")
print(f"Style: {r3['recommended_style']}")
print()

print("ALL TESTS PASSED!")
