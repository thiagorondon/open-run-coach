// Author: Thiago Rondon
// No network, storage, telemetry, token exchange or automatic clipboard writes.
(() => {
  const original = window.location.href;
  const query = new URL(original).searchParams;
  window.history.replaceState(null, "", window.location.pathname);
  const title = document.getElementById("title");
  const message = document.getElementById("message");
  if (query.has("error")) {
    title.textContent = "Autorização não concluída";
    message.textContent = "Nenhuma conta foi conectada por esta página. Inicie novamente pelo programa local quando desejar.";
    return;
  }
  if (query.getAll("code").length !== 1 || !query.get("code") || query.getAll("state").length !== 1 || !query.get("state")) {
    message.textContent = "Inicie com orc garmin connect no computador. Abra a URL fornecida e autorize diretamente na Garmin.";
    return;
  }
  title.textContent = "Retorno recebido da Garmin";
  message.textContent = "Falta concluir no programa local. Esta página ainda não comprova que a conexão foi ativada.";
  document.getElementById("result").hidden = false;
  document.getElementById("callback").value = original;
  document.getElementById("copy").addEventListener("click", async () => {
    const feedback = document.getElementById("copy-status");
    try {
      await navigator.clipboard.writeText(original);
      feedback.textContent = "Copiado. Cole no prompt privado do terminal.";
    } catch {
      document.getElementById("callback").select();
      feedback.textContent = "Selecione e copie o endereço do campo acima.";
    }
  });
})();
