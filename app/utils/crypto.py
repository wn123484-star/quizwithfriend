import base64
import hashlib
import re
import unicodedata
from cryptography.fernet import Fernet, InvalidToken


def _build_fernet(secret_key):
    raw = hashlib.sha256(str(secret_key or "fallback-secret").encode("utf-8")).digest()
    fernet_key = base64.urlsafe_b64encode(raw)
    return Fernet(fernet_key)


def encrypt_secret(plain_text, secret_key):
    f = _build_fernet(secret_key)
    return f.encrypt(str(plain_text).encode("utf-8")).decode("utf-8")


def decrypt_secret(cipher_text, secret_key):
    if not cipher_text:
        return ""
    f = _build_fernet(secret_key)
    try:
        return f.decrypt(str(cipher_text).encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError, TypeError):
        return ""


def mask_api_key(api_key):
    clean = str(api_key or "").strip()
    if len(clean) <= 10:
        return "••••••"
    return f"{clean[:6]}•••••{clean[-4:]}"


def sha256_text(text):
    return hashlib.sha256(str(text or "").encode("utf-8")).hexdigest()


def normalize_question_text(text):
    return " ".join(str(text or "").strip().lower().split())


def slugify_vi(text):
    s = unicodedata.normalize("NFD", str(text or ""))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.replace("đ", "d").replace("Đ", "D").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "khac"
