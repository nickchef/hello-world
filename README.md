# VPN 订阅管理 · hello-world

一个**轻量**的自托管 VPN 订阅面板：管理员一键把 `vless://` 等节点链接汇成订阅，用户登录后按设备一键导入到客户端。单容器、Docker 一键部署，自带 Cloudflare 代理后可用的 fail2ban。

## ✨ 功能

- **Docker 一键部署**，单容器（FastAPI + SQLite），镜像小、依赖少。
- **全局密码登录**，分**管理员 / 普通用户**两个角色，密码写在 `docker-compose.yml` 里。
- **fail2ban（默认启用，CF 代理后生效）**：按 `CF-Connecting-IP` 识别真实来源，连续输错 **5 次永久封禁** 该 IP。
- **节点管理**：粘贴 `vless://` 链接（支持批量、自动取备注名）一键加入订阅，可重命名 / 启停 / 删除。
- **用户端指引**：四端（Windows / macOS / iPhone / Android）客户端下载 + **一键导入**，不支持唤起的客户端给“复制链接 + 图文步骤”。

## 🚀 快速开始

```bash
git clone https://github.com/nickchef/hello-world.git
cd hello-world

# 1) 改密码：编辑 docker-compose.yml，替换 ADMIN_PASSWORD / USER_PASSWORD
# 2) 启动
docker compose up -d --build
```

浏览器打开 `http://服务器IP:8080`：
- 用 **管理员密码** 登录 → 添加节点、拿到订阅链接、看封禁列表。
- 用 **用户密码** 登录 → 下载客户端并一键导入。

> 数据（节点、令牌、封禁）持久化在 `./data`，删容器不丢。

## ⚙️ 配置（`docker-compose.yml` 的 `environment`）

| 变量 | 默认 | 说明 |
|---|---|---|
| `ADMIN_PASSWORD` | — | **必填**，管理员密码 |
| `USER_PASSWORD` | — | **必填**，普通用户密码 |
| `SUB_TITLE` | `My VPN` | 客户端里显示的订阅名 |
| `FAIL2BAN_ENABLED` | `true` | 是否启用 fail2ban |
| `FAIL2BAN_MAX_RETRY` | `5` | 连续输错几次后永久封禁 |
| `REAL_IP_HEADER` | `CF-Connecting-IP` | 取真实 IP 的请求头；非 CF 可设 `X-Forwarded-For` |
| `SECRET_KEY` | 自动生成 | 会话签名密钥，留空则生成并持久化 |
| `SESSION_TTL_HOURS` | `168` | 登录有效期（小时） |
| `COOKIE_SECURE` | `false` | 仅走 HTTPS 时设 `true` |
| `PUBLIC_BASE_URL` | 自动推断 | 强制订阅链接使用的对外域名，如 `https://sub.example.com` |

## ☁️ 配合 Cloudflare

1. 把域名解析到服务器并开启橙色云（代理）。
2. 程序默认从 `CF-Connecting-IP` 取真实 IP，fail2ban 才不会误封 CF 节点。
3. **强烈建议**用防火墙只放行 [Cloudflare 官方 IP 段](https://www.cloudflare.com/ips/) 访问源站，防止有人绕过 CF 直连并伪造 `CF-Connecting-IP`。
4. 走 HTTPS 时把 `COOKIE_SECURE` 设为 `true`。

## 🛡️ fail2ban 说明

不依赖系统 `fail2ban` 守护进程，而是在应用层实现——这样单容器即可工作，且在 CF 代理后能正确按真实客户端 IP 计数。失败计数和封禁列表都落库（`/data`），**永久封禁**，重启不丢；管理员可在后台手动解封。

## 📁 结构

```
app/            FastAPI 后端
  main.py         路由、中间件、鉴权
  config.py       环境变量配置
  db.py           SQLite（设置/节点/失败计数/封禁）
  security.py     会话签名 + 密码校验
  fail2ban.py     真实 IP 提取 + 封禁逻辑
  subscription.py 节点解析 + 订阅生成
web/            纯静态前端（登录 / 管理员 / 用户）
Dockerfile / docker-compose.yml
```

## 🧰 客户端与一键导入支持

| 平台 | 推荐客户端 | 一键导入 |
|---|---|---|
| Windows | Clash Verge Rev / Hiddify / sing-box | ✅ |
| Windows | v2rayN | 复制链接 |
| macOS | Clash Verge Rev / Hiddify / sing-box | ✅ |
| macOS | V2rayU | 复制链接 |
| iPhone | Shadowrocket / Streisand / sing-box / Hiddify | ✅ |
| Android | sing-box / Hiddify | ✅ |
| Android | v2rayNG | 复制链接 |

## ⚠️ 免责声明

本项目仅为自建节点的订阅管理工具，不提供任何节点。请在所在地法律允许的范围内使用。
