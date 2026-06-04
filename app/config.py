"""运行时配置，全部来自环境变量（docker-compose.yml 中设置）。"""
import os


def _bool(value, default=False):
    if value is None:
        return default
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _int(value, default):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


# ---- 登录密码（全局唯一，分管理员 / 普通用户）----
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "").strip()
USER_PASSWORD = os.environ.get("USER_PASSWORD", "").strip()

# ---- 会话 ----
SECRET_KEY = os.environ.get("SECRET_KEY", "").strip()
SESSION_TTL_HOURS = _int(os.environ.get("SESSION_TTL_HOURS"), 168)
COOKIE_NAME = "vsub_session"
COOKIE_SECURE = _bool(os.environ.get("COOKIE_SECURE"), False)

# ---- 存储 ----
DB_PATH = os.environ.get("DB_PATH", "/data/app.db").strip() or "/data/app.db"

# ---- 订阅 ----
SUB_TITLE = os.environ.get("SUB_TITLE", "hello world").strip() or "hello world"
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")

# ---- fail2ban（默认启用，CF 代理后按真实 IP 计数）----
FAIL2BAN_ENABLED = _bool(os.environ.get("FAIL2BAN_ENABLED"), True)
FAIL2BAN_MAX_RETRY = _int(os.environ.get("FAIL2BAN_MAX_RETRY"), 5)
# Cloudflare 通过 CF-Connecting-IP 传递真实客户端 IP；非 CF 环境可改为 X-Forwarded-For
REAL_IP_HEADER = os.environ.get("REAL_IP_HEADER", "CF-Connecting-IP").strip()
