import json
import sqlite3
import logging
from datetime import datetime
from typing import List, Dict, Any
import joblib
import pandas as pd
import numpy as np
from database import DB_PATH

LOG = logging.getLogger(__name__)

class FeedbackLoopService:
    """
    Système d'apprentissage continu Apollo-style.
    Chaque interaction alimente le modèle ML local.
    """

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path

    def record_feedback(self, lead_id: int, user_id: int, signal_type: str):
        """
        Enregistre un feedback (positive/negative) et snapshot les features.
        """
        conn = sqlite3.connect(self.db_path)
        try:
            # Récupérer les données du lead pour le snapshot
            lead = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
            if not lead:
                LOG.error(f"Lead {lead_id} not found for feedback.")
                return

            # Colonnes (à mapper avec précaution)
            # En prod, on utiliserait un Row factory
            conn.row_factory = sqlite3.Row
            lead_row = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
            
            features_snapshot = {
                "intent_score": lead_row["intent_score"],
                "industry": lead_row["industry"],
                "company_size": lead_row["company_size"],
                "source": lead_row["source"],
                "job_title": lead_row["job_title"]
            }

            conn.execute("""
                INSERT INTO ml_feedbacks (lead_id, user_id, signal_type, lead_score_at_time, features_snapshot)
                VALUES (?, ?, ?, ?, ?)
            """, (lead_id, user_id, signal_type, lead_row["final_score"], json.dumps(features_snapshot)))
            
            # Mettre à jour le lead
            conn.execute("UPDATE leads SET feedback_signal = ? WHERE id = ?", (signal_type, lead_id))
            
            conn.commit()
            LOG.info(f"Recorded {signal_type} feedback for lead {lead_id}")
            
            if signal_type == "positive":
                self._boost_similar_leads(lead_row, user_id)
                
        except Exception as e:
            LOG.error(f"Failed to record feedback: {e}")
        finally:
            conn.close()

    def _boost_similar_leads(self, converted_lead: sqlite3.Row, user_id: int):
        """
        Boost le score des leads similaires dans la DB.
        """
        conn = sqlite3.connect(self.db_path)
        try:
            # Chercher des leads de la même industrie et même taille
            industry = converted_lead["industry"]
            size = converted_lead["company_size"]
            
            if not industry: return

            conn.execute("""
                UPDATE leads 
                SET final_score = MIN(100, final_score + 10),
                    score_explanation = score_explanation || ' (Similar to converted lead)'
                WHERE user_id = ? 
                  AND industry = ? 
                  AND company_size = ?
                  AND feedback_signal IS NULL
                  AND id != ?
            """, (user_id, industry, size, converted_lead["id"]))
            
            conn.commit()
            LOG.info(f"Boosted similar leads for user {user_id} in {industry}")
        except Exception as e:
            LOG.error(f"Boost similar leads failed: {e}")
        finally:
            conn.close()

    def get_training_data(self, user_id: int) -> List[Dict[str, Any]]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM ml_feedbacks WHERE user_id = ?", (user_id,)).fetchall()
        conn.close()
        
        data = []
        for r in rows:
            features = json.loads(r["features_snapshot"])
            label = 1 if r["signal_type"] == "positive" else 0
            data.append({"features": features, "label": label})
        return data

    async def retrain_user_model(self, user_id: int):
        """
        Réentraîne le modèle GradientBoosting spécifique à l'utilisateur.
        """
        from sklearn.ensemble import GradientBoostingClassifier
        from sklearn.preprocessing import OneHotEncoder
        from sklearn.compose import ColumnTransformer
        from sklearn.pipeline import Pipeline
        from sklearn.impute import SimpleImputer
        
        data = self.get_training_data(user_id)
        if len(data) < 5: 
            return {"status": "insufficient_data", "count": len(data)}

        LOG.info(f"Retraining ML model for user {user_id} with {len(data)} samples...")
        
        df = pd.DataFrame([
            {**d["features"], "label": d["label"]} for d in data
        ])

        categorical_features = ["industry", "company_size", "source", "job_title"]
        numerical_features = ["intent_score"]

        preprocessor = ColumnTransformer(
            transformers=[
                ("num", SimpleImputer(strategy="median"), numerical_features),
                ("cat", Pipeline([
                    ("imputer", SimpleImputer(strategy="constant", fill_value="unknown")),
                    ("onehot", OneHotEncoder(handle_unknown="ignore"))
                ]), categorical_features)
            ]
        )

        model_pipeline = Pipeline(steps=[
            ("preprocessor", preprocessor),
            ("classifier", GradientBoostingClassifier(n_estimators=50, max_depth=3))
        ])

        X = df.drop("label", axis=1)
        y = df["label"]

        model_pipeline.fit(X, y)

        # Sauvegarde du modèle
        model_dir = "models"
        if not os.path.exists(model_dir):
            os.makedirs(model_dir)
            
        model_path = os.path.join(model_dir, f"user_{user_id}_model.pkl")
        joblib.dump(model_pipeline, model_path)
        
        LOG.info(f"Model saved to {model_path}")
        return {"status": "success", "samples": len(data), "model_path": model_path}

    def predict_score(self, user_id: int, lead_features: dict) -> float:
        """Prédit la probabilité de conversion (0-100)."""
        model_path = f"models/user_{user_id}_model.pkl"
        if not os.path.exists(model_path):
            return 50.0 # Score neutre par défaut
            
        try:
            model = joblib.load(model_path)
            df_input = pd.DataFrame([lead_features])
            prob = model.predict_proba(df_input)[0][1] # Proba de la classe 1 (positive)
            return round(prob * 100, 1)
        except Exception as e:
            LOG.error(f"Prediction failed: {e}")
            return 50.0
