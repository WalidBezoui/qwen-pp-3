import { defineConfig } from "wxt";

export default defineConfig({
  modules: ["@wxt-dev/module-react"],
  manifest: {
    manifest_version: 3,
    name: "QPP Relay — Qwen + DeepSeek",
    version: "1.8.0",
    description: "Dumb relay for QPP local agent (Qwen + DeepSeek)",
    permissions: ["storage", "alarms"],
    host_permissions: [
      "https://chat.qwen.ai/*",
      "https://chat.deepseek.com/*",
      "https://www.chat.deepseek.com/*",
      "http://127.0.0.1/*",
    ],
  },
});