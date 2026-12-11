<script setup>
// 对话面板：会话列表 + 消息流 + 输入框。
// 先对接 conversation.create / conversation.history / agent.run 非流式闭环；
// SSE 流式（agent.run_stream）预留接口，后续阶段接入。
import { ref, onMounted } from "vue";
import { useChatStore } from "@/stores/chat";

const chat = useChatStore();
const draft = ref(""); // 输入框草稿

onMounted(async () => {
  try {
    await chat.fetchConversations();
    if (chat.conversations.length) {
      await chat.loadHistory(chat.conversations[0].conversation_id);
    } else {
      await chat.createConversation("新会话");
    }
  } catch (e) {
    chat.error = { code: e.code || "UNKNOWN", message: e.message };
  }
});

// 切换会话
async function selectConversation(id) {
  await chat.loadHistory(id);
}

// 新建会话
async function newConversation() {
  await chat.createConversation("新会话");
}

// 发送消息
async function send() {
  const text = draft.value;
  draft.value = "";
  await chat.sendMessage(text);
}
</script>

<template>
  <div class="chat-view">
    <!-- 左侧会话列表 -->
    <aside class="conversation-list">
      <div class="list-header">
        <span class="list-title">会话</span>
        <button class="btn-new" @click="newConversation">＋ 新建</button>
      </div>
      <ul>
        <li
          v-for="c in chat.conversations"
          :key="c.conversation_id"
          :class="{ active: c.conversation_id === chat.currentId }"
          @click="selectConversation(c.conversation_id)"
        >
          <span class="conv-title">{{ c.title }}</span>
          <span class="conv-time">{{ c.updated_at }}</span>
        </li>
      </ul>
    </aside>

    <!-- 右侧消息区 -->
    <section class="message-area">
      <div class="messages">
        <div
          v-for="m in chat.messages"
          :key="m.id"
          class="message"
          :class="m.role"
        >
          <div class="bubble">{{ m.content }}</div>
          <!-- assistant 消息附带的工具调用 -->
          <div v-if="m.tool_calls && m.tool_calls.length" class="tool-calls">
            <span
              v-for="(tc, i) in m.tool_calls"
              :key="i"
              class="tool-chip"
              :title="JSON.stringify(tc)"
            >
              🔧 {{ tc.tool }}
            </span>
          </div>
        </div>
        <div v-if="chat.loading" class="message assistant">
          <div class="bubble typing">正在思考…</div>
        </div>
        <!-- 错误提示 -->
        <div v-if="chat.error" class="error-banner">
          ⚠ {{ chat.error.message }}
        </div>
      </div>

      <!-- 输入框 -->
      <div class="composer">
        <textarea
          v-model="draft"
          rows="2"
          placeholder="输入指令，例如：列出今天到期的销售订单"
          @keydown.enter.exact.prevent="send"
        />
        <button class="btn-send" :disabled="chat.loading || !draft.trim()" @click="send">
          发送
        </button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.chat-view {
  display: flex;
  height: 100%;
}
.conversation-list {
  width: 240px;
  border-right: 1px solid var(--border-color, #e2e8f0);
  background: var(--bg-white, #fff);
  overflow-y: auto;
}
.list-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px;
}
.list-title {
  font-weight: 600;
}
.btn-new {
  font-size: 12px;
  padding: 4px 8px;
  border: 1px solid var(--primary, #2490ef);
  color: var(--primary, #2490ef);
  background: transparent;
  border-radius: 4px;
  cursor: pointer;
}
ul {
  list-style: none;
  margin: 0;
  padding: 0;
}
li {
  padding: 10px 12px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
li.active {
  background: var(--bg-blue, #eaf3ff);
  border-left: 3px solid var(--primary, #2490ef);
}
.conv-title {
  font-size: 14px;
  color: var(--text-color, #334155);
}
.conv-time {
  font-size: 11px;
  color: var(--text-muted, #94a3b8);
}
.message-area {
  flex: 1;
  display: flex;
  flex-direction: column;
}
.messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.message {
  display: flex;
  flex-direction: column;
  max-width: 70%;
}
.message.user {
  align-self: flex-end;
  align-items: flex-end;
}
.message.assistant {
  align-self: flex-start;
  align-items: flex-start;
}
.bubble {
  padding: 10px 14px;
  border-radius: 12px;
  font-size: 14px;
  line-height: 1.5;
  white-space: pre-wrap;
}
.user .bubble {
  background: var(--primary, #2490ef);
  color: #fff;
}
.assistant .bubble {
  background: var(--bg-gray, #f1f5f9);
  color: var(--text-color, #334155);
}
.bubble.typing {
  color: var(--text-muted, #94a3b8);
}
.tool-calls {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 6px;
}
.tool-chip {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 10px;
  background: var(--bg-light, #f8fafc);
  border: 1px solid var(--border-color, #e2e8f0);
  color: var(--text-muted, #64748b);
}
.error-banner {
  align-self: center;
  color: var(--danger, #ef4444);
  font-size: 13px;
}
.composer {
  display: flex;
  gap: 8px;
  padding: 12px;
  border-top: 1px solid var(--border-color, #e2e8f0);
  align-items: flex-end;
}
textarea {
  flex: 1;
  resize: none;
  border: 1px solid var(--border-color, #e2e8f0);
  border-radius: 8px;
  padding: 10px;
  font-size: 14px;
  font-family: inherit;
}
.btn-send {
  padding: 10px 16px;
  background: var(--primary, #2490ef);
  color: #fff;
  border: none;
  border-radius: 8px;
  cursor: pointer;
}
.btn-send:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
</style>
