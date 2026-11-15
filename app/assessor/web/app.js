// Pastor One — telas (Fase 2). Só lê a API /api/v1, os mesmos dados do Meu Assessor; não altera nada.
// Regras: dado vazio aparece como "Sem dados" (nunca zero inventado); cada tela mostra a fonte e a data;
// nada de senha, código ou dado pessoal no console; todo texto vindo dos dados passa por esc().
import { barras, empilhadas, esc, linhas, pct } from "./graficos.js";

const $ = (s) => document.querySelector(s);
const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
  "novembro", "dezembro"];
const ROTULO_BOLETIM = { c1s1: "C1S1", bim: "Integrados" };
const SEM = `<span class="sem-dados">Sem dados</span>`;
const estado = { eu: null, igrejas: [], igreja: "", catalogo: null };

// ---------------- API ----------------
class PrecisaEntrar extends Error {}

async function api(caminho, opcoes = {}) {
  const r = await fetch(`/api/v1${caminho}`, { credentials: "same-origin", headers: { "Content-Type": "application/json" }, ...opcoes });
  if (r.status === 401 && caminho !== "/entrar") throw new PrecisaEntrar();
  if (r.status === 403) {
    const corpo = await r.json().catch(() => ({}));
    if (corpo.detail?.precisa_confirmar && await pedirCodigo()) return api(caminho, opcoes);
    throw new Error("Dado restrito: confirme o código de 6 dígitos para ver.");
  }
  if (!r.ok) {
    const corpo = await r.json().catch(() => ({}));
    throw new Error(typeof corpo.detail === "string" ? corpo.detail : `Erro ${r.status}`);
  }
  return r.json();
}

// Relatório em PDF (dado restrito: pede o código se preciso). O arquivo é baixado; nada fica guardado no app.
const botaoPdf = (caminho) => `<button class="botao-claro botao-pdf" data-pdf="${esc(caminho)}">📄 Exportar PDF</button>`;

async function baixarPdf(botao) {
  const caminho = botao.dataset.pdf;
  botao.disabled = true;
  botao.textContent = "Gerando…";
  try {
    let r = await fetch(`/api/v1${caminho}`, { credentials: "same-origin" });
    if (r.status === 403 && await pedirCodigo()) r = await fetch(`/api/v1${caminho}`, { credentials: "same-origin" });
    if (r.status === 401) throw new PrecisaEntrar();
    if (!r.ok) throw new Error(r.status === 403 ? "Dado restrito: confirme o código de 6 dígitos." : `Erro ${r.status}`);
    const nome = (r.headers.get("Content-Disposition") || "").match(/filename="([^"]+)"/)?.[1] || "relatorio.pdf";
    const url = URL.createObjectURL(await r.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: nome });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  } catch (e) {
    if (e instanceof PrecisaEntrar) { mostrarLogin(); return; }
    alert(e.message);
  } finally {
    botao.disabled = false;
    botao.textContent = "📄 Exportar PDF";
  }
}

document.addEventListener("click", (ev) => {
  const botao = ev.target.closest?.("[data-pdf]");
  if (botao) baixarPdf(botao);
});

function pedirCodigo() {
  const dlg = $("#dlg-codigo"), form = $("#form-codigo");
  form.reset();
  $("#erro-codigo").textContent = "";
  dlg.showModal();
  return new Promise((ok) => {
    form.onsubmit = async (ev) => {
      if (ev.submitter?.value !== "ok") { dlg.close(); ok(false); return; }
      ev.preventDefault();
      const r = await fetch("/api/v1/confirmar", { method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify({ codigo: form.codigo.value }) });
      form.codigo.value = "";
      if (r.ok) { dlg.close(); await atualizarRestrito(true); ok(true); } else { $("#erro-codigo").textContent = "Código não confere."; }
    };
  });
}

