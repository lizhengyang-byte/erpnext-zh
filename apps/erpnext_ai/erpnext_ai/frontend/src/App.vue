<script setup>
// App 根组件：顶部导航 + 视图路由，UI 风格对齐 ERPNext（蓝主色 + 简洁）。
import { useChatStore } from "@/stores/chat";

const chat = useChatStore();

const navItems = [
  { path: "/chat", label: "对话" },
  { path: "/tasks", label: "任务规划" },
  { path: "/logs", label: "运行日志" },
  { path: "/digital-human", label: "数字人" },
];
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <span class="brand">✨ ERPNext AI 智能体</span>
      <nav>
        <router-link
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="nav-link"
          active-class="active"
        >
          {{ item.label }}
        </router-link>
      </nav>
    </header>
    <main class="content">
      <router-view />
    </main>
  </div>
</template>

<style>
/* 全局变量：对齐 ERPNext 常见配色 */
:root {
  --primary: #2490ef;
  --text-color: #334155;
  --text-muted: #94a3b8;
  --border-color: #e2e8f0;
  --bg-white: #ffffff;
  --bg-gray: #f1f5f9;
  --bg-light: #f8fafc;
  --bg-blue: #eaf3ff;
  --danger: #ef4444;
}
* {
  box-sizing: border-box;
}
html,
body,
#app {
  height: 100%;
  margin: 0;
  font-family: -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
  color: var(--text-color);
}
</style>

<style scoped>
.app-shell {
  display: flex;
  flex-direction: column;
  height: 100%;
}
.topbar {
  display: flex;
  align-items: center;
  gap: 24px;
  padding: 0 16px;
  height: 48px;
  background: var(--bg-white);
  border-bottom: 1px solid var(--border-color);
}
.brand {
  font-weight: 600;
  font-size: 15px;
}
nav {
  display: flex;
  gap: 4px;
  height: 100%;
}
.nav-link {
  display: flex;
  align-items: center;
  padding: 0 14px;
  font-size: 14px;
  color: var(--text-muted);
  text-decoration: none;
  border-bottom: 2px solid transparent;
}
.nav-link:hover {
  color: var(--text-color);
}
.nav-link.active {
  color: var(--primary);
  border-bottom-color: var(--primary);
}
.content {
  flex: 1;
  overflow: hidden;
}
</style>
