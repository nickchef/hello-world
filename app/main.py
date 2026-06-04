"""FastAPI 应用：登录、节点管理、订阅分发、fail2ban、静态前端。"""
import base64
import hmac
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, db, fail2ban, security, subscription

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"
STATIC_DIR = WEB_DIR / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    if not config.ADMIN_PASSWORD or not config.USER_PASSWORD:
        print(
            "\n!!!  警告：ADMIN_PASSWORD / USER_PASSWORD 未设置，当前无法登录。\n"
            "     请在 docker-compose.yml 的 environment 中设置这两个密码后重启。\n"
        )
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# --------------------------- 中间件：封禁守卫 ---------------------------
@app.middleware("http")
async def ban_guard(request: Request, call_next):
    ip = fail2ban.get_client_ip(request)
    if fail2ban.is_banned(ip):
        return JSONResponse(
            {"detail": "您的 IP 因多次登录失败已被永久封禁。"},
            status_code=403,
        )
    return await call_next(request)


# --------------------------- 鉴权辅助 ---------------------------
def current_role(request: Request):
    return security.verify_session(request.cookies.get(config.COOKIE_NAME))


def require_admin(request: Request):
    if current_role(request) != "admin":
        raise HTTPException(status_code=401, detail="需要管理员登录")
    return "admin"


def require_user(request: Request):
    role = current_role(request)
    if role not in ("user", "admin"):
        raise HTTPException(status_code=401, detail="需要登录")
    return role


def build_sub_url(request: Request, token: str):
    if config.PUBLIC_BASE_URL:
        base = config.PUBLIC_BASE_URL
    else:
        proto = request.headers.get("x-forwarded-proto") or request.url.scheme
        host = (
            request.headers.get("x-forwarded-host")
            or request.headers.get("host")
            or request.url.netloc
        )
        base = f"{proto}://{host}"
    return f"{base}/sub/{token}"


# --------------------------- 页面 ---------------------------
@app.get("/")
def index(request: Request):
    role = current_role(request)
    if role == "admin":
        return RedirectResponse("/admin", status_code=302)
    if role == "user":
        return RedirectResponse("/user", status_code=302)
    return FileResponse(WEB_DIR / "login.html")


@app.get("/admin")
def admin_page(request: Request):
    if current_role(request) != "admin":
        return RedirectResponse("/", status_code=302)
    return FileResponse(WEB_DIR / "admin.html")


@app.get("/user")
def user_page(request: Request):
    if current_role(request) not in ("user", "admin"):
        return RedirectResponse("/", status_code=302)
    return FileResponse(WEB_DIR / "user.html")


# --------------------------- 登录 / 登出 ---------------------------
class LoginBody(BaseModel):
    password: str


@app.post("/api/login")
def login(body: LoginBody, request: Request):
    ip = fail2ban.get_client_ip(request)  # 封禁的 IP 已被中间件拦下
    role = security.check_password(body.password)
    if role is None:
        result = fail2ban.record_failure(ip)
        if result["banned"]:
            raise HTTPException(status_code=403, detail="错误次数过多，您的 IP 已被永久封禁。")
        raise HTTPException(
            status_code=401,
            detail=f"密码错误，还剩 {result['remaining']} 次机会，之后将永久封禁本 IP。",
        )
    fail2ban.reset_failures(ip)
    token = security.make_session(role)
    resp = JSONResponse({"role": role})
    resp.set_cookie(
        config.COOKIE_NAME,
        token,
        httponly=True,
        samesite="lax",
        secure=config.COOKIE_SECURE,
        max_age=config.SESSION_TTL_HOURS * 3600,
        path="/",
    )
    return resp


@app.post("/api/logout")
def logout():
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(config.COOKIE_NAME, path="/")
    return resp


@app.get("/api/me")
def me(request: Request):
    role = current_role(request)
    if not role:
        raise HTTPException(status_code=401, detail="未登录")
    return {"role": role}


# --------------------------- 订阅分发（令牌保护，无需登录）---------------------------
@app.get("/sub/{token}")
def get_subscription(token: str, request: Request):
    if not hmac.compare_digest(token, db.get_sub_token()):
        raise HTTPException(status_code=404, detail="订阅不存在")
    nodes = db.list_nodes(only_enabled=True)
    content = subscription.build_subscription_b64(nodes)
    title_b64 = base64.b64encode(config.SUB_TITLE.encode("utf-8")).decode("ascii")
    headers = {
        "Profile-Title": "base64:" + title_b64,
        "Profile-Update-Interval": "24",
        "Subscription-Userinfo": "upload=0; download=0; total=0; expire=0",
        "Content-Disposition": f'attachment; filename="{config.SUB_TITLE}.txt"',
        "Cache-Control": "no-store",
    }
    return Response(content=content, media_type="text/plain; charset=utf-8", headers=headers)


# --------------------------- 用户接口 ---------------------------
@app.get("/api/sub-url")
def api_sub_url(request: Request, role: str = Depends(require_user)):
    token = db.get_sub_token()
    return {"url": build_sub_url(request, token), "title": config.SUB_TITLE}


# --------------------------- 管理员：节点 ---------------------------
@app.get("/api/nodes")
def api_list_nodes(role: str = Depends(require_admin)):
    return {"nodes": db.list_nodes()}


class AddNodesBody(BaseModel):
    uris: str  # 一行一个节点链接，支持批量


@app.post("/api/nodes")
def api_add_nodes(body: AddNodesBody, role: str = Depends(require_admin)):
    added = 0
    skipped = []
    for line in body.uris.splitlines():
        line = line.strip()
        if not line:
            continue
        if not subscription.is_supported(line):
            skipped.append(line[:48])
            continue
        db.add_node(subscription.extract_name(line), line)
        added += 1
    return {"added": added, "skipped": skipped}


class UpdateNodeBody(BaseModel):
    name: str | None = None
    enabled: bool | None = None


@app.patch("/api/nodes/{node_id}")
def api_update_node(node_id: int, body: UpdateNodeBody, role: str = Depends(require_admin)):
    db.update_node(node_id, name=body.name, enabled=body.enabled)
    return {"ok": True}


@app.delete("/api/nodes/{node_id}")
def api_delete_node(node_id: int, role: str = Depends(require_admin)):
    db.delete_node(node_id)
    return {"ok": True}


# --------------------------- 管理员：订阅令牌 ---------------------------
@app.get("/api/sub-token")
def api_get_sub_token(request: Request, role: str = Depends(require_admin)):
    token = db.get_sub_token()
    return {"token": token, "url": build_sub_url(request, token)}


@app.post("/api/sub-token/regenerate")
def api_regen_sub_token(request: Request, role: str = Depends(require_admin)):
    token = db.regenerate_sub_token()
    return {"token": token, "url": build_sub_url(request, token)}


# --------------------------- 管理员：fail2ban 封禁 ---------------------------
@app.get("/api/bans")
def api_list_bans(role: str = Depends(require_admin)):
    return {
        "bans": fail2ban.list_bans(),
        "enabled": config.FAIL2BAN_ENABLED,
        "max_retry": config.FAIL2BAN_MAX_RETRY,
        "real_ip_header": config.REAL_IP_HEADER,
    }


class UnbanBody(BaseModel):
    ip: str


@app.post("/api/bans/unban")
def api_unban(body: UnbanBody, role: str = Depends(require_admin)):
    fail2ban.unban(body.ip.strip())
    return {"ok": True}


# --------------------------- 健康检查 ---------------------------
@app.get("/api/health")
def health():
    return {"status": "ok"}
