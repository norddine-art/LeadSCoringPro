import os
import base64
import json
import logging
from datetime import datetime
from typing import Tuple, Optional

LOG = logging.getLogger(__name__)

class BehavioralTrackingService:
    """
    Tracking Apollo-style :
    - Ouverture email (pixel 1x1)
    - Clic sur lien (redirect tracking)
    """

    # Pixel transparent 1x1 GIF
    TRANSPARENT_PIXEL = base64.b64decode(
        "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
    )

    def __init__(self):
        self.base_url = os.getenv("APP_URL", "http://localhost:5051")

    def encode_token(self, **kwargs) -> str:
        """Encode des données dans un token base64 pour les URLs de tracking."""
        data_str = json.dumps(kwargs)
        return base64.urlsafe_b64encode(data_str.encode()).decode().strip("=")

    def decode_token(self, token: str) -> dict:
        """Décode un token de tracking."""
        try:
            # Ajouter le padding si nécessaire
            padding = len(token) % 4
            if padding:
                token += "=" * (4 - padding)
            decoded = base64.urlsafe_b64decode(token.encode()).decode()
            return json.loads(decoded)
        except Exception as e:
            LOG.error(f"Failed to decode tracking token: {e}")
            return {}

    def generate_tracking_pixel_html(self, lead_id: int, email_id: int = 0) -> str:
        """Génère le tag <img> pour le tracking d'ouverture."""
        token = self.encode_token(lead_id=lead_id, email_id=email_id, type="open")
        pixel_url = f"{self.base_url}/track/open/{token}"
        return f'<img src="{pixel_url}" width="1" height="1" style="display:none !important;" alt="" />'

    def generate_tracked_link(self, original_url: str, lead_id: int) -> str:
        """Génère une URL de redirection pour le tracking de clics."""
        token = self.encode_token(lead_id=lead_id, url=original_url, type="click")
        return f"{self.base_url}/track/click/{token}"
