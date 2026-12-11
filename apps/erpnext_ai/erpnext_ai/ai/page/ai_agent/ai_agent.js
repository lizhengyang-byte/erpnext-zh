// AI 智能体 Desk 页面：以 iframe 内嵌独立构建的 Vue SPA，
// 让对话界面在 Frappe Desk 内原生呈现，同时保留左侧侧边栏与页面标题。
// SPA 构建产物位于 public/erpnext_ai/index.html（见 frontend/vite.config.js）。
frappe.pages["ai-agent"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("AI 智能体"),
		single_column: true,
	});

	// 清空主区域并铺满 iframe；SPA 内部用 hash 路由（#/chat 等）。
	$(page.main)
		.addClass("p-0")
		.html(
			`<iframe
				src="/assets/erpnext_ai/erpnext_ai/index.html"
				title="${__("AI 智能体")}"
				style="width:100%;height:calc(100vh - 100px);border:none;display:block;"
			></iframe>`
		);
};
