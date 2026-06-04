// ---------------- 订阅令牌 ----------------
async function loadSubToken() {
  const data = await api("GET", "/api/sub-token");
  document.getElementById("subUrl").value = data.url;
}
function copySub() { copyText(document.getElementById("subUrl").value); }
async function regenToken() {
  if (!confirm("重置后旧订阅链接立即失效，所有用户需重新导入。确定？")) return;
  const data = await api("POST", "/api/sub-token/regenerate");
  document.getElementById("subUrl").value = data.url;
  toast("订阅令牌已重置");
}

// ---------------- 节点 ----------------
async function loadNodes() {
  const data = await api("GET", "/api/nodes");
  const nodes = data.nodes || [];
  const tbody = document.getElementById("nodeRows");
  document.getElementById("nodeCount").textContent = nodes.length ? `(${nodes.length})` : "";
  document.getElementById("noNodes").style.display = nodes.length ? "none" : "block";
  tbody.innerHTML = "";
  for (const n of nodes) {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><span class="node-name" data-id="${n.id}" title="点击重命名">${escapeHtml(n.name)}</span></td>
      <td class="mono muted" style="max-width:280px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${escapeHtml(n.uri)}">${escapeHtml(n.uri)}</td>
      <td>
        <label class="switch">
          <input type="checkbox" ${n.enabled ? "checked" : ""} onchange="toggleNode(${n.id}, this.checked)">
          <span class="slider"></span>
        </label>
      </td>
      <td><button class="btn small danger" onclick="delNode(${n.id}, '${escapeHtml(n.name).replace(/'/g, "\\'")}')">删除</button></td>`;
    tbody.appendChild(tr);
  }
  document.querySelectorAll(".node-name").forEach((el) => {
    el.style.cursor = "pointer";
    el.addEventListener("click", () => renameNode(el.dataset.id, el.textContent));
  });
}

async function addNodes() {
  const ta = document.getElementById("newNodes");
  const uris = ta.value.trim();
  if (!uris) { toast("请先粘贴节点链接"); return; }
  const btn = document.getElementById("addBtn");
  btn.disabled = true; btn.textContent = "添加中...";
  try {
    const res = await api("POST", "/api/nodes", { uris });
    ta.value = "";
    let msg = `成功添加 ${res.added} 个节点`;
    if (res.skipped && res.skipped.length) msg += `，跳过 ${res.skipped.length} 个无法识别的`;
    toast(msg);
    await loadNodes();
  } catch (e) {
    toast(e.message);
  } finally {
    btn.disabled = false; btn.textContent = "添加到订阅";
  }
}

async function toggleNode(id, enabled) {
  await api("PATCH", `/api/nodes/${id}`, { enabled });
  toast(enabled ? "已启用" : "已停用");
}

async function renameNode(id, current) {
  const name = prompt("重命名节点：", current);
  if (name === null || name.trim() === "" || name === current) return;
  await api("PATCH", `/api/nodes/${id}`, { name: name.trim() });
  toast("已重命名");
  await loadNodes();
}

async function delNode(id, name) {
  if (!confirm(`删除节点「${name}」？`)) return;
  await api("DELETE", `/api/nodes/${id}`);
  toast("已删除");
  await loadNodes();
}

// ---------------- fail2ban ----------------
async function loadBans() {
  const data = await api("GET", "/api/bans");
  const status = data.enabled ? "已启用" : "已关闭";
  document.getElementById("f2bHint").innerHTML =
    `状态：<b>${status}</b> · 连续输错 <b>${data.max_retry}</b> 次永久封禁 · 真实 IP 取自 <span class="mono">${escapeHtml(data.real_ip_header || "直连")}</span>`;
  const bans = data.bans || [];
  document.getElementById("noBans").style.display = bans.length ? "none" : "block";
  const tbody = document.getElementById("banRows");
  tbody.innerHTML = "";
  for (const b of bans) {
    const tr = document.createElement("tr");
    const when = (b.banned_at || "").replace("T", " ").slice(0, 19);
    tr.innerHTML = `
      <td class="mono">${escapeHtml(b.ip)}</td>
      <td class="muted">${escapeHtml(when)}</td>
      <td class="muted">${escapeHtml(b.reason || "")}</td>
      <td><button class="btn small secondary" onclick="unban('${escapeHtml(b.ip).replace(/'/g, "\\'")}')">解封</button></td>`;
    tbody.appendChild(tr);
  }
}

async function unban(ip) {
  await api("POST", "/api/bans/unban", { ip });
  toast("已解封 " + ip);
  await loadBans();
}

// ---------------- 初始化 ----------------
(async function init() {
  try {
    await loadSubToken();
    await loadNodes();
    await loadBans();
  } catch (e) {
    toast(e.message);
  }
})();
