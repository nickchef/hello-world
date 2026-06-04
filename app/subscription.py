"""节点链接解析与订阅内容生成。

订阅采用通用格式：把所有启用节点的链接按行拼接后整体 base64 编码，
v2rayN / v2rayNG / Shadowrocket / sing-box / Clash 等绝大多数客户端都能识别。
"""
import base64
from urllib.parse import unquote

SUPPORTED_SCHEMES = (
    "vless://", "vmess://", "trojan://", "ss://", "ssr://",
    "hysteria://", "hysteria2://", "hy2://", "tuic://",
)


def is_supported(uri):
    u = uri.strip().lower()
    return any(u.startswith(s) for s in SUPPORTED_SCHEMES)


def extract_name(uri):
    """从节点链接里取一个展示名：优先用 # 后的备注，其次用主机名。"""
    u = uri.strip()
    if "#" in u:
        name = unquote(u.split("#", 1)[1]).strip()
        if name:
            return name
    try:
        rest = u.split("://", 1)[1]
        hostpart = rest.split("@", 1)[1] if "@" in rest else rest
        host = hostpart.split("?")[0].split("#")[0].split("/")[0].split(":")[0]
        if host:
            return host
    except Exception:
        pass
    return "node"


def build_subscription_b64(nodes):
    lines = [n["uri"].strip() for n in nodes if n.get("enabled")]
    content = "\n".join(lines)
    return base64.b64encode(content.encode("utf-8")).decode("ascii")
