<script setup>
// 数字人视图：可视化数字人形象 + 对话/指令输入。
// 复用对话流（契约 §7.2 复用 run_stream/run 文字流）；
// 形象配置来自 digital_human.config（契约 §7.1），语音走 Web Speech API（可选）。
import { ref, onMounted, computed } from "vue";
import { usePanelStore } from "@/stores/panel";
import { useChatStore } from "@/stores/chat";

const panel = usePanelStore();
const chat = useChatStore();
const draft = ref("");
const speaking = ref(false); // 是否正在语音播报

// 数字人形象：优先用配置里的 model_url（Live2D/three.js 模型），
// 本阶段无模型文件时退回一个 CSS 绘制的占位形象。
const modelUrl = computed(() => panel.humanConfig?.model_url || "");
const hasModel = computed(() => !!modelUrl.value);

// 只展示用户/助手的文字消息，隐藏工具调用与工具结果的原始 JSON，
// 让数字人对话区只呈现自然的问答，而不是内部工具调用痕迹。
const recentMessages = computed(() =>
  chat.messages.filter((m) => m.role === "user" || m.role === "assistant").slice(-8)
);

// 浏览器语音合成（Web Speech API，可选）
function speak(text) {
  if (!("speechSynthesis" in window)) return;
  const u = new SpeechSynthesisUtterance(text);
  u.lang = panel.humanConfig?.voice || "zh-CN";
  u.onstart = () => (speaking.value = true);
  u.onend = () => (speaking.value = false);
  window.speechSynthesis.speak(u);
}

// 发送指令：复用 agent.run 非流式闭环，拿到回复后可选语音播报
async function send() {
  const text = draft.value;
  draft.value = "";
  await chat.sendMessage(text);
  const last = chat.messages[chat.messages.length - 1];
  if (last && last.role === "assistant" && panel.humanConfig?.tts_enabled) {
    speak(last.content);
  }
}

onMounted(async () => {
  await panel.fetchHumanConfig();
});
</script>

<template>
  <div class="human-view">
    <!-- 数字人形象区 -->
    <div class="human-stage">
      <!-- 有模型时加载 Live2D/three.js（预留），否则显示占位形象 -->
      <canvas v-if="hasModel" class="human-canvas" data-model-url="modelUrl"></canvas>
      <div v-else class="human-avatar" :class="{ speaking }">
        <div class="face">
          <div class="eye left"></div>
          <div class="eye right"></div>
          <div class="mouth"></div>
        </div>
        <div class="label">AI 数字人</div>
      </div>
    </div>

    <!-- 对话/指令输入区 -->
    <div class="human-chat">
      <div class="messages">
        <div
          v-for="m in recentMessages"
          :key="m.id"
          class="line"
          :class="m.role"
        >
          {{ m.content }}
        </div>
      </div>
      <div class="composer">
        <input
          v-model="draft"
          placeholder="对数字人下指令…"
          @keydown.enter.exact.prevent="send"
        />
        <button :disabled="chat.loading || !draft.trim()" @click="send">发送</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.human-view {
  display: flex;
  height: 100%;
  gap: 16px;
  padding: 16px;
}
.human-stage {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(160deg, #eef2ff, #e0f2fe);
  border-radius: 12px;
}
.human-avatar {
  width: 200px;
  height: 240px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 16px;
}
.face {
  width: 120px;
  height: 120px;
  border-radius: 50%;
  background: #fff;
  position: relative;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
}
.eye {
  position: absolute;
  top: 40px;
  width: 14px;
  height: 18px;
  border-radius: 50%;
  background: #1e293b;
}
.eye.left {
  left: 30px;
}
.eye.right {
  right: 30px;
}
.mouth {
  position: absolute;
  bottom: 28px;
  left: 50%;
  transform: translateX(-50%);
  width: 26px;
  height: 10px;
  border-radius: 0 0 26px 26px;
  background: #f472b6;
}
.speaking .mouth {
  animation: talk 0.4s infinite alternate;
}
@keyframes talk {
  from {
    height: 6px;
  }
  to {
    height: 16px;
  }
}
.label {
  color: #475569;
  font-size: 14px;
}
.human-chat {
  width: 360px;
  display: flex;
  flex-direction: column;
  border: 1px solid var(--border-color, #e2e8f0);
  border-radius: 12px;
  background: var(--bg-white, #fff);
}
.messages {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.line {
  padding: 8px 10px;
  border-radius: 8px;
  font-size: 13px;
  max-width: 90%;
}
.line.user {
  align-self: flex-end;
  background: var(--primary, #2490ef);
  color: #fff;
}
.line.assistant {
  align-self: flex-start;
  background: var(--bg-gray, #f1f5f9);
  color: var(--text-color, #334155);
}
.composer {
  display: flex;
  gap: 8px;
  padding: 10px;
  border-top: 1px solid var(--border-color, #e2e8f0);
}
.composer input {
  flex: 1;
  border: 1px solid var(--border-color, #e2e8f0);
  border-radius: 6px;
  padding: 8px;
  font-size: 13px;
}
.composer button {
  padding: 8px 14px;
  background: var(--primary, #2490ef);
  color: #fff;
  border: none;
  border-radius: 6px;
  cursor: pointer;
}
.composer button:disabled {
  opacity: 0.5;
}
</style>
