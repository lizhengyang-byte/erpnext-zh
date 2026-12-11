import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
import { fileURLToPath, URL } from "node:url";

// frappe-ui / Vue 3 前端构建配置
// dev 模式走 Vite proxy 把 /api 转发到 Frappe 站点，避免跨域
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  // 显式 base：对齐 Frappe 静态资源前缀 /assets/erpnext_ai/erpnext_ai/
  // 构建产物经 hooks.py 的 app_include_js/css 以绝对路径挂载到 Desk
  base: "/assets/erpnext_ai/erpnext_ai/",
  build: {
    outDir: "../public/erpnext_ai",
    emptyOutDir: true,
    // 产物名固定（不带 hash），与 hooks.py 里 app_include_js/css 的路径一一对应，
    // 否则带 hash 的文件名会导致 404
    rollupOptions: {
      output: {
        entryFileNames: "js/index.js",
        chunkFileNames: "js/[name].js",
        assetFileNames: "assets/[name][extname]",
      },
    },
  },
  server: {
    proxy: {
      // 开发时把 /api/method 转发到本地 Frappe 站点
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
