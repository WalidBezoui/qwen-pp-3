import { defineConfig } from "wxt";

export default defineConfig({
  modules: ["@wxt-dev/module-react"],
  manifest: {
    manifest_version: 3,
    name: "Qwen-PP Relay",
    version: "1.7.0",
    description: "Dumb relay for Qwen-PP local agent",
    permissions: ["storage", "alarms"],
    host_permissions: [
      "https://chat.qwen.ai/*",
      "http://127.0.0.1/*",
    ],
    background: {
      service_worker: "src/background.ts",
    },
    content_scripts: [
      {
        matches: ["https://chat.qwen.ai/*"],
        js: ["src/content.ts"],
        run_at: "document_idle",
      },
    ],
    action: {
      default_title: "Qwen-PP",
      default_popup: "src/popup.html",
    },
  },
});
