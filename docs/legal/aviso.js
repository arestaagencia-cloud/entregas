// Aviso de privacidade dos sites públicos da ArestAgência (gerado por gerar_legal.py).
// Os sites não usam cookies de propaganda nem rastreamento; o aviso informa o armazenamento essencial e os serviços de
// terceiros (player do Google Drive, Mercado Pago). Fica escondido depois de "Entendi" (localStorage aviso-privacidade).
(function () {
  var CHAVE = "aviso-privacidade", VERSAO = "2026-12-15";
  try { if (localStorage.getItem(CHAVE) === VERSAO) return; } catch (e) {}
  function mostrar() {
    var d = document.createElement("div");
    d.className = "aviso-priv"; d.setAttribute("role", "region"); d.setAttribute("aria-label", "Aviso de privacidade");
    d.innerHTML = '<p>Este site usa só o armazenamento essencial para funcionar, sem propaganda e sem rastreamento. ' +
      'As prévias tocam pelo player do Google Drive, que pode usar cookies próprios. ' +
      '<a href="https://entregas.arestagencia.com.br/legal/privacidade/#cookies">Saiba mais</a></p>' +
      '<button type="button">Entendi</button>';
    var s = document.createElement("style");
    s.textContent = ".aviso-priv{position:fixed;left:12px;right:12px;bottom:12px;z-index:9999;max-width:720px;margin:0 auto;" +
      "display:flex;gap:14px;align-items:center;background:#141414;color:#e9e3df;border:1px solid #2e2e2e;border-radius:14px;" +
      "padding:12px 14px;box-shadow:0 10px 30px rgba(0,0,0,.5);font:14px/1.5 'Inter Tight',system-ui,sans-serif}" +
      ".aviso-priv p{margin:0;flex:1}.aviso-priv a{color:#F6AD03;text-underline-offset:3px}" +
      ".aviso-priv button{flex:none;background:#F6AD03;color:#040404;border:0;border-radius:999px;padding:10px 18px;" +
      "font:600 14px 'Inter Tight',system-ui,sans-serif;cursor:pointer;min-height:44px}" +
      ".aviso-priv button:focus-visible,.aviso-priv a:focus-visible{outline:2px solid #F6AD03;outline-offset:3px}" +
      "@media(max-width:560px){.aviso-priv{flex-direction:column;align-items:stretch;text-align:left}}";
    document.head.appendChild(s); document.body.appendChild(d);
    d.querySelector("button").addEventListener("click", function () {
      try { localStorage.setItem(CHAVE, VERSAO); } catch (e) {}
      d.remove();
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mostrar); else mostrar();
})();
