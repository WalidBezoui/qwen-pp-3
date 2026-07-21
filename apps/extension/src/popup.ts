document.getElementById("pop-start")?.addEventListener("click", () => {
  chrome.runtime.sendMessage({ type: "start_run" }).then((res: any) => {
    document.getElementById("pop-interceptor")!.textContent = res?.runId ? "ARMED" : "DISARMED";
  });
});
