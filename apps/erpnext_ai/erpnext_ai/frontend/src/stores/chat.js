import { defineStore } from "pinia";
import { conversation, agent } from "@/api";

// 会话与对话状态：管理会话列表、当前会话、消息历史、发送状态
export const useChatStore = defineStore("chat", {
  state: () => ({
    conversations: [], // 会话列表 [{ conversation_id, title, status, updated_at }]
    currentId: null, // 当前会话 id
    messages: [], // 当前会话消息 [{ id, role, content, tool_calls, created_at }]
    loading: false, // 是否正在等待 agent.run 返回
    error: null, // 最近一次错误（{ code, message }）
    filter: "active", // 会话列表筛选：active / archived / all
  }),

  getters: {
    currentConversation: (s) => s.conversations.find((c) => c.conversation_id === s.currentId) || null,
  },

  actions: {
    // 拉取会话列表（契约 §1.2）
    async fetchConversations(status = "active") {
      this.filter = status;
      const data = await conversation.list(status);
      this.conversations = data.conversations || [];
    },

    // 新建会话（契约 §1.1），返回新会话 id
    async createConversation(title) {
      const data = await conversation.create("default", title);
      await this.fetchConversations("active");
      this.currentId = data.conversation_id;
      this.messages = [];
      return data.conversation_id;
    },

    // 加载会话历史（契约 §1.3）
    async loadHistory(conversationId) {
      this.currentId = conversationId;
      this.messages = [];
      const data = await conversation.history(conversationId);
      this.messages = data.messages || [];
    },

    // 归档会话
    async archiveConversation(conversationId) {
      await conversation.archive(conversationId);
      await this.fetchConversations(this.filter);
      if (this.currentId === conversationId) {
        this.messages = [];
        this.currentId = null;
      }
    },

    // 取消归档
    async unarchiveConversation(conversationId) {
      await conversation.unarchive(conversationId);
      await this.fetchConversations(this.filter);
    },

    // 重命名会话
    async renameConversation(conversationId, title) {
      await conversation.rename(conversationId, title);
      await this.fetchConversations(this.filter);
    },

    // 删除会话
    async deleteConversation(conversationId) {
      await conversation.delete(conversationId);
      await this.fetchConversations(this.filter);
      if (this.currentId === conversationId) {
        this.messages = [];
        this.currentId = null;
      }
    },

    // 发送消息（契约 §2.1 非流式闭环）
    async sendMessage(text) {
      if (!text || !text.trim()) return;
      // 本地先乐观追加用户消息
      this.messages.push({ id: `local-${Date.now()}`, role: "user", content: text.trim(), tool_calls: [], created_at: null });
      this.loading = true;
      this.error = null;
      try {
        const data = await agent.run(this.currentId, text.trim());
        // assistant 回复 + 任务/工具调用结果
        this.messages.push({
          id: data.message_id,
          role: "assistant",
          content: data.reply,
          tool_calls: data.tool_calls || [],
          tasks: data.tasks || [],
          created_at: null,
        });
      } catch (e) {
        this.error = { code: e.code || "UNKNOWN", message: e.message };
      } finally {
        this.loading = false;
      }
    },
  },
});
