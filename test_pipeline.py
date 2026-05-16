import sqlite3, sys
sys.path.insert(0, '.')

conn = sqlite3.connect('leads.db')

# 1. Verifier que les colonnes existent
cols = [row[1] for row in conn.execute('PRAGMA table_info(leads)').fetchall()]
print('== Colonnes dans leads ==')
needed = ['relevance_reason','location','personalized_hook','ai_analyzed','email_subject','email_body','contact_email','lead_type']
for c in needed:
    status = 'OK' if c in cols else 'MANQUANT!'
    print(f'  {c}: {status}')

conn.close()

# 2. Inserer un lead test via save_leads_user_v2
from api import save_leads_user_v2
test_lead = {
    'name': 'TEST Lead Puter',
    'source': 'reddit',
    'industry': 'SaaS',
    'score': 85,
    'priority': 'high',
    'relevance_reason': 'Cherche un outil de prospection',
    'personalized_hook': 'Bonjour, votre projet SaaS m interesse',
    'ai_analyzed': True,
    'email_subject': 'Proposition de collaboration',
    'email_body': 'Bonjour...',
    'location': 'Maroc',
    'lead_type': 'individual',
    'contact_email': 'test@example.com',
    'raw_content': 'Post Reddit: Je cherche un outil de prospection B2B'
}
saved, skipped = save_leads_user_v2([test_lead], 1)
print(f'\n== Sauvegarde test: saved={saved}, skipped={skipped} ==')

# 3. Verifier que le lead a ete sauvegarde avec tous ses champs
conn2 = sqlite3.connect('leads.db')
row = conn2.execute(
    'SELECT id, name, score, relevance_reason, ai_analyzed, email_subject, contact_email FROM leads WHERE name=?',
    ('TEST Lead Puter',)
).fetchone()
print('\n== Lead recupere: ==')
if row:
    print(f'  id={row[0]}, name={row[1]}, score={row[2]}')
    print(f'  relevance_reason={row[3]}')
    print(f'  ai_analyzed={row[4]}')
    print(f'  email_subject={row[5]}')
    print(f'  contact_email={row[6]}')
else:
    print('ERREUR: Lead non trouve!')
conn2.close()
