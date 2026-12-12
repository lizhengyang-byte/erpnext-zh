<script setup>
// 任务/规划树视图：展示 Agent 拆解出的任务树（契约 §3.1）。
// 树形结构：task_id / parent_task / title / status / children。
import { ref, onMounted, computed } from "vue";
import { usePanelStore } from "@/stores/panel";
import { useChatStore } from "@/stores/chat";
import TaskNode from "@/components/TaskNode.vue";

const panel = usePanelStore();
const chat = useChatStore();
const selectedTaskId = ref(null);

// 状态 → 中文标签与颜色
const STATUS_LABEL = {
  pending: { text: "待执行", color: "#94a3b8" },
  running: { text: "执行中", color: "#2490ef" },
  done: { text: "已完成", color: "#22c55e" },
  failed: { text: "失败", color: "#ef4444" },
  skipped: { text: "已跳过", color: "#a1a1aa" },
};

// 展平树便于递归渲染（组件用递归 TreeNode）
const rootTasks = computed(() => panel.taskTree || []);

async function load() {
  if (!chat.currentId) return;
  await panel.fetchTaskTree(chat.currentId);
}

async function showDetail(taskId) {
  selectedTaskId.value = taskId;
  await panel.fetchTaskDetail(taskId);
}

onMounted(load);
</script>

<script>
// 递归树节点组件
export default {
  name: "TaskView",
};
</script>

<template>
  <div class="task-view">
    <div class="view-header">
      <h3>任务规划树</h3>
      <button class="btn-refresh" @click="load">刷新</button>
    </div>

    <!-- 任务树 -->
    <div v-if="rootTasks.length" class="tree">
      <task-node
        v-for="t in rootTasks"
        :key="t.task_id"
        :node="t"
        :labels="STATUS_LABEL"
        :active="t.task_id === selectedTaskId"
        @select="showDetail"
      />
    </div>
    <div v-else class="empty">暂无任务，先在对话里下达一条指令。</div>

    <!-- 任务详情 -->
    <div v-if="panel.taskDetail" class="detail">
      <h4>{{ panel.taskDetail.title }}</h4>
      <p><strong>状态：</strong>{{ STATUS_LABEL[panel.taskDetail.status]?.text || panel.taskDetail.status }}</p>
      <p v-if="panel.taskDetail.result"><strong>结果：</strong>{{ panel.taskDetail.result }}</p>
      <div v-if="panel.taskDetail.tool_calls?.length">
        <strong>工具调用：</strong>
        <ul>
          <li v-for="(tc, i) in panel.taskDetail.tool_calls" :key="i">
            <code>{{ tc.event }}</code> — {{ JSON.stringify(tc.payload) }}
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>

<style scoped>
.task-view {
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
.tree {
  margin-top: 12px;
}
.empty {
  color: var(--text-muted, #94a3b8);
  padding: 24px;
  text-align: center;
}
.detail {
  margin-top: 16px;
  padding: 12px;
  border: 1px solid var(--border-color, #e2e8f0);
  border-radius: 8px;
  background: var(--bg-white, #fff);
}
.detail code {
  background: var(--bg-gray, #f1f5f9);
  padding: 1px 4px;
  border-radius: 3px;
  font-size: 12px;
}
</style>
