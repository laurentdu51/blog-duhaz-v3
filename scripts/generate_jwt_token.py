#!/usr/bin/env python
"""
Génère un JWT (Bearer token) pour l'authentification de l'API /api/create_article/.
Le token utilise la SECRET_KEY Django (via variable d'environnement SECRET_KEY).
"""

import os
import base64
from datetime import datetime, timedelta

import jwt


SECRET_KEY = os.getenv('SECRET_KEY', '')
if SECRET_KEY:
    # Décode si c'est une base64 string
    try:
        SECRET_KEY = base64.b64decode(SECRET_KEY).decode('utf-8')
    except Exception:
        pass
    SECRET_KEY = SECRET_KEY.encode('utf-8')
else:
    raise ValueError("SECRET_KEY environment variable is required.")


def generate_token(user_id: int, expiry_hours: int = 1) -> str:
    payload = {
        'sub': str(user_id),
        'iat': datetime.utcnow(),
        'exp': datetime.utcnow() + timedelta(hours=expiry_hours),
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm='HS256')
    return token


if __name__ == '__main__':
    user_id = int(os.getenv('USER_ID', '1'))  # staff user id
    expiry_hours = int(os.getenv('JWT_EXPIRY_HOURS', '24'))
    token = generate_token(user_id, expiry_hours)
    print(token)
