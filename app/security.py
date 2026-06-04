"""会话令牌签名 + 密码校验（全部标准库，零额外依赖）。

会话令牌格式：base64url("role:exp:hmac_sha256(secret, 'role:exp')")
无状态、可校验、带过期时间，不需要服务端会话表。
"""
import base64
import hashlib
import hmac
import time

from . import config, db


def _secret():
    return db.get_secret().encode()


def make_session(role):
    exp = int(time.time()) + config.SESSION_TTL_HOURS * 3600
    payload = f"{role}:{exp}"
    sig = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
    raw = f"{payload}:{sig}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def verify_session(token):
    if not token:
        return None
    try:
        raw = base64.urlsafe_b64decode(token.encode()).decode()
        role, exp_str, sig = raw.rsplit(":", 2)
        exp = int(exp_str)
    except Exception:
        return None
    if role not in ("admin", "user"):
        return None
    payload = f"{role}:{exp}"
    expected = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        return None
    if time.time() > exp:
        return None
    return role


def check_password(password):
    """返回 'admin' / 'user' / None（恒定时间比较，避免计时侧信道）。"""
    if config.ADMIN_PASSWORD and hmac.compare_digest(password, config.ADMIN_PASSWORD):
        return "admin"
    if config.USER_PASSWORD and hmac.compare_digest(password, config.USER_PASSWORD):
        return "user"
    return None
