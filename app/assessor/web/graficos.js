// Gráficos em SVG, sem biblioteca externa. Todo texto que vem dos dados passa por esc().

export function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

export function pct(v) {
  if (v === null || v === undefined) return "—";
  return `${Number(v).toFixed(1).replace(/\.0$/, "").replace(".", ",")}%`;
}

// Barras horizontais: itens = [{rotulo, valor, texto?, classe?}]; valores de 0 a `max`.
export function barras(itens, { max = 100, larguraRotulo = 150 } = {}) {
  if (!itens.length) return `<p class="vazio">Sem dados.</p>`;
  const L = 640, alt = 30, area = L - larguraRotulo - 70;
  const linhas = itens.map((it, i) => {
    const y = i * alt + 6;
    const w = it.valor == null ? 0 : Math.max(2, (Math.min(it.valor, max) / max) * area);
    return `<text x="${larguraRotulo - 8}" y="${y + 15}" text-anchor="end">${esc(it.rotulo)}</text>
      <rect x="${larguraRotulo}" y="${y + 2}" width="${area}" height="18" rx="4" class="c4"/>
      <rect x="${larguraRotulo}" y="${y + 2}" width="${w}" height="18" rx="4" class="${it.classe || "c1"}"/>
      <text x="${larguraRotulo + area + 8}" y="${y + 15}" class="num">${esc(it.texto ?? pct(it.valor))}</text>`;
  }).join("");
  return `<svg class="grafico" viewBox="0 0 ${L} ${itens.length * alt + 8}" role="img"
    aria-label="${esc(itens.map((i) => `${i.rotulo}: ${i.texto ?? pct(i.valor)}`).join("; "))}">${linhas}</svg>`;
}

// Barras empilhadas em 100%: itens = [{rotulo, partes: [{valor, classe, nome}]}]
export function empilhadas(itens, { larguraRotulo = 150 } = {}) {
  if (!itens.length) return `<p class="vazio">Sem dados.</p>`;
  const L = 640, alt = 30, area = L - larguraRotulo - 50;
  const linhas = itens.map((it, i) => {
    const y = i * alt + 6;
    const total = it.partes.reduce((a, p) => a + p.valor, 0) || 1;
    let x = larguraRotulo;
    const blocos = it.partes.map((p) => {
      const w = (p.valor / total) * area;
      const r = `<rect x="${x}" y="${y + 2}" width="${w}" height="18" class="${p.classe}"><title>${esc(`${p.nome}: ${p.valor}`)}</title></rect>`;
      x += w;
      return r;
    }).join("");
    return `<text x="${larguraRotulo - 8}" y="${y + 15}" text-anchor="end">${esc(it.rotulo)}</text>${blocos}
      <text x="${larguraRotulo + area + 8}" y="${y + 15}" class="num">${total}</text>`;
  }).join("");
  return `<svg class="grafico" viewBox="0 0 ${L} ${itens.length * alt + 8}" role="img"
    aria-label="${esc(itens.map((i) => `${i.rotulo}: ${i.partes.map((p) => `${p.nome} ${p.valor}`).join(", ")}`).join("; "))}">${linhas}</svg>`;
}

// Linhas mês a mês: series = [{nome, classe, pontos: [{x, y}]}]; x = "AAAA-MM".
export function linhas(series, { max = 100 } = {}) {
  const xs = [...new Set(series.flatMap((s) => s.pontos.map((p) => p.x)))].sort();
  if (xs.length < 2) return `<p class="vazio">Ainda não há meses suficientes gravados para mostrar a evolução.</p>`;
  const L = 640, H = 220, e = 40, b = 28, w = L - e - 16, h = H - b - 12;
  const px = (x) => e + (xs.indexOf(x) / (xs.length - 1)) * w;
  const py = (y) => 12 + h - (Math.min(y, max) / max) * h;
  const grade = [0, 25, 50, 75, 100].filter((v) => v <= max).map((v) =>
    `<line x1="${e}" x2="${L - 16}" y1="${py(v)}" y2="${py(v)}" class="grade-linha"/>
     <text x="${e - 6}" y="${py(v) + 4}" text-anchor="end" class="eixo">${v}</text>`).join("");
  const meses = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
  const rotulos = xs.map((x) => `<text x="${px(x)}" y="${H - 8}" text-anchor="middle" class="eixo">${meses[+x.slice(5) - 1]}/${x.slice(2, 4)}</text>`).join("");
  const caminhos = series.map((s) => {
    const pts = s.pontos.filter((p) => p.y != null).sort((a, b2) => a.x.localeCompare(b2.x));
    const d = pts.map((p, i) => `${i ? "L" : "M"}${px(p.x).toFixed(1)},${py(p.y).toFixed(1)}`).join(" ");
    const bolas = pts.map((p) => `<circle cx="${px(p.x)}" cy="${py(p.y)}" r="3.5" class="${s.classe}"><title>${esc(`${s.nome} ${p.x}: ${pct(p.y)}`)}</title></circle>`).join("");
    return `<path d="${d}" stroke-width="2.5" class="${s.classe} traco"/>${bolas}`;
  }).join("");
  return `<svg class="grafico" viewBox="0 0 ${L} ${H}" role="img" aria-label="Evolução mês a mês">${grade}${rotulos}${caminhos}</svg>
    <div class="legenda">${series.map((s) => `<span><i class="${s.classe}"></i>${esc(s.nome)}</span>`).join("")}</div>`;
}
