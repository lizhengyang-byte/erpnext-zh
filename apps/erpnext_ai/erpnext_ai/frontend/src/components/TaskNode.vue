<script setup>
// 递归任务树节点：渲染单个任务及其子任务，支持点击选中。
defineProps({
  node: { type: Object, required: true },
  labels: { type: Object, required: true },
  active: { type: Boolean, default: false },
});
const emit = defineEmits(["select"]);

function statusText(status) {
  return labels.value?.[status]?.text || status;
}
</script>

<script>
export default {
  name: "TaskNode",
};
</script>

<template>
  <div class="task-node">
    <div
      class="node-row"
      :class="{ active }"
      @click="emit('select', node.task_id)"
    >
      <span class="status-dot" :style="{ background: (labels[node.status] || {}).color || '#94a3b8' }" />
      <span class="node-title">{{ node.title }}</span>
      <span class="node-status">{{ (labels[node.status] || {}).text || node.status }}</span>
    </div>
    <!-- 子任务递归渲染 -->
    <div v-if="node.children && node.children.length" class="children">
      <task-node
        v-for="c in node.children"
        :key="c.task_id"
        :node="c"
        :labels="labels"
        :active="c.task_id === active"
        @select="emit('select', $event)"
      />
    </div>
  </div>
</template>

<style scoped>
.task-node {
  margin-left: 0;
}
.children {
  margin-left: 20px;
  border-left: 1px dashed var(--border-color, #e2e8f0);
  padding-left: 12px;
}
.node-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 6px;
  cursor: pointer;
}
.node-row:hover {
  background: var(--bg-light, #f8fafc);
}
.node-row.active {
  background: var(--bg-blue, #eaf3ff);
}
.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}
.node-title {
  font-size: 14px;
  color: var(--text-color, #334155);
  flex: 1;
}
.node-status {
  font-size: 12px;
  color: var(--text-muted, #94a3b8);
}
</style>
