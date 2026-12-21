"""Barra superior comum do Hub (hub.arestagencia.com.br).

Mesma barra do Hub principal (admin_template.html): marca à esquerda, áreas no meio, conta à direita.
Usada na Operação (hub_template.html, via gerar_hub.py) e no Hub de Bailes (bailes_template.html, via gerar_bailes.py).
No template: {{TOPO_CSS}} dentro do <style> e {{TOPO_JS}} dentro do <script>; a área atual vem em aplicar(html, atual).
As áreas que aparecem vêm da função "acesso" do Supabase (a mesma do Hub principal), nunca do HTML.
Mudou a lista de áreas? Mude também ABAS em admin_template.html.
"""
import json

ABAS = [
    {"id": "tarefas", "nome": "Tarefas", "url": "/tarefas/", "pronta": True},
    {"id": "operacao", "nome": "Operação", "url": "/operacao/", "pronta": True},
    {"id": "bailes", "nome": "Bailes", "url": "/operacao/bailes/", "pronta": True},
    {"id": "financeiro", "nome": "Financeiro", "url": "/financeiro/", "pronta": True},
    {"id": "administrativo", "nome": "Administrativo", "url": "/administrativo/"},
    {"id": "projetos", "nome": "Projetos", "url": "/projetos/"},
]
ACESSO = "https://oevzlxtyjdqrlvhuysgf.supabase.co/functions/v1/acesso"

CSS = """
  /* ---------- barra superior comum do Hub (topo_hub.py) ---------- */
  header.hb-top{position:sticky;top:0;z-index:30;background:rgba(4,4,4,.92);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border-bottom:1px solid #232323}
  .hb-g{max-width:1320px;margin:0 auto;padding:0 clamp(16px,4vw,48px);display:grid;grid-template-columns:1fr auto 1fr;grid-template-areas:"b n d";align-items:center;height:68px;gap:16px}
  .hb-brand{grid-area:b;justify-self:start;display:flex;flex-direction:row;align-items:center;gap:12px;color:#fff;text-decoration:none}
  .hb-brand img{width:34px;height:34px;object-fit:contain}
  .hb-brand span{font-weight:700;letter-spacing:.14em;font-size:15px}
  .hb-abas{grid-area:n;display:flex;gap:clamp(14px,2.4vw,34px);height:100%}
  .hb-abas a{position:relative;display:flex;align-items:center;gap:8px;font-size:14px;font-weight:500;color:#d9d2ce;height:100%;transition:color .15s;white-space:nowrap;text-decoration:none}
  .hb-abas a:hover,.hb-abas a.on{color:#F8F4F2}
  .hb-abas a.on::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:#F6AD03;border-radius:2px}
  .hb-abas small{font-size:10px;letter-spacing:.14em;text-transform:uppercase;color:#8f8784;border:1px solid #232323;border-radius:999px;padding:2px 7px;font-weight:500}
  .hb-dir{grid-area:d;display:flex;justify-content:flex-end;align-items:center;gap:12px;min-width:0}
  .hb-sub{position:sticky;top:68px;z-index:29;background:rgba(4,4,4,.88);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border-bottom:1px solid #232323}
  .hb-sub-g{max-width:1320px;margin:0 auto;padding:0 clamp(16px,4vw,48px);display:flex;align-items:center;justify-content:space-between;gap:16px;height:52px}
  .hb-sub-g>div{display:flex;align-items:center;gap:14px;min-width:0}
  @media (max-width:760px){
    .hb-g{grid-template-columns:1fr auto;grid-template-areas:"b d" "n n";height:auto;padding-top:12px;row-gap:6px}
    .hb-brand span{font-size:14px}
    .hb-abas{height:48px;overflow-x:auto;scrollbar-width:none;margin:0 calc(-1*clamp(16px,4vw,48px));padding:0 clamp(16px,4vw,48px);gap:22px}
    .hb-abas::-webkit-scrollbar{display:none}
    .hb-sub{position:static}
    .hb-sub-g{height:auto;padding-top:8px;padding-bottom:8px}
  }
"""

JS = """
// ---------- barra superior comum do Hub (topo_hub.py): as mesmas áreas em todas as páginas ----------
// As áreas liberadas vêm da função "acesso" (a mesma do Hub principal) e ficam na sessão da aba ("aresta-admin-s"),
// então o Hub principal, as Tarefas, a Operação e os Bailes usam o mesmo login.
const HB={atual:__ATUAL__,acesso:__ACESSO__,abas:__ABAS__};
function hbSessao(){try{const s=JSON.parse(sessionStorage.getItem('aresta-admin-s')||'null');return s&&s.tok&&Date.now()<s.exp?s:null}catch(e){return null}}
function hbDesenhar(perm){
  const p=Object.assign({operacao:'ver'},perm||{});p[HB.atual]=p[HB.atual]||'ver';
  const nav=document.getElementById('hbAbas');if(!nav)return;
  nav.innerHTML=HB.abas.filter(a=>p[a.id]).map(a=>`<a href="${a.url}"${a.id===HB.atual?' class="on" aria-current="page"':''}>${a.nome}${a.pronta?'':'<small>Em breve</small>'}</a>`).join('');
  const at=nav.querySelector('a.on');at&&at.scrollIntoView&&at.scrollIntoView({block:'nearest',inline:'nearest'});
}
// tok/exp/eu = login Google desta página; sem token (senha de emergência) mostra só a área atual
async function hbConferir(tok,exp,eu){
  const s=hbSessao();
  if(!tok){hbDesenhar(s&&s.perm);return}
  if(s&&s.tok===tok&&s.perm)hbDesenhar(s.perm);
  try{
    const r=await fetch(HB.acesso,{headers:{'x-google-token':tok}});if(!r.ok)return;
    const j=await r.json(),perm=j.areas||{operacao:'ver'};
    try{sessionStorage.setItem('aresta-admin-s',JSON.stringify({tok,exp,eu:eu||(s&&s.eu)||null,perm}))}catch(e){}
    hbDesenhar(perm);
  }catch(e){}
}
hbDesenhar((hbSessao()||{}).perm);
"""


def aplicar(html, atual):
    js = (JS.replace("__ATUAL__", json.dumps(atual)).replace("__ACESSO__", json.dumps(ACESSO))
          .replace("__ABAS__", json.dumps(ABAS, ensure_ascii=False)))
    return html.replace("{{TOPO_CSS}}", CSS).replace("{{TOPO_JS}}", js)
