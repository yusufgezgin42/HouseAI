from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"

USERS_PATH = DATA_DIR / "users.json"
ACTIVITY_PATH = DATA_DIR / "user_activity.json"

DEFAULT_ADMIN_EMAIL = "admin@houseai.com"
DEFAULT_ADMIN_PASSWORD = "HouseAI123"


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_text() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default

    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except Exception:
        return default


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def password_hash(password: str) -> str:
    secret = "houseai-local-demo-salt"
    return hashlib.sha256((secret + password).encode("utf-8")).hexdigest()


def public_user(user: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": user.get("id"),
        "name": user.get("name"),
        "email": user.get("email"),
        "role": user.get("role"),
        "created_at": user.get("created_at"),
        "last_login": user.get("last_login"),
    }


def ensure_users_file() -> None:
    users = load_json(USERS_PATH, [])

    if isinstance(users, list) and users:
        return

    users = [
        {
            "id": 1,
            "name": "HouseAI Admin",
            "email": DEFAULT_ADMIN_EMAIL,
            "password_hash": password_hash(DEFAULT_ADMIN_PASSWORD),
            "role": "admin",
            "created_at": now_text(),
            "last_login": None,
        }
    ]

    save_json(USERS_PATH, users)


def load_users() -> List[Dict[str, Any]]:
    ensure_users_file()

    users = load_json(USERS_PATH, [])

    if not isinstance(users, list):
        users = []

    return users


def save_users(users: List[Dict[str, Any]]) -> None:
    save_json(USERS_PATH, users)


def get_next_user_id(users: List[Dict[str, Any]]) -> int:
    max_id = 0

    for user in users:
        try:
            max_id = max(max_id, int(user.get("id", 0) or 0))
        except Exception:
            continue

    return max_id + 1


def find_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    email = str(email or "").strip().lower()

    users = load_users()

    for user in users:
        if str(user.get("email", "")).strip().lower() == email:
            return user

    return None


def register_user(name: str, email: str, password: str) -> Dict[str, Any]:
    name = str(name or "").strip()
    email = str(email or "").strip().lower()
    password = str(password or "")

    if len(name) < 2:
        return {
            "success": False,
            "message": "Ad soyad en az 2 karakter olmalı.",
        }

    if "@" not in email or "." not in email:
        return {
            "success": False,
            "message": "Geçerli bir e-posta adresi gir.",
        }

    if len(password) < 6:
        return {
            "success": False,
            "message": "Şifre en az 6 karakter olmalı.",
        }

    users = load_users()

    for user in users:
        if str(user.get("email", "")).strip().lower() == email:
            return {
                "success": False,
                "message": "Bu e-posta ile zaten kayıt var.",
            }

    user = {
        "id": get_next_user_id(users),
        "name": name,
        "email": email,
        "password_hash": password_hash(password),
        "role": "user",
        "created_at": now_text(),
        "last_login": None,
    }

    users.append(user)
    save_users(users)

    log_activity(
        user=public_user(user),
        action_type="register",
        description="Kullanıcı kayıt oldu.",
        meta={},
    )

    return {
        "success": True,
        "message": "Kayıt başarılı.",
        "user": public_user(user),
    }


def verify_user_login(email: str, password: str) -> Optional[Dict[str, Any]]:
    email = str(email or "").strip().lower()
    password = str(password or "")

    users = load_users()

    for user in users:
        if str(user.get("email", "")).strip().lower() != email:
            continue

        if user.get("password_hash") != password_hash(password):
            return None

        user["last_login"] = now_text()
        save_users(users)

        public = public_user(user)

        log_activity(
            user=public,
            action_type="login",
            description="Kullanıcı giriş yaptı.",
            meta={},
        )

        return public

    return None


def load_activities() -> List[Dict[str, Any]]:
    activities = load_json(ACTIVITY_PATH, [])

    if not isinstance(activities, list):
        activities = []

    return activities


def save_activities(activities: List[Dict[str, Any]]) -> None:
    save_json(ACTIVITY_PATH, activities)


def get_next_activity_id(activities: List[Dict[str, Any]]) -> int:
    max_id = 0

    for item in activities:
        try:
            max_id = max(max_id, int(item.get("id", 0) or 0))
        except Exception:
            continue

    return max_id + 1


def log_activity(
    user: Optional[Dict[str, Any]],
    action_type: str,
    description: str,
    meta: Optional[Dict[str, Any]] = None,
) -> None:
    if not user:
        return

    activities = load_activities()

    activity = {
        "id": get_next_activity_id(activities),
        "user_id": user.get("id"),
        "user_name": user.get("name"),
        "user_email": user.get("email"),
        "user_role": user.get("role"),
        "action_type": action_type,
        "description": description,
        "meta": meta or {},
        "created_at": now_text(),
    }

    activities.append(activity)

    # Dosya çok büyümesin diye son 5000 aktivite tutulur.
    activities = activities[-5000:]

    save_activities(activities)


def get_user_activities(user_id: int, limit: int = 50) -> List[Dict[str, Any]]:
    activities = load_activities()

    user_id = int(user_id)

    result = [
        item for item in activities
        if int(item.get("user_id", 0) or 0) == user_id
    ]

    result = sorted(
        result,
        key=lambda x: int(x.get("id", 0) or 0),
        reverse=True,
    )

    return result[:limit]


def get_recent_activities(limit: int = 50) -> List[Dict[str, Any]]:
    activities = load_activities()

    activities = sorted(
        activities,
        key=lambda x: int(x.get("id", 0) or 0),
        reverse=True,
    )

    return activities[:limit]


def get_activity_summary() -> Dict[str, Any]:
    activities = load_activities()
    users = load_users()

    today = today_text()

    price_prediction_count = sum(
        1 for item in activities
        if item.get("action_type") == "price_prediction"
    )

    seller_analysis_count = sum(
        1 for item in activities
        if item.get("action_type") == "seller_analysis"
    )

    map_chat_count = sum(
        1 for item in activities
        if item.get("action_type") == "map_chat"
    )

    today_activity_count = sum(
        1 for item in activities
        if str(item.get("created_at", "")).startswith(today)
    )

    today_registered_count = sum(
        1 for user in users
        if str(user.get("created_at", "")).startswith(today)
    )

    active_user_ids = set()

    for item in activities:
        if item.get("user_id"):
            active_user_ids.add(item.get("user_id"))

    return {
        "total_activities": len(activities),
        "today_activities": today_activity_count,
        "price_prediction_count": price_prediction_count,
        "seller_analysis_count": seller_analysis_count,
        "map_chat_count": map_chat_count,
        "today_registered_count": today_registered_count,
        "active_user_count": len(active_user_ids),
        "recent_activities": get_recent_activities(limit=20),
    }