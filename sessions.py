"""
登入工作階段（token）

原本 token 只存在伺服器記憶體的 dict 裡，只要伺服器重新啟動（uvicorn --reload 偵測到 .py 修改、
git pull 更新程式、手動重開）就全部消失，瀏覽器裡還留著的舊 token 就會一直被判定「登入工作階段已失效」。

現在改成「簽章 token」：使用者資訊與到期時間直接寫在 token 裡，再用伺服器密鑰做 HMAC 簽章。
伺服器只要驗證簽章與到期時間即可，不需要記憶體保存，因此重新啟動後登入仍然有效。
- 密鑰：優先使用 .env 的 SESSION_SECRET；沒有設定時，從 DATABASE_URL 推導出一把固定密鑰
  （DATABASE_URL 本身就是機密，不會外流；推導後的值也不會出現在 token 裡）。
- 有效期限：7 天。
- 登出：把 token 放進撤銷清單（記憶體）；token 本身 7 天後也會自然失效。
函式介面（create_session / get_session / revoke_session）與原本相同，其他模組不需修改。
"""
import base64
import hashlib
import hmac
import json
import os
import time
from typing import Optional

from dotenv import load_dotenv

load_dotenv()

SESSION_TTL_SECONDS = 7 * 24 * 60 * 60

_secret_source = os.getenv("SESSION_SECRET") or ("ncnu-session:" + (os.getenv("DATABASE_URL") or "dev"))
_SECRET = hashlib.sha256(_secret_source.encode("utf-8")).digest()

_revoked: set[str] = set()


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(payload: str) -> str:
    return _b64encode(hmac.new(_SECRET, payload.encode("ascii"), hashlib.sha256).digest())


def create_session(user: dict) -> str:
    data = {
        "user_id": user["user_id"],
        "role": user["role"],
        "full_name": user.get("full_name"),
        "username": user.get("username"),
        "exp": int(time.time()) + SESSION_TTL_SECONDS,
    }
    payload = _b64encode(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    return f"{payload}.{_sign(payload)}"


def get_session(token: str) -> Optional[dict[str, int | str]]:
    if not token or token in _revoked or token.count(".") != 1:
        return None
    payload, signature = token.split(".")
    if not hmac.compare_digest(signature, _sign(payload)):
        return None
    try:
        data = json.loads(_b64decode(payload))
    except (ValueError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict) or data.get("exp", 0) < time.time():
        return None
    return {
        "user_id": data["user_id"],
        "role": data["role"],
        "full_name": data.get("full_name"),
        "username": data.get("username"),
    }


def revoke_session(token: str) -> None:
    if token:
        _revoked.add(token)
