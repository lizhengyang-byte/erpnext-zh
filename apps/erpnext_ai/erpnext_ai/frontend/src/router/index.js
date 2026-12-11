import { createRouter, createWebHashHistory } from "vue-router";

// 面板路由：对话 / 任务树 / 运行日志 / 数字人
// 数字人可独立成对外页面（website_route_rules），此处先并入面板路由
const routes = [
  { path: "/", redirect: "/chat" },
  { path: "/chat", name: "chat", component: () => import("@/views/ChatView.vue"), meta: { title: "对话" } },
  { path: "/tasks", name: "tasks", component: () => import("@/views/TaskView.vue"), meta: { title: "任务规划" } },
  { path: "/logs", name: "logs", component: () => import("@/views/LogView.vue"), meta: { title: "运行日志" } },
  { path: "/digital-human", name: "digital-human", component: () => import("@/views/DigitalHumanView.vue"), meta: { title: "数字人" } },
];

const router = createRouter({
  // 用 hash 路由，保证在 Frappe 静态资源子路径（/assets/erpnext_ai/...）下也能正常跳转
  history: createWebHashHistory(),
  routes,
});

export default router;
