<script setup>
// 运行日志视图：展示 Agent 循环的运行日志（契约 §4.1）。
// 字段：id / step / event / payload / latency_ms / created_at。
import { ref, onMounted } from "vue";
import { usePanelStore } from "@/stores/panel";
import { useChatStore } from "@/stores/chat";

const panel = usePanelStore();
const chat = useChatStore();
const limit = ref(50);

// 事件类型 → 中文标签与颜色
const EVENT_LABEL = {
  llm_call: { text: "大模型调用", color: "#8b5cf6" },
  tool_call: { text: "工具调用", color: "#2490ef" },
  tool_result: { text: "工具结果", color: "#22c55e" },
  error: { text: "错误", color: "#ef4444" },
  plan: { text: "规划", color: "#f59e0b" },
};

async function load() {
  const params = { limit: limit.value };
  if (chat.currentId) params.conversation_id = chat.currentId;
  await panel.fetchLogs(params);
}

onMounted(load);
</script>

<template>
  <div class="log-view">
    <div class="view-header">
      <h3>运行日志</h3>
      <button class="btn-refresh" @click="load">刷新</button>
    </div>

    <table v-if="panel.logs.length" class="log-table">
      <thead>
        <tr>
          <th>步骤</th>
          <th>事件</th>
          <th>内容</th>
          <th>耗时</th>
          <th>时间</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="l in panel.logs" :key="l.id">
          <td>{{ l.step }}</td>
          <td>
            <span class="event-tag" :style="{ background: (EVENT_LABEL[l.event] || {}).color }">
              {{ (EVENT_LABEL[l.event] || {}).text || l.event }}
            </span>
          </td>
          <td class="payload">{{ JSON.stringify(l.payload) }}</td>
          <td>{{ l.latency_ms != null ? l.latency_ms + ' ms' : '—' }}</td>
          <td>{{ l.created_at }}</td>
        </tr>
      </tbody>
    </table>
    <div v-else class="empty">暂无运行日志。</div>
  </div>
</template>

<style scoped>
.log-view {
  padding: 16px;
}
.view-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.btn-refresh {
  font-size: 12px;
  padding: 4px 10px;
  border: 1px solid var(--border-color, #e2e8f0);
  background: var(--bg-white, #fff);
  border-radius: 4px;
  cursor: pointer;
}
.log-table {
  width: 100%;
  margin-top: 12px;
  border-collapse: collapse;
  font-size: 13px;
}
.log-table th,
.log-table td {
  text-align: left;
  padding: 8px 10px;
  border-bottom: 1px solid var(--border-color, #e2e8f0);
}
.log-table th {
  color: var(--text-muted, #94a3b8);
  font-weight: 500;
}
.event-tag {
  color: #fff;
  padding: 2px 8px;
  border-radius: 10px;
  font-size: 12px;
  white-space: nowrap;
}
.payload {
  max-width: 420px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--text-muted, #64748b);
  font-family: monospace;
  font-size: 12px;
}
.empty {
  color: var(--text-muted, #94a3b8);
  padding: 24px;
  text-align: center;
}
</style>
