// Author: Thiago Rondon
// No network, storage, telemetry, token exchange or automatic clipboard writes.
(() => {
  const original = window.location.href;
  const query = new URL(original).searchParams;
  window.history.replaceState(null, "", window.location.pathname);
  const title = document.getElementById("title");
  const message = document.getElementById("message");
  if (query.has("error")) {
    title.textContent = "Authorization not completed";
    message.textContent = "No account was connected by this page. Start again from the local program when you are ready.";
    return;
  }
  if (query.getAll("code").length !== 1 || !query.get("code") || query.getAll("state").length !== 1 || !query.get("state")) {
    message.textContent = "Run orc garmin connect on your computer. Open the provided URL and authorize directly through Garmin.";
    return;
  }
  title.textContent = "Callback received from Garmin";
  message.textContent = "Finish in the local program. This page does not yet confirm that the connection is active.";
  document.getElementById("result").hidden = false;
  document.getElementById("callback").value = original;
  document.getElementById("copy").addEventListener("click", async () => {
    const feedback = document.getElementById("copy-status");
    try {
      await navigator.clipboard.writeText(original);
      feedback.textContent = "Copied. Paste into the private terminal prompt.";
    } catch {
      document.getElementById("callback").select();
      feedback.textContent = "Select and copy the address from the field above.";
    }
  });
})();
