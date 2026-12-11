import { defineStore } from "pinia";
import { task, log, config, memory, digitalHuman } from "@/api";

// 面板通用数据：任务树、运行日志、配置、记忆、数字人配置
export const usePanelStore = defineStore("panel", {
  state: () => ({
    taskTree: [], // 任务树（契约 §3.1）
    taskDetail: null, // 任务详情（契约 §3.2）
    logs: [], // 运行日志（契约 §4.1）
    agentConfig: null, // 智能体配置（契约 §5.1）
    tools: [], // 可用工具清单（契约 §5.2）
    memories: [], // 记忆列表（契约 §6.1）
    humanConfig: null, // 数字人配置（契约 §7.1）
    loading: false,
  }),

  actions: {
    // 任务树
    async fetchTaskTree(conversationId) {
      const data = await task.tree(conversationId);
      this.taskTree = data.tasks || [];
    },
    async fetchTaskDetail(taskId) {
      this.taskDetail = await task.get(taskId);
    },
    // 运行日志
    async fetchLogs(params = {}) {
      const data = await log.list(params);
      this.logs = data.logs || [];
    },
    // 配置与工具
    async fetchConfig(profile = "default") {
      this.agentConfig = await config.get(profile);
    },
    async fetchTools() {
      const data = await config.tools();
      this.tools = data.tools || [];
    },
    // 记忆
    async fetchMemories(params = {}) {
      const data = await memory.list(params);
      this.memories = data.memories || [];
    },
    async deleteMemory(memoryId) {
      await memory.delete(memoryId);
      this.memories = this.memories.filter((m) => m.id !== memoryId);
    },
    // 数字人
    async fetchHumanConfig() {
      this.humanConfig = await digitalHuman.config();
    },
  },
});