// ---------------- formatos ----------------
const mesCurto = (p) => (p ? `${MESES[+p.slice(5, 7) - 1].slice(0, 3)}/${p.slice(0, 4)}` : "");
const dataBR = (iso) => (iso ? iso.slice(0, 10).split("-").reverse().join("/") : "");
const diaMes = (iso) => (iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}` : "");
const hora = (iso) => iso.slice(11, 16);
const pctInt = (a, b) => (b ? `${Math.round((100 * a) / b)}%` : "Sem dados");
const valorPct = (v) => (v == null ? SEM : esc(pct(v)));
const classeMeta = (v) => (v == null ? "" : v >= 50 ? "bom" : v >= 30 ? "medio" : "baixo");
const reais = (v) => (v == null ? "Sem dados" : Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL" }));
// 5543999990001 → (43) 99999-0001 (o mesmo formato do WhatsApp)
const telefone = (n) => { const d = String(n).replace(/\D/g, "").replace(/^55(?=\d{10,11}$)/, "");
  return d.length >= 10 ? `(${d.slice(0, 2)}) ${d.slice(2, -4)}-${d.slice(-4)}` : String(n); };
const DIAS = ["domingo","segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
const nomeDia = (iso) => { const d = new Date(`${iso}T12:00:00`); return `${DIAS[d.getDay()]}, ${diaMes(iso)}`; };

function selo(boletim) { return `<span class="selo oficial" title="Número oficial do Power BI">${esc(ROTULO_BOLETIM[boletim] || boletim)}</span>`; }
function fonte(texto) { return `<p class="vazio">Fonte: ${esc(texto)}</p>`; }

function rodape(ref) {
  if (!ref) return "";
  const pbi = (ref.powerbi || []).map((b) => `${ROTULO_BOLETIM[b.boletim]} ${mesCurto(b.periodo)}${b.atualizado ? ` (atualizado ${dataBR(b.atualizado)})` : ""}`);
  $("#periodo").textContent = ref.powerbi?.length ? `Power BI: ${mesCurto(ref.powerbi[0].periodo)}` : "";
  return `Fontes: ${ref.acms ? `cadastro do ACMS de ${dataBR(ref.acms)}` : "cadastro do ACMS (data não registrada)"}${pbi.length ? ` · Power BI ${pbi.join(", ")}` : ""}`;
}

function kpi(rotulo, valorHtml, det = "") {
  return `<div class="cartao kpi"><div class="rotulo">${esc(rotulo)}</div><div class="valor">${valorHtml}</div>${det ? `<div class="det">${esc(det)}</div>` : ""}</div>`;
}
const n = (v) => (v == null ? SEM : esc(v));

function categorias(f) {
  if (!f || !f.total) return null;
  return [{ valor: f.recorrentes, classe: "c1", nome: "recorrentes" }, { valor: f.sazonais, classe: "c2", nome: "sazonais" },
    { valor: f.pontuais, classe: "c3", nome: "pontuais" }, { valor: f.nenhum, classe: "c4", nome: "sem registro" }];
}
const LEGENDA_FIDELIDADE = `<div class="legenda"><span><i class="c1"></i>recorrentes (8–12 meses)</span>
  <span><i class="c2"></i>sazonais (4–7)</span><span><i class="c3"></i>pontuais (1–3)</span><span><i class="c4"></i>sem registro</span></div>`;
const qIgreja = (prefixo = "?") => (estado.igreja ? `${prefixo}igreja_id=${estado.igreja}` : "");

function listaAniversarios(lista, hojeIso) {
  if (!lista.length) return `<p class="vazio">Ninguém nesse período.</p>`;
  return `<table><tbody>${lista.map((a) => `<tr><td>${a.data === hojeIso ? "<strong>hoje</strong>" : esc(diaMes(a.data))}</td>
    <td>${esc(a.nome)}</td><td class="vazio">${esc(a.igreja)}</td><td class="n">${a.idade} anos</td></tr>`).join("")}</tbody></table>`;
}

function listaSemVisita(d, limite = 10) {
  if (!d.pessoas.length) return `<p class="vazio">Sem dados.</p>`;
  return `<table><tbody>${d.pessoas.slice(0, limite).map((p) => `<tr><td>${esc(p.nome)}</td>
    ${d.por_igreja ? `<td class="vazio">${esc(p.igreja)}</td>` : ""}
    <td>${p.ultima ? `última ${esc(dataBR(p.ultima))} (${p.dias} dias)` : `<span class="vazio">sem visita registrada</span>`}</td>
    <td class="vazio">${esc(p.situacao)}</td></tr>`).join("")}</tbody></table>
    ${d.ha_visitas ? "" : `<p class="vazio">Ainda não há visitas registradas: a contagem começa quando você contar as visitas no grupo.</p>`}`;
}

// ---------------- telas ----------------
async function telaPainel() {
  if (estado.igreja) return telaFicha(estado.igreja);
  const [d, hoje, prox, sv, al] = await Promise.all([api("/distrito"), api("/aniversarios/hoje"),
    api("/aniversarios/proximos?dias=7"), api("/sem-visita"), api("/alertas")]);
  const c = d.cadastro, fd = d.fidelidade?.dizimo;
  const freq = c.classes?.frequentes;
  const aniversariantesHoje = [...hoje.propostas, ...hoje.sem_celular, ...hoje.sem_whatsapp];
  $("#conteudo").innerHTML = `<div class="controles"><h1>Painel do distrito</h1>${botaoPdf("/relatorios/distrito.pdf")}</div>
    <div class="grade">
      ${kpi("Membros (ACMS)", n(c.membros), c.membros ? `${freq ?? 0} frequentes (${pctInt(freq ?? 0, c.membros)})` : "")}
      ${kpi("7Mount C1S1", d.c1s1_geral ? `${esc(d.c1s1_geral.pontos)} pts` : SEM, d.c1s1_geral?.monte || "")}
      ${kpi("Integrados na Missão", d.bim_geral?.pontos != null ? `${esc(d.bim_geral.pontos)} pts` : SEM, d.bim_geral?.monte || "")}
      ${kpi("Dízimo regular (4+ meses)", fd?.total ? esc(pctInt(fd.regulares, fd.total)) : SEM, fd?.total ? `${fd.recorrentes} recorrentes · ${fd.sazonais} sazonais` : "")}
      ${kpi("Aniversariantes hoje", esc(aniversariantesHoje.length), hoje.pendentes ? `${hoje.pendentes} felicitações esperando você no grupo` : "")}
    </div>
    ${cartaoAlertas(al)}
    <div><h2>Igrejas</h2><div class="lista-igrejas">${d.igrejas.map((i) => `
      <button class="cartao" data-igreja="${i.id}"><h2>⛪ ${esc(i.nome)}</h2>
        <div class="num">${i.membros} membros · ${esc(pctInt(i.frequentes, i.membros))} frequentes</div>
        <div class="vazio">${i.no_c1s1 ? `C1S1 ${esc(i.c1s1_pontos)} pts` : "fora da tabela do C1S1"} · dizimistas ${i.dizimistas == null ? "sem dados" : esc(pct(i.dizimistas))}
          · presença ES ${i.presenca_es == null ? "sem dados" : esc(pct(i.presenca_es))}</div>
      </button>`).join("")}</div></div>
    <div class="grade-2">
      <div class="cartao"><h2>🎂 Aniversariantes — próximos 7 dias</h2>${listaAniversarios(prox.aniversariantes, prox.hoje)}
        ${fonte("cadastro do ACMS (datas de nascimento)")}</div>
      <div class="cartao"><h2>🏠 Membros sem visita há mais tempo</h2>${listaSemVisita(sv, 8)}
        ${fonte("visitas que você registrou no grupo")}</div>
    </div>`;
  $("#conteudo").querySelectorAll("button[data-igreja]").forEach((b) => b.addEventListener("click", () => escolherIgreja(b.dataset.igreja)));
  return d.referencias;
}

async function telaIgrejas() {
  if (estado.igreja) return telaFicha(estado.igreja);
  const d = await api("/distrito");
  const linhasTab = d.igrejas.map((i) => `<tr class="clicavel" data-igreja="${i.id}" tabindex="0">
      <td>${esc(i.nome)}</td><td class="n">${i.membros}</td><td class="n">${esc(pctInt(i.frequentes, i.membros))}</td>
      <td class="n">${i.no_c1s1 ? esc(i.c1s1_pontos) : SEM}</td><td class="n ${classeMeta(i.dizimistas)}">${valorPct(i.dizimistas)}</td>
      <td class="n ${classeMeta(i.comunhao)}">${valorPct(i.comunhao)}</td><td class="n ${classeMeta(i.presenca_es)}">${valorPct(i.presenca_es)}</td>
      <td class="n">${i.dizimo_total ? esc(pctInt(i.dizimo_regulares, i.dizimo_total)) : SEM}</td>
      <td class="n">${i.ci_total ? `${esc(i.ci_com_dados)}/${esc(i.ci_total)}` : SEM}</td></tr>`).join("");
  $("#conteudo").innerHTML = `<h1>Igrejas</h1>
    <div class="cartao"><div class="tabela-rolagem"><table>
      <thead><tr><th>Igreja</th><th class="n">Membros</th><th class="n">Frequentes</th><th class="n">C1S1</th>
        <th class="n">Dizimistas</th><th class="n">Comunhão</th><th class="n">Presença ES</th><th class="n">Dízimo regular</th><th class="n" title="itens da pauta do mês já preenchidos pelo assessor">Comissão intencional</th></tr></thead>
      <tbody>${linhasTab}</tbody></table></div>
      <p class="vazio">Toque numa igreja para ver a ficha. Cores: verde 50%+, âmbar 30–49%, vermelho abaixo de 30%.</p></div>
    <div class="grade-2">
      <div class="cartao"><h2>Dizimistas no mês</h2>${barras(d.igrejas.map((i) => ({ rotulo: i.nome, valor: i.dizimistas, texto: i.dizimistas == null ? "Sem dados" : undefined })))}</div>
      <div class="cartao"><h2>Presença na Escola Sabatina</h2>${barras(d.igrejas.map((i) => ({ rotulo: i.nome, valor: i.presenca_es, classe: "c2", texto: i.presenca_es == null ? "Sem dados" : undefined })))}</div>
    </div>`;
  $("#conteudo").querySelectorAll("tr[data-igreja]").forEach((tr) => {
    const abrir = () => escolherIgreja(tr.dataset.igreja);
    tr.addEventListener("click", abrir);
    tr.addEventListener("keydown", (e) => { if (e.key === "Enter") abrir(); });
  });
  return d.referencias;
}

async function telaFicha(id) {
  const [d, al, lid] = await Promise.all([api(`/igrejas/${id}`), api(`/alertas?igreja_id=${Number(id)}`),
    api(`/lideres?igreja_id=${Number(id)}`)]);
  const c = d.cadastro, cl = c.classes || {};
  const g = d.c1s1?.geral, b = d.bim?.geral;
  const indic = d.indicadores.map((i) => {
    const f = i.fontes[0];
    const outras = i.fontes.slice(1).map((o) => `${esc(pct(o.valor))} ${esc(o.definicao || "")} ${selo(o.boletim)}`).join(" · ");
    return `<tr><td>${esc(i.nome)}</td><td class="n ${classeMeta(f.valor)}">${valorPct(f.valor)}</td>
      <td class="n">${f.pessoas ?? ""}</td><td class="n">${f.pontos ?? ""}</td><td>${selo(f.boletim)}${f.definicao ? ` <span class="vazio">${esc(f.definicao)}</span>` : ""}${outras ? `<br><span class="vazio">${outras}</span>` : ""}</td></tr>`;
  }).join("");
  const es = d.escola_sabatina;
  $("#conteudo").innerHTML = `<div class="controles"><button class="botao-claro" id="voltar">← Distrito</button>
      <h1>⛪ ${esc(d.igreja.nome)}</h1>${botaoPdf(`/relatorios/igreja/${Number(id)}.pdf`)}</div>
    <div class="grade">
      ${kpi("Membros (ACMS)", n(c.membros), c.membros ? `${cl.frequentes ?? 0} frequentes · ${cl.nao_frequentes ?? 0} não frequentes · ${cl.a_resgatar ?? 0} a resgatar · ${cl.a_transferir ?? 0} a transferir` : "")}
      ${kpi("7Mount C1S1", g ? `${esc(g.pontos)} pts` : SEM, g ? `${g.monte || ""}${g.variacao_mes != null ? ` (${g.variacao_mes > 0 ? "+" : ""}${g.variacao_mes} no mês)` : ""}` : "fora da tabela do boletim")}
      ${kpi("Integrados", b?.pontos != null ? `${esc(b.pontos)} pts` : b?.nivel != null ? `nível ${esc(b.nivel)}` : SEM, b?.monte || "")}
      ${kpi("Novas gerações / batismos", c.membros ? `${c.novas_geracoes} / ${c.batizados_12m}` : SEM, "10 a 30 anos · batizados em 12 meses")}
    </div>
    ${cartaoAlertas(al)}
    <div class="cartao"><h2>Indicadores (Power BI)</h2>
      <p class="vazio">O que se repete nos dois boletins vale o mais atualizado${d.mais_atualizado ? `: ${ROTULO_BOLETIM[d.mais_atualizado.boletim]}` : ""}.</p>
      <div class="tabela-rolagem"><table><thead><tr><th>Indicador</th><th class="n">Valor</th><th class="n">Pessoas</th><th class="n">Pontos</th><th>Fonte</th></tr></thead>
      <tbody>${indic || `<tr><td colspan="5" class="vazio">Sem dados: esta igreja ainda não aparece nos boletins.</td></tr>`}</tbody></table></div>
      ${d.c1s1?.mais_pontos_a_ganhar?.length ? `<p>🎯 Mais pontos a ganhar (C1S1): ${d.c1s1.mais_pontos_a_ganhar.map((f) => `${esc(f.nome)} (${f.pontos})`).join(", ")}</p>` : ""}
    </div>
    <div class="grade-2">
      <div class="cartao"><h2>Escola Sabatina</h2>${es
        ? `<p class="num">${es.matriculados} matriculados · ${es.vieram} vieram ao menos uma vez · ${es.todos_sabados} todos os sábados · ${es.com_licao} com lição · ${es.discipulando} discipulando</p>${fonte(`Minha ES, ${mesCurto(es.periodo)}`)}`
        : `<p class="vazio">Sem dados da lista do Minha ES para esta igreja.</p>`}</div>
      <div class="cartao"><h2>Acompanhamento</h2>
        <p class="num">${d.acompanhamento.visitas_mes} visitas no mês · ${d.acompanhamento.estudos_ativos} estudos ativos · ${d.acompanhamento.sem_visita_90d} membros sem visita há 90 dias</p>
        ${fonte("o que você registrou no grupo")}</div>
    </div>
    ${cartaoLideranca(lid)}`;
  $("#voltar").addEventListener("click", () => escolherIgreja(""));
  return d.referencias;
}

async function telaMembros() {
  const [cont, lista] = await Promise.all([api(`/membros/contagem${qIgreja()}`), api(`/membros${qIgreja()}`)]);
  const busca = sessionStorage.getItem("busca_membro") || "";
  $("#conteudo").innerHTML = `<h1>Membros${estado.igreja ? ` — ${esc(nomeIgreja(estado.igreja))}` : ""}</h1>
    <div class="grade">${kpi("Membros", n(cont.total), cont.descricao)}</div>
    <div class="grade-2">
      <div class="cartao"><h2>Por classificação (ACMS)</h2>${cont.por_classificacao.length
        ? barras(cont.por_classificacao.map((p) => ({ rotulo: p.classificacao, valor: p.total, texto: String(p.total) })), { max: Math.max(...cont.por_classificacao.map((p) => p.total)) })
        : `<p class="vazio">Sem dados.</p>`}</div>
      <div class="cartao"><h2>Procurar uma pessoa</h2>
        <form id="form-busca" class="controles"><label>Nome<input name="nome" value="${esc(busca)}" autocomplete="off"></label>
          <button class="botao">Procurar</button></form><div id="ficha-pessoa"></div></div>
    </div>
    <div class="cartao"><h2>Lista (${lista.pessoas.length})</h2>
      <label>Filtrar pelo nome<input id="filtro" autocomplete="off"></label>
      <div class="tabela-rolagem"><table><tbody id="corpo-lista"></tbody></table></div></div>`;
  const desenhar = (filtro) => {
    const f = filtro.trim().toLowerCase();
    const pessoas = lista.pessoas.filter((p) => !f || p.nome.toLowerCase().includes(f));
    $("#corpo-lista").innerHTML = pessoas.length ? pessoas.map((p) => `<tr><td>${esc(p.nome)}</td>${lista.por_igreja ? `<td class="vazio">${esc(p.igreja)}</td>` : ""}</tr>`).join("")
      : `<tr><td class="vazio">Ninguém com esse nome.</td></tr>`;
  };
  desenhar("");
  $("#filtro").addEventListener("input", (e) => desenhar(e.target.value));
  $("#form-busca").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const nome = ev.target.nome.value.trim();
    if (!nome) return;
    sessionStorage.setItem("busca_membro", nome);
    const d = await api(`/membros/pessoa?nome=${encodeURIComponent(nome)}`);
    $("#ficha-pessoa").innerHTML = fichaPessoa(d);
  });
}

function fichaPessoa(d) {
  if (!d.achados) return `<p class="vazio">Não achei ninguém com esse nome.</p>`;
  if (!d.pessoa) {
    return d.opcoes.length ? `<p>Achei ${d.achados} pessoas. Qual delas?</p><ul>${d.opcoes.map((o) => `<li>${esc(o.nome)} <span class="vazio">(${esc(o.igreja)})</span></li>`).join("")}</ul>`
      : `<p class="vazio">Achei ${d.achados} pessoas. Digite também o sobrenome.</p>`;
  }
  const p = d.pessoa;
  return `<div class="fichinha"><strong>${esc(p.nome)}</strong><span class="vazio">${esc(p.igreja)} · ${esc(p.situacao || "sem classificação")}</span>
    <span>Nascimento: ${p.nascimento ? `${esc(dataBR(p.nascimento))} (${p.idade} anos)` : "Sem dados"}</span>
    <span>Batismo: ${p.batismo ? esc(dataBR(p.batismo)) : "Sem dados"}</span>
    <span>WhatsApp: ${p.whatsapp ? esc(p.whatsapp) : p.telefones_acms ? `${esc(p.telefones_acms)} (sem WhatsApp confirmado)` : "Sem dados"}</span>
    ${p.cargos.length ? `<span>Cargos: ${p.cargos.map((c) => `${esc(c.cargo)} – ${esc(c.departamento)}`).join("; ")}</span>` : ""}
    ${fonte("cadastro do ACMS")}</div>`;
}

async function telaAniversarios() {
  const mes = new Date().getMonth() + 1;
  const [hoje, prox, doMes] = await Promise.all([api("/aniversarios/hoje"), api("/aniversarios/proximos?dias=30"),
    api(`/aniversarios/mes/${mes}${qIgreja()}`)]);
  const situacao = { proposto: "esperando você no grupo", enviado: "✅ enviada", pulado: "⏭️ pulada", erro: "⚠️ não foi", escolher: "escolher o contato no grupo" };
  const doDia = [...hoje.propostas.map((p) => `<tr><td>${esc(p.nome)}</td><td class="vazio">${esc(p.igreja)}</td><td class="n">${p.idade} anos</td><td>${esc(situacao[p.status] || p.status)}</td></tr>`),
    ...hoje.sem_celular.map((p) => `<tr><td>${esc(p.nome)}</td><td class="vazio">${esc(p.igreja)}</td><td class="n">${p.idade} anos</td><td class="vazio">sem celular: ligue</td></tr>`),
    ...hoje.sem_whatsapp.map((p) => `<tr><td>${esc(p.nome)}</td><td class="vazio">${esc(p.igreja)}</td><td class="n">${p.idade} anos</td><td class="vazio">número sem WhatsApp: ligue</td></tr>`)].join("");
  $("#conteudo").innerHTML = `<h1>Aniversários</h1>
    <div class="cartao"><h2>🎂 Hoje (${esc(dataBR(hoje.data))})</h2>${doDia ? `<table><tbody>${doDia}</tbody></table>` : `<p class="vazio">Ninguém faz aniversário hoje.</p>`}
      <p class="vazio">As felicitações são enviadas pelo grupo do WhatsApp, só com o seu comando ("enviar 1 2").</p></div>
    <div class="grade-2">
      <div class="cartao"><h2>Próximos 30 dias</h2>${listaAniversarios(prox.aniversariantes, prox.hoje)}</div>
      <div class="cartao"><h2>${esc(MESES[mes - 1])}${estado.igreja ? ` — ${esc(nomeIgreja(estado.igreja))}` : ""} (${doMes.aniversariantes.length})</h2>${listaAniversarios(doMes.aniversariantes, prox.hoje)}</div>
    </div>${fonte("cadastro do ACMS (datas de nascimento)")}`;
}

async function telaVisitas() {
  const [v, sv, est] = await Promise.all([api("/visitas"), api(`/sem-visita${qIgreja()}`), api("/estudos")]);
  const icone = { visita: "🏠", enfermo: "🙏", aconselhamento: "🤝", outro: "🗒️" };
  $("#conteudo").innerHTML = `<h1>Visitas e acompanhamento</h1>
    <div class="grade">${kpi("Visitas no mês", esc(v.total), v.por_igreja.map((p) => `${p.igreja}: ${p.total}`).join(" · "))}
      ${kpi("Estudos bíblicos em andamento", esc(est.em_andamento), est.total ? `${est.encerrados.concluido} concluídos · ${est.encerrados.batismo} para batismo` : "")}</div>
    <div class="grade-2">
      <div class="cartao"><h2>Visitas de ${esc(dataBR(v.inicio))} a ${esc(dataBR(v.fim))}</h2>${v.visitas.length
        ? `<table><tbody>${v.visitas.slice().reverse().map((x) => `<tr><td>${esc(diaMes(x.data))}</td><td>${icone[x.tipo] || "🏠"} ${esc(x.pessoa)}</td>
          <td class="vazio">${esc(x.resumo)}${x.tem_detalhes ? " 🔒" : ""}</td></tr>`).join("")}</tbody></table>`
        : `<p class="vazio">Nenhuma visita registrada nesse período.</p>`}</div>
      <div class="cartao"><h2>Membros sem visita há mais tempo${estado.igreja ? ` — ${esc(nomeIgreja(estado.igreja))}` : ""}</h2>${listaSemVisita(sv, 25)}</div>
    </div>
    <div class="cartao"><h2>📖 Estudos bíblicos</h2>${est.abertos.length
      ? `<table><tbody>${est.abertos.map((e) => `<tr><td>${esc(e.interessado)}</td><td class="vazio">${esc(e.serie)}</td>
        <td class="n">lição ${e.licao}${e.total_licoes ? `/${e.total_licoes}` : ""}</td><td class="vazio">${e.status === "pausado" ? "pausado" : ""}</td></tr>`).join("")}</tbody></table>`
      : `<p class="vazio">Nenhum estudo em andamento.</p>`}</div>
    ${fonte("o que você registrou no grupo do WhatsApp")}
    <p class="vazio">"Visitas pendentes" (visitas agendadas) ainda não existe no assessor: por enquanto aparecem os membros sem visita há mais tempo.</p>`;
}

// Agenda: período e categoria escolhidos na tela (o WhatsApp mostra só a lista curta de períodos longos)
const PERIODOS_AGENDA = { semana: "Próximos 7 dias", mes: "Este mês", proximo: "Próximo mês" };
const CATEGORIAS_AGENDA = { "": "Todas", anp: "ANP (associação + eventos)", associacao: "Agenda da Associação",
  eventos: "Calendário de eventos", itinerario: "Itinerário pastoral", reunioes: "Reuniões e comissões",
  visitas: "Visitas", estudos: "Estudos bíblicos", pessoal: "Pessoal e família", distritais: "Compromissos distritais",
  rotina: "Rotina semanal" };

async function telaAgenda() {
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const periodo = sessionStorage.getItem("agenda_periodo") || "semana";
  const categoria = sessionStorage.getItem("agenda_categoria") || "";
  const semRotina = sessionStorage.getItem("agenda_sem_rotina") !== "nao";
  const hoje = new Date();
  let ini = hoje, fim = new Date(hoje.getTime() + 6 * 86400000);
  if (periodo === "mes") { ini = new Date(hoje.getFullYear(), hoje.getMonth(), 1); fim = new Date(hoje.getFullYear(), hoje.getMonth() + 1, 0); }
  if (periodo === "proximo") { ini = new Date(hoje.getFullYear(), hoje.getMonth() + 1, 1); fim = new Date(hoje.getFullYear(), hoje.getMonth() + 2, 0); }
  const opcoes = (obj, atual) => Object.entries(obj).map(([v, r]) => `<option value="${esc(v)}" ${v === atual ? "selected" : ""}>${esc(r)}</option>`).join("");
  const controles = `<div class="controles"><h1>📅 Agenda</h1>
    <label>Período<select id="ag-periodo">${opcoes(PERIODOS_AGENDA, periodo)}</select></label>
    <label>Categoria<select id="ag-categoria">${opcoes(CATEGORIAS_AGENDA, categoria)}</select></label>
    <label class="marcar"><input type="checkbox" id="ag-sem-rotina" ${semRotina ? "checked" : ""}> Ocultar o que se repete 3+ vezes (rotina)</label></div>`;
  const ligar = () => {
    $("#ag-periodo").addEventListener("change", (e) => { sessionStorage.setItem("agenda_periodo", e.target.value); mostrar(); });
    $("#ag-categoria").addEventListener("change", (e) => { sessionStorage.setItem("agenda_categoria", e.target.value); mostrar(); });
    $("#ag-sem-rotina").addEventListener("change", (e) => { sessionStorage.setItem("agenda_sem_rotina", e.target.checked ? "sim" : "nao"); mostrar(); });
  };
  let d;
  try {
    d = await api(`/agenda?inicio=${iso(ini)}&fim=${iso(fim)}${categoria ? `&categoria=${encodeURIComponent(categoria)}` : ""}`);
  } catch (e) {
    if (e instanceof PrecisaEntrar) throw e;
    $("#conteudo").innerHTML = `${controles}<p class="cartao vazio">Sem dados: ${esc(e.message)}.</p>`;
    ligar();
    return null;
  }
  // a mesma regra do WhatsApp: o que se repete 3+ vezes no período é rotina (oração, exercício, almoço…)
  const vezes = {};
  d.agenda.dias.forEach((dia) => dia.eventos.forEach((e) => { vezes[e.titulo] = (vezes[e.titulo] || 0) + 1; }));
  const ocultar = (e) => semRotina && categoria !== "rotina" && vezes[e.titulo] >= 3;
  const ocultos = new Set(Object.keys(vezes).filter((t) => semRotina && categoria !== "rotina" && vezes[t] >= 3));
  const dias = d.agenda.dias.map((dia) => {
    const evs = dia.eventos.filter((e) => !ocultar(e));
    if (!evs.length && !dia.pausa && periodo !== "semana") return "";
    return `<div class="dia"><h3>${esc(nomeDia(dia.data))}</h3>
    ${dia.pausa ? `<p class="alerta">🏖️ Rotina pausada: ${esc(dia.pausa)}</p>` : ""}
    ${evs.length ? `<table class="quebra"><tbody>${evs.map((e) => `<tr><td class="num">${e.dia_inteiro ? "dia todo" : `${esc(hora(e.inicio))}–${esc(hora(e.fim))}`}</td>
      <td>${esc(e.titulo)}</td><td class="vazio">${esc(e.calendario)}</td></tr>`).join("")}</tbody></table>`
      : dia.pausa ? "" : `<p class="vazio">nada marcado</p>`}</div>`;
  }).join("");
  const conflitos = d.agenda.conflitos.length && periodo === "semana" ? `<div class="cartao"><h2>⚠️ Conflitos</h2><ul>${d.agenda.conflitos.map((c) =>
    `<li>${esc(DIAS[(c.dia_semana + 1) % 7])} ${esc(hora(c.inicio))}–${esc(hora(c.fim))}: ${esc(c.a)} × ${esc(c.b)}</li>`).join("")}</ul>
    <p class="vazio">Nada é mudado sem você pedir no grupo.</p></div>` : "";
  const nota = ocultos.size ? `<p class="vazio">Ocultos: ${ocultos.size} compromissos que se repetem (${esc([...ocultos].slice(0, 6).join(", "))}${ocultos.size > 6 ? "…" : ""}).</p>` : "";
  $("#conteudo").innerHTML = `${controles}${conflitos}<div class="cartao">${dias || `<p class="vazio">Nada marcado nesse período.</p>`}${nota}</div>
    ${fonte("Google Agenda (consultada agora), com as pausas do itinerário")}`;
  ligar();
  return null;
}

async function telaFinancas() {
  const [m, o] = await Promise.all([api("/financas/mes"), api("/financas/ontem")]);
  const maiores = m.maiores_gastos || [];
  $("#conteudo").innerHTML = `<h1>Finanças pessoais 🔒</h1>
    ${m.vazio ? `<p class="cartao vazio">Sem dados: nenhum ganho ou gasto anotado neste mês.</p>` : `
    <div class="grade">${kpi("Ganhos no mês", esc(reais(m.ganhos)))}${kpi("Gastos no mês", esc(reais(m.gastos)))}
      ${kpi("Saldo", esc(reais(m.saldo)), m.fechado ? "mês fechado" : `até ${dataBR(m.ate)}`)}</div>
    <div class="cartao"><h2>Onde mais saiu</h2>${maiores.length ? barras(maiores.map((g) => ({ rotulo: g.categoria, valor: Number(g.valor), texto: reais(g.valor) })),
      { max: Math.max(...maiores.map((g) => Number(g.valor))) }) : `<p class="vazio">Sem dados.</p>`}</div>`}
    <div class="cartao"><h2>Ontem (${esc(dataBR(o.ontem))})</h2>${o.dia ? `<p>Entrou ${esc(reais(o.dia.ganhos))} · saiu ${esc(reais(o.dia.gastos))}</p>
      ${o.dia.lancamentos.length ? `<ul>${o.dia.lancamentos.map((l) => `<li>${l.tipo === "ganho" ? "💵" : "💸"} ${esc(l.descricao)} — ${esc(reais(l.valor))}</li>`).join("")}</ul>` : ""}`
      : `<p class="vazio">Nada anotado ontem.</p>`}</div>
    ${fonte("o que você anotou no grupo (\"gastei 30 de gasolina\")")}`;
}

async function telaFidelidade() {
  const tipo = sessionStorage.getItem("tipo_fidelidade") || "dizimo";
  const q = new URLSearchParams({ tipo, ...(estado.igreja ? { igreja_id: estado.igreja } : {}) });
  const d = await api(`/fidelidade?${q}`);
  const linhasIg = d.igrejas.map((i) => ({ rotulo: i.nome, partes: categorias(i) })).filter((x) => x.partes);
  const classes = estado.igreja && d.igrejas[0] ? d.igrejas[0].classes.map((c) => ({ rotulo: c.classe, partes: categorias(c) })).filter((x) => x.partes) : [];
  const total = d.distrito || d.igrejas[0];
  $("#conteudo").innerHTML = `<h1>Fidelidade 🔒 — ${tipo === "dizimo" ? "dízimo" : "oferta"}</h1>
    <div class="controles"><label>Tipo<select id="sel-tipo"><option value="dizimo"${tipo === "dizimo" ? " selected" : ""}>Dízimo</option>
      <option value="oferta"${tipo === "oferta" ? " selected" : ""}>Oferta</option></select></label></div>
    ${d.periodo && total ? `<div class="grade">
      ${kpi("Regulares (4+ meses)", esc(pctInt(total.regulares, total.total)), `${total.regulares} de ${total.total}`)}
      ${kpi("Recorrentes", esc(total.recorrentes), "8 a 12 dos 12 meses")}
      ${kpi("Sazonais", esc(total.sazonais), "4 a 7 meses")}
      ${kpi("Pontuais", esc(total.pontuais), "1 a 3 meses")}
    </div>
    <div class="cartao"><h2>Por igreja</h2>${empilhadas(linhasIg)}${LEGENDA_FIDELIDADE}</div>
    ${classes.length ? `<div class="cartao"><h2>Por classificação do ACMS</h2>${empilhadas(classes)}${LEGENDA_FIDELIDADE}</div>` : ""}
    ${fonte(`ACMS, Fidelidade da Igreja (12 meses até ${mesCurto(d.periodo)})`)}
    <p class="vazio">Só regularidade (meses com lançamento), nunca valores. Ausência de registro não significa ausência de contribuição.</p>`
    : `<p class="vazio cartao">Sem dados de fidelidade importados.</p>`}
    <form id="form-fid-pessoa" class="cartao"><h2>🔒 Consultar uma pessoa</h2>
      <p class="vazio">Mês a mês, com o valor (quando o relatório mensal do ACMS foi importado). Só uma pessoa por vez; cada consulta fica registrada.</p>
      <div class="controles"><label>Nome<input id="fid-nome" autocomplete="off" required></label>
        <button class="botao" type="submit">Consultar</button></div>
      <div id="fid-resultado"></div></form>`;
  $("#sel-tipo").addEventListener("change", (e) => { sessionStorage.setItem("tipo_fidelidade", e.target.value); mostrar(); });
  $("#form-fid-pessoa").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const nome = $("#fid-nome").value.trim();
    if (nome.length < 2) return;
    try {
      const p = await api("/fidelidade/pessoa", { method: "POST", body: JSON.stringify({ nome }) });
      $("#fid-resultado").innerHTML = resultadoFidelidadePessoa(p);
    } catch (e) {
      if (e instanceof PrecisaEntrar) return mostrarLogin();
      $("#fid-resultado").innerHTML = `<p class="alerta">${esc(e.message)}</p>`;
    }
  });
}

// 🔒 uma pessoa: regularidade e, se houver, mês a mês com o valor (nada guardado no navegador)
function resultadoFidelidadePessoa(p) {
  if (!p.achados) return `<p class="vazio">Não achei ninguém com esse nome.</p>`;
  if (!p.pessoa) return `<p>Achei ${p.achados} pessoas. Escreva o nome completo:</p><ul class="lista-simples">${p.opcoes.map((o) => `<li>${esc(o.nome)} <span class="vazio">(${esc(o.igreja)})</span></li>`).join("")}</ul>`;
  const real = (v) => Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
  const blocos = p.registros.map((r) => `<h3>${r.tipo === "dizimo" ? "💰 Dízimo" : "🙏 Oferta"} — ${esc(r.meses)} de 12 meses · ${esc(r.categoria)}</h3>
    ${r.mensal?.length ? `<div class="tabela-rolagem"><table><thead><tr><th>Mês</th><th class="n">Valor</th></tr></thead><tbody>
      ${r.mensal.map((m) => `<tr><td>${esc(mesCurto(m.periodo))}</td><td class="n">${m.valor ? esc(real(m.valor)) : `<span class="vazio">sem lançamento</span>`}</td></tr>`).join("")}
      </tbody></table></div>` : `<p class="vazio">Valores mês a mês ainda não importados do ACMS.</p>`}`).join("");
  return `<h3>${esc(p.pessoa.nome)} <span class="vazio">— ${esc(p.pessoa.igreja)} · ${esc(p.pessoa.classe)}</span></h3>
    ${blocos || `<p class="vazio">Sem dado de fidelidade importado para esta pessoa.</p>`}
    <p class="vazio">🔒 Só para o pastor. Fonte: ACMS.</p>`;
}

// Indicadores do Power BI (no menu desde 28/10/2026, a pedido do pastor)
async function telaIndicadores() {
  estado.catalogo ??= await api("/catalogo");
  const todos = [];
  estado.catalogo.boletins.forEach((b) => b.indicadores.forEach((i) => { if (!todos.some((t) => t.codigo === i.codigo)) todos.push(i); }));
  const codigo = sessionStorage.getItem("indicador") || "dizimistas";
  const [d, h] = await Promise.all([api(`/indicadores/${codigo}${qIgreja()}`), api(`/indicadores/${codigo}/historico${qIgreja()}`)]);
  const series = h.series.map((s, i) => ({ nome: ROTULO_BOLETIM[s.boletim], classe: i ? "c2" : "c1", pontos: s.pontos.map((p) => ({ x: p.periodo, y: p.valor })) }));
  $("#conteudo").innerHTML = `<h1>Indicadores</h1>
    <div class="controles"><label>Indicador<select id="sel-indicador">${todos.map((i) => `<option value="${esc(i.codigo)}"${i.codigo === codigo ? " selected" : ""}>${esc(i.nome)}</option>`).join("")}</select></label></div>
    ${d.fontes.map((f) => `<div class="cartao"><h2>${selo(f.boletim)} ${esc(d.nome)}: ${valorPct(f.valor)}</h2>${f.por_igreja.length ? barras(f.por_igreja.map((p) => ({ rotulo: p.igreja, valor: p.valor }))) : ""}</div>`).join("") || `<p class="vazio cartao">Sem dados.</p>`}
    <div class="cartao"><h2>Evolução mês a mês</h2>${linhas(series)}</div>`;
  $("#sel-indicador").addEventListener("change", (e) => { sessionStorage.setItem("indicador", e.target.value); mostrar(); });
  return d.referencias;
}

// Liderança completa da igreja (no WhatsApp, acima de 15 pessoas, vai só a contagem por departamento)
function cartaoLideranca(l) {
  if (!l.pessoas.length) return `<div class="cartao"><h2>👔 Liderança</h2><p class="vazio">Sem cargos no cadastro do ACMS.</p></div>`;
  // por categoria (departamento do ACMS), na ordem dos departamentos centrais; em grupo, "Diretoria do grupo"
  const linhas = l.por_departamento.map((g) => `<tr><th colspan="3" class="grupo-dep">${esc(g.departamento)} (${g.pessoas.length})</th></tr>
    ${g.pessoas.map((p) => `<tr><td><strong>${esc(p.nome)}</strong>${p.outra_igreja ? ` <span class="vazio">(${esc(p.igreja)})</span>` : ""}</td>
      <td>${esc(p.cargo)}</td>
      <td class="num">${p.whatsapp ? esc(telefone(p.whatsapp)) : `<span class="vazio">sem WhatsApp</span>`}</td></tr>`).join("")}`).join("");
  const avisos = l.avisos.length ? `<div class="alerta"><strong>Para corrigir no ACMS:</strong><ul>${l.avisos.map((a) => `<li>${esc(a)}</li>`).join("")}</ul></div>` : "";
  return `<details class="cartao"><summary><h2 style="display:inline">👔 Liderança (${l.pessoas.length})</h2></summary>
    <div class="tabela-rolagem"><table class="quebra"><thead><tr><th>Nome</th><th>Cargo</th><th>WhatsApp</th></tr></thead><tbody>${linhas}</tbody></table></div>
    ${avisos}${fonte("cadastro do ACMS")}</details>`;
}

// ---------------- alertas e automações (etapa G) ----------------
function cartaoAlertas(al) {
  const desligados = al.tipos.filter((t) => !t.ligado).map((t) => t.nome.toLowerCase());
  const nota = desligados.length ? `<p class="vazio">Desligados: ${esc(desligados.join(", "))}.</p>` : "";
  if (!al.alertas.length) return `<div class="cartao"><h2>✅ Alertas</h2><p class="vazio">Nenhum alerta no momento.</p>${nota}</div>`;
  const grupos = al.tipos.map((t) => {
    const itens = al.alertas.filter((a) => a.tipo === t.codigo);
    if (!itens.length) return "";
    const onde = (a) => (a.escopo === "distrito" ? "Distrito: " : a.igreja && !al.igreja ? `${a.igreja}: ` : "");
    return `<details class="grupo-alerta" ${["automacao", "leitura", "chamada_es"].includes(t.codigo) ? "open" : ""}>
      <summary>${esc(t.icone)} ${esc(t.nome)} <span class="selo">${itens.length}</span></summary>
      <ul>${itens.map((a) => `<li>${esc(onde(a))}${esc(a.texto.replace(/\*/g, ""))}</li>`).join("")}</ul></details>`;
  }).join("");
  return `<div class="cartao alerta-cartao"><h2>⚠️ Alertas (${al.alertas.length})</h2>${grupos}${nota}
    <p class="vazio">Para ligar ou desligar um tipo, mande no grupo: "desligar alerta de queda".</p></div>`;
}

const STATUS_EXEC = { sucesso: "✅ deu certo", falha: "❌ falhou", em_andamento: "⏳ em andamento", pulado: "⏭️ pulou" };

async function telaAutomacoes() {
  const [au, cu, al] = await Promise.all([api("/automacoes"), api("/custos"), api("/alertas")]);
  const linhasAuto = au.automacoes.map((a) => `<tr><td><strong>${esc(a.nome)}</strong><br><span class="vazio">${esc(a.objetivo)} · ${esc(a.frequencia)}</span></td>
    <td>${a.ativa ? "▶️ ativa" : `⏸️ pausada${a.motivo_pausa ? ` (${esc(a.motivo_pausa)})` : ""}`}</td>
    <td>${a.ultima ? `${esc(STATUS_EXEC[a.ultima.status] || a.ultima.status)}<br><span class="vazio">${esc(dataBR(a.ultima.inicio))} ${esc(hora(a.ultima.inicio))}</span>` : SEM}</td>
    <td class="n">${a.falhas_hoje || ""}</td></tr>`).join("");
  const usd = (v) => `US$ ${Number(v).toFixed(2).replace(".", ",")}`;
  const brl = (v) => (cu.dolar_brl ? ` (≈ ${reais(v * cu.dolar_brl)})` : "");
  $("#conteudo").innerHTML = `<h1>⚙️ Automações</h1>
    <div class="cartao"><h2>O que roda sozinho</h2><div class="tabela-rolagem"><table class="quebra">
      <thead><tr><th>Automação</th><th>Situação</th><th>Última execução</th><th class="n">Falhas hoje</th></tr></thead>
      <tbody>${linhasAuto}</tbody></table></div>
      <p class="vazio">Cada uma tenta até ${au.max_tentativas} vezes por dia. Pelo grupo: "pausar automação resumo", "retomar automação resumo", "reexecutar resumo".</p></div>
    <div class="grade-2">
      <div class="cartao"><h2>🔔 Alertas</h2><ul class="lista-simples">${al.tipos.map((t) => `<li>${t.ligado ? "🔔" : "🔕"} ${esc(t.icone)} <strong>${esc(t.nome)}</strong> — ${esc(t.descricao)}</li>`).join("")}</ul>
        <p class="vazio">Os alertas são calculados na hora e também saem no resumo da manhã. Ligar ou desligar: "ligar alerta de queda" / "desligar alerta de queda" no grupo.</p></div>
      <div class="cartao"><h2>💲 Custo da IA</h2>
        ${kpi("Hoje", esc(usd(cu.hoje.custo_usd)), `${cu.hoje.chamadas} chamadas${brl(cu.hoje.custo_usd)}`)}
        ${kpi("No mês", esc(usd(cu.mes.custo_usd)), `${cu.mes.chamadas} chamadas · ${cu.mes.minutos_audio} min de áudio${brl(cu.mes.custo_usd)}`)}
        ${fonte(`registro do próprio assessor${cu.registrando_desde ? `, desde ${dataBR(cu.registrando_desde)}` : ""} (preços de referência)`)}</div>
    </div>`;
}

// ---------------- Comissão de nomeações ----------------
async function telaNomeacoes() {
  const id = estado.igreja || sessionStorage.getItem("nomeacoes_igreja") || String(estado.igrejas[0]?.id || "");
  if (!id) { $("#conteudo").innerHTML = `<h1>🗳️ Nomeações</h1><p class="cartao vazio">Sem dados: nenhuma igreja no cadastro.</p>`; return null; }
  const d = await api(`/nomeacoes/${Number(id)}`);
  const opcoes = estado.igrejas.map((i) => `<option value="${i.id}" ${String(i.id) === String(id) ? "selected" : ""}>${esc(i.nome)}</option>`).join("");
  const tipo = d.igreja.tipo === "grupo" ? "grupo" : "igreja organizada";
  const ocupantes = (c) => c.vago ? `<span class="baixo">vago</span>` : c.ocupantes.map((o) => `${esc(o.nome)}${o.outra_igreja ? ` <span class="vazio">(${esc(o.outra_igreja)})</span>` : ""}${o.frequente ? "" : ` <span class="medio">não frequente</span>`}`).join("<br>");
  const secoes = d.secoes.map((s) => `<div class="cartao"><h2>${esc(s.secao)}</h2><div class="tabela-rolagem"><table class="quebra">
    <thead><tr><th>Departamento</th><th>Cargo</th><th>Ocupante atual (ACMS)</th></tr></thead><tbody>
    ${s.departamentos.map((dep) => dep.cargos.map((c, n) => `<tr><td>${n === 0 ? `<strong>${esc(dep.departamento)}</strong>` : ""}</td><td>${esc(c.cargo)}</td><td>${ocupantes(c)}</td></tr>`).join("")).join("")}
    </tbody></table></div></div>`).join("");
  const at = d.atencao;
  $("#conteudo").innerHTML = `<div class="controles"><h1>🗳️ Nomeações</h1>
      <label>Igreja<select id="nom-igreja">${opcoes}</select></label>
      ${botaoPdf(`/relatorios/nomeacoes/${Number(id)}.pdf`)}</div>
    <p class="vazio">Ponto de partida para a comissão de nomeações: os cargos da Relação de Oficiais Padrão, quem ocupa cada um hoje no ACMS e o que está vago. Só consulta: nada é votado nem alterado aqui.</p>
    <div class="grade">
      ${kpi("Cargos com ocupante", `${d.preenchidos}/${d.total}`, tipo)}
      ${kpi("Vagos", esc(d.vagos.length), "segundo o ACMS")}
      ${kpi("Acumulam cargos", esc(at.acumulo.length), `${4}+ cargos`)}
    </div>
    <div class="cartao alerta-cartao"><h2>Pontos de atenção</h2>
      ${at.acumulo.length ? `<p><strong>Acumulam cargos:</strong> ${at.acumulo.map((a) => `${esc(a.nome)} (${a.cargos.length})`).join(", ")}</p>` : ""}
      ${at.nao_frequentes.length ? `<p><strong>Líderes não frequentes no ACMS:</strong> ${esc(at.nao_frequentes.join(", "))}</p>` : ""}
      <ul class="lista-simples">${d.manual.map((m) => `<li><strong>${esc(m.tema)}:</strong> ${esc(m.texto)} <span class="vazio">(Manual, p. ${esc(m.paginas.join(", "))})</span></li>`).join("")}</ul>
      <button class="botao-claro" id="nom-fidelidade" type="button">🔒 Fidelidade dos líderes</button>
      <div id="nom-fid"></div>
      <p class="vazio">Fora do ACMS (preencher na comissão): ${esc(d.fora_do_acms)}.</p></div>
    ${secoes}
    ${fonte(d.fonte)}`;
  $("#nom-igreja").addEventListener("change", (e) => { sessionStorage.setItem("nomeacoes_igreja", e.target.value); estado.igreja ? escolherIgreja(e.target.value) : mostrar(); });
  $("#nom-fidelidade").addEventListener("click", async () => {
    try {
      const f = await api(`/nomeacoes/${Number(id)}/fidelidade`);
      $("#nom-fid").innerHTML = `<div class="tabela-rolagem"><table><thead><tr><th>Líder</th><th class="n">Meses com dízimo (12)</th><th>Categoria</th></tr></thead><tbody>
        ${f.lideres.map((l) => `<tr><td>${esc(l.nome)}</td><td class="n ${l.meses < 4 ? "baixo" : ""}">${esc(l.meses)}</td><td>${esc(l.categoria)}</td></tr>`).join("")}</tbody></table></div>
        <p class="vazio">${esc(f.nota)} Período: ${esc(f.periodo || "sem dados")}.</p>`;
    } catch (e) {
      if (e instanceof PrecisaEntrar) return mostrarLogin();
      $("#nom-fid").innerHTML = `<p class="alerta">${esc(e.message)}</p>`;
    }
  });
  return null;
}

// ---------------- Comissão Intencional (7Mount): pauta já preenchida com o que o assessor tem ----------------
async function telaComissao() {
  const id = estado.igreja || sessionStorage.getItem("comissao_igreja") || String(estado.igrejas[0]?.id || "");
  if (!id) { $("#conteudo").innerHTML = `<h1>🎯 Comissão Intencional</h1><p class="cartao vazio">Sem dados: nenhuma igreja no cadastro.</p>`; return null; }
  let mes = "";
  try { mes = sessionStorage.getItem("comissao_mes") || ""; } catch (e) { mes = ""; }
  const consulta = mes ? `?mes=${encodeURIComponent(mes)}` : "";
  const d = await api(`/comissao-intencional/${Number(id)}${consulta}`);
  const opcoes = estado.igrejas.map((i) => `<option value="${i.id}" ${String(i.id) === String(id) ? "selected" : ""}>${esc(i.nome)}</option>`).join("");
  const meses = [`<option value="" ${mes ? "" : "selected"}>Mês atual</option>`]
    .concat(d.agenda.map((a) => `<option value="${a.mes}" ${String(a.mes) === mes ? "selected" : ""}>${esc(a.mes_nome)}: ${esc(a.pautas.join(", "))}</option>`))
    .concat([`<option value="todas" ${mes === "todas" ? "selected" : ""}>Plano anual (todas as pautas)</option>`]).join("");
  const valor = (i) => i.tem ? esc(i.valor) : `<span class="medio">falta</span>`;
  const tabelaItens = (p) => `<div class="tabela-rolagem"><table class="quebra"><thead><tr><th>${p.emitido_em ? `Emitido em ${esc(dataBR(p.emitido_em))}` : "Item"}</th><th class="n">Qtde / valor</th><th>Fonte</th></tr></thead><tbody>
    ${p.itens.map((i) => `<tr><td>${esc(i.rotulo)}</td><td class="n">${valor(i)}</td><td class="vazio">${esc(i.fonte)}${i.detalhe ? ` · ${esc(i.detalhe)}` : ""}</td></tr>`).join("")}</tbody></table></div>`;
  const tabelaRoda = (p) => `<p class="vazio">Trimestre: ${esc(p.trimestre)}</p><div class="tabela-rolagem"><table><thead><tr><th>Índice</th>${p.meses.map((m) => `<th class="n">${esc(mesCurto(m))}</th>`).join("")}<th>Fonte</th></tr></thead><tbody>
    ${p.roda.map((r) => `<tr><td>${esc(r.nome)}</td>${r.meses.map((v) => `<td class="n ${classeMeta(v.valor)}">${v.valor == null ? `<span class="medio">falta</span>` : `${valorPct(v.valor)}${v.pessoas != null ? ` <span class="vazio">(${esc(v.pessoas)})</span>` : ""}`}</td>`).join("")}<td class="vazio">${esc(r.fonte)}</td></tr>`).join("")}</tbody></table></div>`;
  const lista = (p) => !p.lista?.length ? "" : `<div class="tabela-rolagem"><table class="quebra"><thead><tr><th>Novo na fé</th><th>Batismo</th><th>Classificação</th><th class="n">Na ES</th><th>Cargo</th></tr></thead><tbody>
    ${p.lista.map((x) => `<tr><td>${esc(x.nome)}</td><td>${esc(dataBR(x.batismo))}</td><td class="${x.frequente ? "" : "medio"}">${esc(x.classificacao)}</td><td class="n">${x.presenca_es == null ? SEM : `${esc(x.presenca_es)}%`}</td><td>${x.com_cargo ? "sim" : ""}</td></tr>`).join("")}</tbody></table></div>`;
  const pautas = d.pautas.map((p) => `<div class="cartao"><h2>${esc(p.titulo)} <span class="vazio">· ${esc(p.verbo)}</span></h2>
    <p class="vazio">Propõe-se: ${esc(p.proposta)}</p>
    ${p.codigo === "roda_discipulado" ? tabelaRoda(p) + tabelaItens({ itens: p.itens.filter((i) => i.rotulo.startsWith("Escola Sabatina")) }) : tabelaItens(p)}
    ${lista(p)}
    ${p.analise?.length ? `<h3>🔎 Base de análise — ${esc(d.igreja.nome)}</h3><ul class="lista-simples">${p.analise.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>` : ""}
    ${p.nota ? `<p class="vazio">${esc(p.nota)}</p>` : ""}
    ${p.campos_comissao.length ? `<p class="vazio">Para a comissão escrever (no PDF): ${esc(p.campos_comissao.join(" · "))}.</p>` : ""}</div>`).join("");
  const pdfMes = mes ? `?mes=${encodeURIComponent(mes)}` : "";
  $("#conteudo").innerHTML = `<div class="controles"><h1>🎯 Comissão Intencional</h1>
      <label>Igreja<select id="ci-igreja">${opcoes}</select></label>
      <label>Pauta<select id="ci-mes">${meses}</select></label>
      ${botaoPdf(`/relatorios/comissao-intencional/${Number(id)}.pdf${pdfMes}`)}</div>
    <p class="vazio">A pauta do plano anual do 7Mount já preenchida com o que o assessor tem (ACMS, Minha ES, Power BI e fidelidade). Onde está "falta", a comissão levanta. Só consulta: a análise e as ações são da comissão.</p>
    <div class="grade">
      ${kpi("Pauta", esc(d.todas ? "plano anual" : d.mes_nome), esc(d.pautas.map((p) => p.titulo).join(", ")))}
      ${kpi("Já preenchidos", `${esc(d.com_dados)}/${esc(d.total)}`, "itens com dado no assessor")}
      ${kpi("Para a comissão levantar", esc(d.faltam.length), "itens sem fonte no sistema")}
    </div>
    ${pautas}
    ${fonte(d.fonte)}`;
  $("#ci-igreja").addEventListener("change", (e) => { sessionStorage.setItem("comissao_igreja", e.target.value); estado.igreja ? escolherIgreja(e.target.value) : mostrar(); });
  $("#ci-mes").addEventListener("change", (e) => { try { sessionStorage.setItem("comissao_mes", e.target.value); } catch (err) { /* sem armazenamento: segue no mês atual */ } mostrar(); });
  return null;
}

// ---------------- Meu Secretário: especialista no Manual da Igreja ----------------
// As conversas ficam só na memória da página (nada guardado no navegador).
const conversaSecretario = [];
const EXEMPLOS_SECRETARIO = ["Por quantos anos o ancião é eleito?", "Grupo pode ter diaconisa?",
  "Quem preside a Comissão Diretiva?", "Como funciona a comissão de nomeações?", "Quando remover um membro do rol?"];

// *negrito* e listas com "•" do texto da IA, depois de escapar tudo (nada de HTML vindo de fora)
const formatarSecretario = (t) => esc(t).replace(/\*([^*\n]+)\*/g, "<strong>$1</strong>").replace(/\n/g, "<br>");

function blocoResposta(item) {
  if (item.carregando) return `<div class="cartao"><p class="pergunta-sec">🙋 ${esc(item.pergunta)}</p><p class="vazio">Consultando o Manual…</p></div>`;
  const d = item.resposta;
  const trechos = (d.trechos || []).map((t) => `<li><strong>p. ${esc(t.pagina)}</strong> · ${esc(t.capitulo || "Manual")}<br>
    <span class="trecho">“${esc((t.texto || "").slice(0, 700))}…”</span></li>`).join("");
  return `<div class="cartao">
    <p class="pergunta-sec">🙋 ${esc(item.pergunta)}</p>
    <div class="resposta-sec">📘 ${formatarSecretario(d.resposta || "")}</div>
    ${d.aviso ? `<p class="alerta">${esc(d.aviso)}</p>` : ""}
    ${d.paginas?.length ? `<p class="vazio">Fonte: Manual da Igreja 2025, p. ${esc(d.paginas.join(", "))}${d.motor ? ` · IA: ${esc(d.motor)}` : ""}</p>` : ""}
    ${trechos ? `<details><summary>Conferir no Manual (${(d.trechos || []).length} trecho(s))</summary><ul class="lista-simples">${trechos}</ul></details>` : ""}
  </div>`;
}

async function telaSecretario() {
  const desenhar = () => {
    $("#lista-sec").innerHTML = conversaSecretario.length
      ? [...conversaSecretario].reverse().map(blocoResposta).join("")
      : `<p class="vazio">Pergunte sobre normas e procedimentos da igreja. Ex.: ${EXEMPLOS_SECRETARIO.map((e) => `<button class="botao-claro exemplo-sec" type="button">${esc(e)}</button>`).join(" ")}</p>`;
    document.querySelectorAll(".exemplo-sec").forEach((b) => b.addEventListener("click", () => { $("#pergunta-sec").value = b.textContent; $("#form-sec").requestSubmit(); }));
  };
  $("#conteudo").innerHTML = `<h1>📘 Meu Secretário</h1>
    <p class="vazio">Especialista no <strong>Manual da Igreja Adventista (edição 2025)</strong>. Responde só com base no Manual, citando a página; quando o Manual não trata do assunto, ele diz. Confira o trecho original embaixo de cada resposta.</p>
    <form id="form-sec" class="cartao form-sec">
      <label for="pergunta-sec">Sua pergunta</label>
      <textarea id="pergunta-sec" rows="3" maxlength="1000" placeholder="Ex.: Grupo pode ter ancião?" required></textarea>
      <button class="botao" type="submit">Perguntar</button>
    </form>
    <div id="lista-sec"></div>`;
  $("#form-sec").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const pergunta = $("#pergunta-sec").value.trim();
    if (pergunta.length < 3) return;
    const item = { pergunta, carregando: true };
    conversaSecretario.push(item);
    $("#pergunta-sec").value = "";
    desenhar();
    try {
      item.resposta = await api("/secretario", { method: "POST", body: JSON.stringify({ pergunta }) });
    } catch (e) {
      if (e instanceof PrecisaEntrar) return mostrarLogin();
      item.resposta = { resposta: `Não consegui consultar agora: ${e.message}`, trechos: [], paginas: [] };
    }
    item.carregando = false;
    desenhar();
  });
  desenhar();
  return null;
}

// ---------------- Planejamento pastoral: só consulta (itinerário, agenda da ANP, departamentais) ----------------
// Cada uma é um item próprio do menu (pedido do pastor, 28/10/2026). Direto dos PDFs lidos pelo assessor; para
// atualizar, o pastor manda o PDF novo no grupo.
const TITULOS_CONSULTA = { itinerario: "🗓️ Meu itinerário", anp: "📆 Agenda da ANP", departamentais: "🧭 Itinerário dos departamentais" };

// o lugar uma vez só na linha (regra do pastor): "Culto em Uraí" @ Uraí não repete "Uraí"
const semAcento = (t) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const quando = (e) => {
  let q = e.fim !== e.inicio ? `${diaMes(e.inicio)} a ${diaMes(e.fim)}` : nomeDia(e.inicio);
  if (e.hora) q += ` · ${e.hora}${e.hora_fim ? `–${e.hora_fim}` : ""}`;
  return q;
};

async function telaConsulta(aba) {
  const anoGuardado = sessionStorage.getItem(`plan_ano_${aba}`);
  const q = new URLSearchParams({ ...(anoGuardado ? { ano: anoGuardado } : {}), ...(estado.igreja ? { igreja_id: estado.igreja } : {}) });
  const d = await api(`/planejamento/${aba}?${q}`);
  const anoAtual = Number(d.hoje.slice(0, 4));
  // sem escolha guardada: no ano atual abre o mês atual; em outro ano, o ano todo
  const mes = sessionStorage.getItem(`plan_mes_${aba}`) ?? (d.ano === anoAtual ? d.hoje.slice(5, 7) : "");
  const ini = mes ? `${d.ano}-${mes}-01` : `${d.ano}-01-01`, fim = mes ? `${d.ano}-${mes}-31` : `${d.ano}-12-31`;
  const eventos = d.eventos.filter((e) => e.inicio <= fim && e.fim >= ini);
  const comDep = aba !== "itinerario";

  const porMes = {};
  eventos.forEach((e) => { const m = e.inicio < ini ? +ini.slice(5, 7) : +e.inicio.slice(5, 7); (porMes[m] ??= []).push(e); });
  const blocos = Object.keys(porMes).sort((a, b) => a - b).map((m) => `<div class="cartao"><h2>${esc(MESES[m - 1])} de ${d.ano} (${porMes[m].length})</h2>
    <div class="tabela-rolagem"><table class="quebra"><tbody>${porMes[m].map((e) => `<tr class="${e.fim < d.hoje ? "passado" : ""}">
      <td class="num">${esc(quando(e))}</td>
      <td><strong>${esc(e.titulo)}</strong>${e.revisar ? ` <span class="selo estimado" title="Leitura do PDF ainda não conferida">🔎 a conferir</span>` : ""}
        ${e.local && !semAcento(e.titulo).includes(semAcento(e.local)) ? `<br><span class="vazio">📍 ${esc(e.local)}</span>` : ""}</td>
      ${comDep ? `<td class="vazio">${esc(e.departamento)}</td>` : ""}
      ${d.por_igreja && !d.igreja ? `<td>${e.igreja && !semAcento(`${e.titulo} ${e.local}`).includes(semAcento(e.igreja)) ? `<span class="selo">⛪ ${esc(e.igreja)}</span>` : ""}</td>` : ""}
    </tr>`).join("")}</tbody></table></div></div>`).join("");

  const porIgreja = d.por_igreja ? `<div class="cartao"><h2>⛪ Atendimento por igreja em ${d.ano}</h2>
    <div class="tabela-rolagem"><table><thead><tr><th>Igreja</th><th class="n">No ano</th><th>Último</th><th>Próximo</th></tr></thead>
    <tbody>${d.por_igreja.map((i) => `<tr class="clicavel" data-nome-igreja="${esc(i.igreja)}" tabindex="0"><td>${esc(i.igreja)}</td>
      <td class="n ${i.atendimentos ? "" : "baixo"}">${i.atendimentos || "nenhum"}</td>
      <td>${i.ultimo ? esc(dataBR(i.ultimo)) : `<span class="vazio">—</span>`}</td>
      <td>${i.proximo ? esc(dataBR(i.proximo)) : `<span class="vazio">nada marcado</span>`}</td></tr>`).join("")}</tbody></table></div>
    <p class="vazio">Contagem pelos compromissos que citam a igreja no título ou no local (nome ou apelido). Toque numa igreja para ver só a dela.</p></div>` : "";

  const opcoes = (lista, atual) => lista.map(([v, r]) => `<option value="${esc(v)}" ${String(v) === String(atual) ? "selected" : ""}>${esc(r)}</option>`).join("");
  const fontes = d.fontes.map((f) => `"${f.pdf}" (versão ${f.versao}${f.lido_em ? `, lido em ${dataBR(f.lido_em)}` : ""}${f.de ? `, de ${dataBR(f.de)} a ${dataBR(f.ate)}` : ""})`).join("; ");
  $("#conteudo").innerHTML = `<h1>${esc(TITULOS_CONSULTA[aba])}</h1>
    <div class="controles">
      <label>Ano<select id="plan-ano">${opcoes(d.anos.map((a) => [a, a]), d.ano)}</select></label>
      <label>Mês<select id="plan-mes">${opcoes([["", "Ano todo"], ...MESES.map((m, i) => [String(i + 1).padStart(2, "0"), m])], mes)}</select></label>
      ${d.igreja ? `<span class="selo">⛪ só ${esc(d.igreja)}</span>` : ""}
    </div>
    ${d.sem_fonte ? `<p class="cartao vazio">${esc(d.sem_fonte)}</p>` : ""}
    ${aba !== "anp" && !d.sem_fonte ? porIgreja : ""}
    ${blocos || (d.sem_fonte ? "" : `<p class="cartao vazio">Nada ${mes ? `em ${esc(MESES[+mes - 1])}` : "nesse ano"}${d.igreja ? ` para ${esc(d.igreja)}` : ""}.</p>`)}
    ${fontes ? fonte(fontes) : ""}
    <p class="vazio">Só consulta: nada é alterado aqui. Para atualizar, mande o PDF novo no grupo do WhatsApp.</p>`;

  $("#plan-ano").addEventListener("change", (e) => { sessionStorage.setItem(`plan_ano_${aba}`, e.target.value); sessionStorage.setItem(`plan_mes_${aba}`, ""); mostrar(); });
  $("#plan-mes").addEventListener("change", (e) => { sessionStorage.setItem(`plan_mes_${aba}`, e.target.value); mostrar(); });
  $("#conteudo").querySelectorAll("tr[data-nome-igreja]").forEach((tr) => {
    const abrir = () => { const ig = estado.igrejas.find((i) => i.nome === tr.dataset.nomeIgreja); if (ig) escolherIgreja(ig.id); };
    tr.addEventListener("click", abrir);
    tr.addEventListener("keydown", (e) => { if (e.key === "Enter") abrir(); });
  });
  return null;
}

// ---------------- Assessor de Planejamento (IA): propõe, o pastor decide ----------------
// A conversa fica só na memória da página (nada guardado no navegador); as últimas trocas vão junto da pergunta.
const conversaPlanejador = [];
const EXEMPLOS_PLANEJADOR = ["Monte meu plano de evangelismo de 2027", "Quais igrejas estão com pouco atendimento no itinerário?",
  "Proponha o itinerário do 1º trimestre de 2027 equilibrando as igrejas", "Como preparar o batismo da Semana Santa?",
  "O que a ANP tem para a Semana da Primavera?"];

async function telaPlanejador() {
  const desenhar = () => {
    $("#lista-plan").innerHTML = conversaPlanejador.length
      ? [...conversaPlanejador].reverse().map((item) => `<div class="cartao"><p class="pergunta-sec">🙋 ${esc(item.pergunta)}</p>
          ${item.carregando ? `<p class="vazio">Consultando o itinerário, a agenda da ANP e os dados das igrejas…</p>`
            : `<div class="resposta-sec">🗺️ ${formatarSecretario(item.resposta)}</div>`}</div>`).join("")
      : `<p class="vazio">Peça um plano, um itinerário ou uma ideia. Ex.: ${EXEMPLOS_PLANEJADOR.map((e) => `<button class="botao-claro exemplo-sec" type="button">${esc(e)}</button>`).join(" ")}</p>`;
    document.querySelectorAll(".exemplo-sec").forEach((b) => b.addEventListener("click", () => { $("#pergunta-plan").value = b.textContent; $("#form-plan").requestSubmit(); }));
  };
  $("#conteudo").innerHTML = `<h1>🗺️ Assessor de Planejamento</h1>
    <p class="vazio">Especialista em planejamento pastoral e evangelismo. Cruza o <strong>seu itinerário</strong>, a <strong>agenda da ANP</strong>,
      os <strong>departamentais</strong> e os dados de cada igreja. Tudo o que ele monta é <strong>proposta</strong>: nada é marcado daqui.
      Para pôr na agenda, peça no grupo do WhatsApp.</p>
    <form id="form-plan" class="cartao form-sec">
      <label for="pergunta-plan">O que vamos planejar?</label>
      <textarea id="pergunta-plan" rows="3" maxlength="2000" placeholder="Ex.: Monte meu plano de evangelismo de 2027" required></textarea>
      <button class="botao" type="submit">Planejar</button>
    </form>
    <div id="lista-plan"></div>`;
  $("#form-plan").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const pergunta = $("#pergunta-plan").value.trim();
    if (pergunta.length < 3) return;
    const historico = conversaPlanejador.filter((i) => !i.carregando).slice(-3)
      .flatMap((i) => [["pastor", i.pergunta], ["assessor", i.resposta]]);
    const item = { pergunta, carregando: true };
    conversaPlanejador.push(item);
    $("#pergunta-plan").value = "";
    desenhar();
    try {
      item.resposta = (await api("/planejador", { method: "POST", body: JSON.stringify({ pergunta, historico }) })).resposta;
    } catch (e) {
      if (e instanceof PrecisaEntrar) return mostrarLogin();
      item.resposta = `Não consegui planejar agora: ${e.message}`;
    }
    item.carregando = false;
    desenhar();
  });
  desenhar();
  return null;
}

// ---------------- navegação ----------------
const TELAS = { painel: telaPainel, igrejas: telaIgrejas, membros: telaMembros, aniversarios: telaAniversarios, visitas: telaVisitas,
  agenda: telaAgenda, itinerario: () => telaConsulta("itinerario"), anp: () => telaConsulta("anp"),
  departamentais: () => telaConsulta("departamentais"), planejamento: () => telaConsulta("itinerario"), planejador: telaPlanejador,
  nomeacoes: telaNomeacoes, comissao: telaComissao, secretario: telaSecretario, automacoes: telaAutomacoes, financas: telaFinancas, fidelidade: telaFidelidade, indicadores: telaIndicadores };
const nomeIgreja = (id) => estado.igrejas.find((i) => String(i.id) === String(id))?.nome || "";

function escolherIgreja(id) {
  estado.igreja = id ? String(id) : "";
  $("#sel-igreja").value = estado.igreja;
  mostrar();
}

async function atualizarRestrito(liberado) {
  estado.eu.restrito_liberado = liberado;
  document.querySelectorAll("[data-restrito]").forEach((a) => { a.hidden = !liberado; });
  $("#liberar").hidden = liberado;
}

function fecharMenu() { $("#menu").classList.remove("aberto"); $("#abrir-menu").setAttribute("aria-expanded", "false"); }

async function mostrar() {
  const tela = (location.hash.replace("#/", "") || "painel");
  fecharMenu();
  document.querySelectorAll(".menu a").forEach((a) => a.classList.toggle("ativo", a.dataset.tela === tela));
  $("#conteudo").innerHTML = `<p class="vazio">Carregando…</p>`;
  try {
    const ref = await (TELAS[tela] || telaPainel)();
    $("#fontes").textContent = rodape(ref || await api("/fontes"));
  } catch (e) {
    if (e instanceof PrecisaEntrar) return mostrarLogin();
    $("#conteudo").innerHTML = `<p class="alerta">${esc(e.message)}</p>`;
  }
}

function mostrarLogin() {
  $("#app").hidden = true;
  $("#tela-login").hidden = false;
  $("#faixa-demo").hidden = true;
}

async function iniciarApp() {
  estado.eu = await api("/eu");
  estado.igrejas = await api("/igrejas");
  $("#faixa-demo").hidden = !estado.eu.demo;
  $("#usuario").textContent = estado.eu.usuario;
  $("#sel-igreja").innerHTML = `<option value="">Distrito (todas)</option>` +
    estado.igrejas.map((i) => `<option value="${i.id}">${esc(i.nome)}</option>`).join("");
  await atualizarRestrito(estado.eu.restrito_liberado);
  $("#tela-login").hidden = true;
  $("#app").hidden = false;
  await mostrar();
}

$("#form-login").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const f = ev.target;
  $("#erro-login").textContent = "";
  const corpo = JSON.stringify({ usuario: f.usuario.value, senha: f.senha.value, codigo: f.codigo.value });
  f.senha.value = f.codigo.value = "";  // não deixa senha nem código na tela
  try {
    await api("/entrar", { method: "POST", body: corpo });
    await iniciarApp();
  } catch (e) {
    $("#erro-login").textContent = e.message;
  }
});
$("#sel-igreja").addEventListener("change", (e) => escolherIgreja(e.target.value));
$("#sair").addEventListener("click", async () => { await api("/sair", { method: "POST" }).catch(() => {}); mostrarLogin(); });
$("#liberar").addEventListener("click", async () => { if (await pedirCodigo()) location.hash = "#/fidelidade"; });
$("#abrir-menu").addEventListener("click", () => {
  const aberto = $("#menu").classList.toggle("aberto");
  $("#abrir-menu").setAttribute("aria-expanded", String(aberto));
});
window.addEventListener("hashchange", mostrar);
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});

iniciarApp().catch((e) => (e instanceof PrecisaEntrar ? mostrarLogin() : ($("#conteudo").textContent = e.message)));
