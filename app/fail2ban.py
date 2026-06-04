"""应用层 fail2ban —— 在 Cloudflare 代理后也能按真实 IP 封禁。

为什么自己实现而不是装 fail2ban 守护进程：
- 单容器、零额外进程，更轻量；
- 直接读取 CF-Connecting-IP，天然支持 CF 代理（系统级 fail2ban 默认只看到 CF 的 IP）；
- 永久封禁直接落库，重启不丢。
封禁列表用内存集合缓存，避免每个请求都查库。
"""
import threading

from . import config, db

_lock = threading.Lock()
_ban_cache = None  # set[str] | None；None 表示尚未从库加载


def _ensure_cache():
    global _ban_cache
    if _ban_cache is None:
        with _lock:
            if _ban_cache is None:
                _ban_cache = set(db.all_banned_ips())
    return _ban_cache


def get_client_ip(request):
    """优先取 CF-Connecting-IP（CF 代理后的真实 IP），再退回 XFF，再退回直连 IP。"""
    if config.REAL_IP_HEADER:
        value = request.headers.get(config.REAL_IP_HEADER)
        if value:
            return value.split(",")[0].strip()
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def is_banned(ip):
    if not config.FAIL2BAN_ENABLED:
        return False
    return ip in _ensure_cache()


def record_failure(ip):
    """记一次登录失败，达到阈值则永久封禁。返回状态字典。"""
    if not config.FAIL2BAN_ENABLED:
        return {"fails": 0, "banned": False, "remaining": config.FAIL2BAN_MAX_RETRY}
    fails = db.bump_attempt(ip)
    banned = False
    if fails >= config.FAIL2BAN_MAX_RETRY:
        db.add_ban(ip, f"连续 {fails} 次登录失败，已永久封禁")
        _ensure_cache().add(ip)
        banned = True
    return {"fails": fails, "banned": banned, "remaining": max(0, config.FAIL2BAN_MAX_RETRY - fails)}


def reset_failures(ip):
    db.clear_attempt(ip)


def list_bans():
    return db.list_bans()


def unban(ip):
    db.remove_ban(ip)
    _ensure_cache().discard(ip)
