let SUB_URL = "";
let TITLE = "hello world";

// ---------------- 客户端清单（四端齐备）----------------
// scheme 非空 => 支持一键唤起导入；为 null => 只能复制链接手动添加
const CLIENTS = [
  // —— 桌面 ——
  { name: "Clash Verge Rev", platforms: ["windows", "mac"], free: true, scheme: "clash",
    desc: "界面友好的 Clash 客户端，支持一键导入。",
    download: "https://github.com/clash-verge-rev/clash-verge-rev/releases" },
  { name: "Hiddify", platforms: ["windows", "mac", "android", "ios"], free: true, scheme: "hiddify",
    desc: "全平台、开箱即用，支持一键导入。",
    download: "https://github.com/hiddify/hiddify-app/releases" },
  { name: "sing-box (SFM / SFW)", platforms: ["mac", "windows"], free: true, scheme: "singbox",
    desc: "官方内核客户端，支持一键导入。",
    download: "https://github.com/SagerNet/sing-box/releases" },
  { name: "v2rayN", platforms: ["windows"], free: true, scheme: null,
    desc: "Windows 经典客户端。导入方式：复制链接后，在『订阅』里点添加并粘贴。",
    download: "https://github.com/2dust/v2rayN/releases" },
  { name: "V2rayU", platforms: ["mac"], free: true, scheme: null,
    desc: "macOS 客户端。导入方式：复制链接后，在『订阅』里粘贴。",
    download: "https://github.com/yanue/V2rayU/releases" },

  // —— iPhone / iPad ——
  { name: "Shadowrocket（小火箭）", platforms: ["ios"], free: false, scheme: "shadowrocket",
    desc: "iOS 最流行（付费），支持一键导入。需非中国区 Apple ID。",
    download: "https://apps.apple.com/app/shadowrocket/id932747118" },
  { name: "Streisand", platforms: ["ios"], free: true, scheme: "streisand",
    desc: "iOS 免费客户端，支持一键导入。",
    download: "https://apps.apple.com/app/streisand/id6450534064" },
  { name: "sing-box (SFI)", platforms: ["ios"], free: true, scheme: "singbox",
    desc: "官方免费客户端，支持一键导入。",
    download: "https://apps.apple.com/app/sing-box/id6451272673" },

  // —— Android ——
  { name: "sing-box (SFA)", platforms: ["android"], free: true, scheme: "singbox",
    desc: "官方免费客户端，支持一键导入。",
    download: "https://github.com/SagerNet/sing-box/releases" },
  { name: "v2rayNG", platforms: ["android"], free: true, scheme: null,
    desc: "安卓最流行客户端。导入方式：复制链接后，在『订阅设置』里点 + 粘贴并更新。",
    download: "https://github.com/2dust/v2rayNG/releases" },
];

const PLATFORMS = [
  { id: "windows", label: "Windows" },
  { id: "mac", label: "macOS" },
  { id: "ios", label: "iPhone / iPad" },
  { id: "android", label: "Android" },
];

// ---------------- deep-link 生成 ----------------
function buildScheme(kind) {
  const url = SUB_URL;
  const enc = encodeURIComponent(url);
  const name = encodeURIComponent(TITLE);
  switch (kind) {
    case "singbox":      return `sing-box://import-remote-profile?url=${enc}#${name}`;
    case "shadowrocket": return `sub://${btoa(url)}`;
    case "clash":        return `clash://install-config?url=${enc}&name=${name}`;
    case "hiddify":      return `hiddify://import/${url}`;
    case "streisand":    return `streisand://import/${url}`;
    default:             return null;
  }
}

// ---------------- 平台检测 ----------------
function detectPlatform() {
  const ua = navigator.userAgent || "";
  const plat = navigator.platform || "";
  if (/iPhone|iPad|iPod/.test(ua) || (plat === "MacIntel" && navigator.maxTouchPoints > 1)) return "ios";
  if (/Android/.test(ua)) return "android";
  if (/Mac/.test(plat) || /Mac OS X/.test(ua)) return "mac";
  return "windows";
}

// ---------------- 渲染 ----------------
function renderTabs(active) {
  const el = document.getElementById("tabs");
  el.innerHTML = "";
  for (const p of PLATFORMS) {
    const t = document.createElement("div");
    t.className = "tab" + (p.id === active ? " active" : "");
    t.textContent = p.label;
    t.addEventListener("click", () => { renderTabs(p.id); renderClients(p.id); });
    el.appendChild(t);
  }
}

function renderClients(platform) {
  const wrap = document.getElementById("clients");
  wrap.innerHTML = "";
  const list = CLIENTS
    .filter((c) => c.platforms.includes(platform))
    .sort((a, b) => (a.scheme ? 0 : 1) - (b.scheme ? 0 : 1)); // 一键导入的排前面

  for (const c of list) {
    const scheme = c.scheme ? buildScheme(c.scheme) : null;
    const card = document.createElement("div");
    card.className = "client";

    const head = document.createElement("div");
    head.className = "head";
    const nm = document.createElement("div");
    nm.className = "name";
    nm.textContent = c.name;
    const pills = document.createElement("div");
    pills.innerHTML =
      `<span class="pill ${c.free ? "" : "gray"}">${c.free ? "免费" : "付费"}</span> ` +
      (scheme ? `<span class="pill">支持一键导入</span>` : `<span class="pill gray">复制链接</span>`);
    head.appendChild(nm);
    head.appendChild(pills);

    const desc = document.createElement("div");
    desc.className = "desc";
    desc.textContent = c.desc;

    const actions = document.createElement("div");
    actions.className = "actions";

    const dl = document.createElement("a");
    dl.className = "btn secondary small";
    dl.href = c.download;
    dl.target = "_blank";
    dl.rel = "noopener";
    dl.textContent = "下载";
    actions.appendChild(dl);

    if (scheme) {
      const imp = document.createElement("a");
      imp.className = "btn small";
      imp.href = scheme;
      imp.textContent = "一键导入";
      actions.appendChild(imp);
    }

    const cp = document.createElement("button");
    cp.className = "btn secondary small";
    cp.textContent = "复制链接";
    cp.addEventListener("click", () => copyText(SUB_URL));
    actions.appendChild(cp);

    card.appendChild(head);
    card.appendChild(desc);
    card.appendChild(actions);
    wrap.appendChild(card);
  }
}

function copySub() { copyText(document.getElementById("subUrl").value); }

// ---------------- 初始化 ----------------
(async function init() {
  try {
    const data = await api("GET", "/api/sub-url");
    SUB_URL = data.url;
    TITLE = data.title || "hello world";
    document.getElementById("subUrl").value = SUB_URL;
    const p = detectPlatform();
    renderTabs(p);
    renderClients(p);
  } catch (e) {
    toast(e.message);
  }
})();
