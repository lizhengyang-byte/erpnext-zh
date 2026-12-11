// 统一 API 客户端：封装对 erpnext_ai.api.* 的调用。
// 走 Frappe 标准方法：优先 frappe.call，生产环境随 ERPNext 自带 frappe 全局对象；
// 开发/独立构建时回退到 fetch + 会话 Cookie。
// 响应统一信封 { ok, data, error }，错误码见契约 §8。

const BASE = "/api/method/erpnext_ai.api";

// 错误码 → 中文提示（契约 §8）
export const ERROR_MESSAGES = {
  CONV_NOT_FOUND: "会话不存在",
  PROFILE_INVALID: "智能体配置无效",
  TOOL_NOT_ALLOWED: "工具不在白名单",
  APPROVAL_REQUIRED: "需人工审批",
  LLM_ERROR: "大模型调用失败",
  PERMISSION_DENIED: "权限不足",
  TASK_NOT_FOUND: "任务不存在",
  MEM_NOT_FOUND: "记忆不存在",
  INVALID: "请求参数不合法",
};

// 判断是否在 Frappe 环境中（有全局 frappe.call）
function hasFrappe() {
  return typeof window !== "undefined" && window.frappe && typeof window.frappe.call === "function";
}

// 读取 CSRF token：优先 frappe 全局对象，其次父窗口（iframe 内嵌 Desk），
// 最后回退到后端 GET 接口（config.csrf），并缓存。
let _csrfToken = null;
async function getCsrfToken() {
  if (_csrfToken) return _csrfToken;
  if (typeof window !== "undefined") {
    if (window.frappe && window.frappe.csrf_token) {
      _csrfToken = window.frappe.csrf_token;
      return _csrfToken;
    }
    if (window.parent && window.parent !== window && window.parent.frappe && window.parent.frappe.csrf_token) {
      _csrfToken = window.parent.frappe.csrf_token;
      return _csrfToken;
    }
  }
  try {
    const res = await fetch("/api/method/erpnext_ai.api.config.csrf", { credentials: "same-origin" });
    const payload = await res.json();
    _csrfToken = payload.message?.csrf_token || payload.message?.data?.csrf_token || null;
  } catch (e) {
    _csrfToken = null;
  }
  return _csrfToken;
}

// 用 fetch 走 REST（带会话 Cookie 与 CSRF 头，同源无需显式处理 sid）
async function fetchJSON(method, url, body) {
  const headers = { "Content-Type": "application/json", Accept: "application/json" };
  if (method !== "GET") {
    const token = await getCsrfToken();
    if (token) headers["X-Frappe-CSRF-Token"] = token;
  }
  const res = await fetch(url, {
    method,
    headers,
    credentials: "same-origin",
    body: body ? JSON.stringify(body) : undefined,
  });
  // Frappe 返回的 message 就是信封
  const payload = await res.json();
  return payload.message ?? payload;
}

// 核心调用：根据环境选择 frappe.call 或 fetch，并统一抛出带中文提示的错误
export async function apiCall(method, args = {}) {
  let envelope;
  if (hasFrappe()) {
    envelope = await window.frappe.call({ method, args });
  } else {
    const url = `${BASE}.${method}`;
    envelope = await fetchJSON("POST", url, args);
  }

  if (!envelope || envelope.ok !== true) {
    const err = envelope?.error || { code: "UNKNOWN", message: "请求失败" };
    const message = ERROR_MESSAGES[err.code] || err.message || "请求失败";
    throw Object.assign(new Error(message), { code: err.code, detail: err });
  }
  return envelope.data;
}

// 便捷方法：直接对应契约各端点
export const conversation = {
  create: (agent_profile = "default", title) => apiCall("conversation.create", { agent_profile, title }),
  list: (status = "active") => apiCall("conversation.list", { status }),
  history: (conversation_id) => apiCall("conversation.history", { conversation_id }),
  archive: (conversation_id) => apiCall("conversation.archive", { conversation_id }),
  unarchive: (conversation_id) => apiCall("conversation.unarchive", { conversation_id }),
  rename: (conversation_id, title) => apiCall("conversation.rename", { conversation_id, title }),
  delete: (conversation_id) => apiCall("conversation.delete", { conversation_id }),
};

export const agent = {
  run: (conversation_id, message) => apiCall("agent.run", { conversation_id, message }),
  approve: (task_id, approved = true) => apiCall("agent.approve", { task_id, approved }),
};

export const task = {
  tree: (conversation_id) => apiCall("task.tree", { conversation_id }),
  get: (task_id) => apiCall("task.get", { task_id }),
};

export const log = {
  list: (params = {}) => apiCall("log.list", params),
};

export const config = {
  get: (agent_profile = "default") => apiCall("config.get", { agent_profile }),
  tools: () => apiCall("config.tools"),
  csrf: () => apiCall("config.csrf"),
};

export const memory = {
  list: (params = {}) => apiCall("memory.list", params),
  delete: (memory_id) => apiCall("memory.delete", { memory_id }),
};

export const digitalHuman = {
  config: () => apiCall("digital_human.config"),
};
