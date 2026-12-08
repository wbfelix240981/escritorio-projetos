#!/usr/bin/env python3
"""
Gera relatorios/bkp-fases-4-5.html: relatório executivo da Fase 4 (Migração de Nodes Backup / clientes)
da meta 06 do Rafael no Painel de Metas 2026. Mesmo modelo visual do relatório Node (Cloud 2.0).

Fonte: automation/rafael.json do repositório público do Painel de Metas.
Uso:  python3 scripts/gerar_relatorio_bkp.py [--local caminho/rafael.json]
CSS compartilhado: scripts/templates/relatorio.css
"""
import json, re, sys, urllib.request
from datetime import datetime, timezone, timedelta, date
from html import escape
from pathlib import Path

META_GERAL = date(2027, 6, 30)
JUN27 = date(2027, 6, 30)   # nodes 01, 03 e 06: previstos para junho/2027 (= data da meta)
FAVICON = (Path(__file__).parent / "templates" / "favicon.html").read_text(encoding="utf-8")
RAIZ = Path(__file__).resolve().parent.parent
URL = "https://raw.githubusercontent.com/wbfelix240981/Binario_Cloud_Metas_de_Diretorias/main/automation/rafael.json"
SAIDA = RAIZ / "relatorios" / "bkp-fases-4-5.html"
CSS = RAIZ / "scripts" / "templates" / "relatorio.css"
META_NUM = 6
FASE_NUM = 4
BRT = timezone(timedelta(hours=-3))
STATUS = {"in progress": "Em andamento", "blocked": "Bloqueada", "backlog": "Não iniciado", "in planning": "Em andamento",
          "in test": "Em andamento", "in review": "Em andamento", "shipped": "Concluída"}
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def d_ms(ms):
    return (datetime.fromtimestamp(ms / 1000, timezone.utc) + timedelta(hours=12)).date() if ms else None


def br(d):
    return d.strftime("%d/%m/%Y") if d else "Sem data"


def carregar(local=None):
    if local:
        return json.load(open(local, encoding="utf-8"))
    with urllib.request.urlopen(URL, timeout=30) as r:
        return json.load(r)


def ambiente(nome):
    if "ambiente novo" in nome:
        return "Ambiente novo"
    if "ambiente antigo" in nome:
        return "Ambiente antigo"
    return "Clientes"


def main():
    local = sys.argv[sys.argv.index("--local") + 1] if "--local" in sys.argv else None
    meta = next(m for m in carregar(local) if m["num"] == META_NUM)
    fase = next(f for f in meta["fases"] if re.match(r"FASE0*%d\b" % FASE_NUM, f["n"]))
    agora = datetime.now(BRT)
    hoje = agora.date()
    prazo = META_GERAL

    def fmt(d):
        return d.strftime("%d/%m") if d.year == hoje.year else d.strftime("%d/%m/%y")

    # ---- nodes da fase 4
    S = []
    for a in fase["ativ"]:
        hist = [d_ms(x) for x in a.get("date_history", []) if x]
        vig = hist[-1] if hist else d_ms(a.get("due"))
        if a.get("nova_previsao"):
            vig = d_ms(a["nova_previsao"])
        conc = a["status"] == "shipped"
        jun = False   # cada node usa a data real do Painel de Metas
        if jun:
            vig = JUN27
        S.append({"n": a["n"], "f": ambiente(a["n"]), "st": STATUS.get(a["status"], a["status"]), "p": None if conc else vig,
                  "h": [] if conc else [d for d in hist if d != vig], "id": a["id"], "c": conc, "m": (not conc) and vig is None})
    S = [s for s in S if s["n"].startswith("Adição node")]   # só os nodes (sem "Migração backup de clientes")
    C = [s for s in S if s["c"]]
    R = sorted([s for s in S if not s["c"] and not s["m"]], key=lambda s: (s["p"], s["n"]))
    M = sorted([s for s in S if s["m"]], key=lambda s: s["n"])
    A = R + M                       # em aberto (com data primeiro, depois sem data)
    S = A + C
    total_all, nC, nA, nR, nM = len(S), len(C), len(A), len(R), len(M)

    por_st = lambda st: [s for s in R if s["st"] == st]
    andam, nini = por_st("Em andamento"), por_st("Não iniciado")
    datas = sorted({s["p"] for s in R})
    ultima = max(datas) if datas else None
    no_prazo = [s for s in R if s["p"] <= prazo]
    fora_prazo = [s for s in R if s["p"] > prazo]
    max_ok = max((s["p"] for s in no_prazo), default=None)

    def lista_datas(lst):
        ds = sorted({s["p"] for s in lst if s["p"]})
        if not ds:
            return "Junho/27"
        t = [fmt(d) for d in ds]
        return "Concluem em " + (t[0] if len(t) == 1 else ", ".join(t[:-1]) + " e " + t[-1])

    mag_chips = "".join(f'<span>{escape(re.sub(r" ambiente (novo|antigo)", "", x["n"]).replace("Adição ", ""))}</span>' for x in M)
    sd_html = (f'        <div class="orow"><span class="olab ok">Junho/27</span><span class="otxt">{nM} {"node ficam" if nM == 1 else "nodes ficam"} para <b>junho de 2027</b></span></div>\n        <div class="chips2">{mag_chips}</div>') if nM else ""
    meta_txt = f'{prazo.day} {MESES[prazo.month-1]}<small>{prazo.year}</small>'
    _dm = (prazo - hoje).days
    dias_meta = "Meta vencida" if _dm < 0 else ("A meta é hoje" if _dm == 0 else f"Faltam <b>{_dm} dias</b> para a meta")

    # ---- gráfico (restantes por data de conclusão)
    # modelo do relatório Node: barras = nodes que ainda restam; base cinza = os que ficam para junho/27
    JUN = [s for s in R if s["p"] >= date(2027, 6, 1)]
    RJ = [s for s in R if s["p"] < date(2027, 6, 1)]
    nJ, nRJ = len(JUN), len(RJ)
    nomes_de = lambda lst: ", ".join(sorted(re.sub(r"^(Adição |Migração backup de )", "", re.sub(r" ambiente (novo|antigo)", "", x["n"])) for x in lst))
    cols = [("Hoje", hoje.strftime("%d/%m"), "abertas", nA, nRJ, False, "")]
    restante = nRJ
    for d in sorted({s["p"] for s in RJ}):
        sai = sum(1 for s in RJ if s["p"] == d)
        restante -= sai
        sub = "conclui 1" if sai == 1 else f"concluem {sai}"
        cols.append((fmt(d), sub, "d" + d.isoformat(), restante + nJ, restante, False, nomes_de([x for x in RJ if x["p"] == d])))
    if nJ:
        cols.append(("Junho/27", f"ficam {nJ}", "junho", nJ, 0, True, nomes_de(JUN)))
    plot = ""
    for lbl, sub, op, tv, ret, goal, nomes in cols:
        hr, hm = round(100 * ret / nA, 1), round(100 * nJ / nA, 1)
        extra = " goal" if goal else (" sai" if op.startswith("d") else "")
        inner = f"<span>{ret}</span>" if ret and hr > 9 else ""
        plot += (f'        <div class="col2{extra}" data-open="{op}">\n          <div class="stk">\n'
                 f'            <div class="tv">{tv}</div>\n            <div class="sr" style="height:{hr}%">{inner}</div>\n'
                 f'            <div class="sm" style="height:{hm}%"><span>{nJ}</span></div>\n          </div>\n'
                 f'          <div class="bl2">{lbl}<small>{sub}</small><span style="display:block;margin-top:6px;font-size:10.5px;font-weight:500;color:var(--mut);line-height:1.3;white-space:normal">{nomes}</span></div>\n        </div>\n')
    gl = round(100 * nJ / nA, 1) if nA else 0
    ncols = len(cols)

    # ---- donut (as 10 nodes da fase por status)
    Cc = 2 * 3.14159265 * 56
    segs = [("concluidas", "#86efac", C, "Concluídas"), ("andamento", "var(--acc)", andam, "Em andamento"),
            ("naoiniciado", "var(--navy)", nini, "Não iniciadas"), ("semdata", "#6b7280", M, "Junho/27")]
    off, circ, leg = 0.0, "", ""
    for op, cor_s, lst, nome in segs:
        if not lst:
            continue
        ln = Cc * len(lst) / total_all
        circ += f'              <circle cx="75" cy="75" r="56" data-open="{op}" stroke="{cor_s}" stroke-dasharray="{max(ln-2,1):.1f} {Cc-max(ln-2,1):.1f}" stroke-dashoffset="{-off:.1f}"/>\n'
        leg += f'          <div class="dl" data-open="{op}"><i style="background:{cor_s}"></i><div><b>{nome}</b></div><em>{len(lst)}</em></div>\n'
        off += ln
    aria = ", ".join(f"{len(l)} {n.lower()}" for _, _, l, n in segs if l)

    # ---- JS
    jsS = ",\n".join(" " + json.dumps({"n": s["n"], "f": s["f"], "st": s["st"], "p": s["p"].isoformat() if s["p"] else None,
                                       "h": [d.strftime("%d/%m/%Y") for d in s["h"]], "id": s["id"],
                                       **({"m": 1} if s["m"] else {}), **({"c": 1} if s["c"] else {})}, ensure_ascii=False) for s in S)
    G = {
        "todos": ("Fase 4", f"{total_all} nodes da Fase 4", f"{nC} concluídas e {nA} em aberto.", "S"),
        "abertas": ("Em aberto", f"{nA} nodes em aberto", f"{nR} com data até a meta ou depois e {nM} em junho/27.", "S.filter(s=>!s.c)"),
        "concluidas": ("Concluídas", f"{nC} nodes concluídas", "Status no Painel de Metas.", "S.filter(s=>s.c)"),
        "naoiniciado": ("Não iniciadas", f"{len(nini)} nodes não iniciadas com data", lista_datas(nini) + ".", "S.filter(s=>s.st==='Não iniciado'&&!s.m)"),
        "andamento": ("Em andamento", f"{len(andam)} nodes em andamento", lista_datas(andam) + ".", "S.filter(s=>s.st==='Em andamento')"),
        "semdata": ("Junho/27", f"{nM} nodes ficam para junho de 2027", "Fora da meta de 31/12.", "S.filter(s=>s.m)"),
    }
    G["junho"] = ("Junho/27", f"{nJ} nodes ficam para junho/27", "Nodes previstos para junho de 2027.", "S.filter(s=>!s.c&&s.p>='2027-06-01')")
    restante = nR
    for d in datas:
        sai = sum(1 for s in R if s["p"] == d)
        restante -= sai
        pl = f"Restar{'ão' if restante + nM > 1 else 'á'} {restante + nM} node{'s' if restante + nM > 1 else ''} em aberto."
        G["d" + d.isoformat()] = (f"Conclusão em {fmt(d)}", f"{sai} node{'s concluem' if sai > 1 else ' conclui'} em {fmt(d)}", pl,
                                  f"S.filter(s=>s.p==='{d.isoformat()}')")
    jsG = ",\n".join(f" {json.dumps(k)}:{{k:{json.dumps(v[0], ensure_ascii=False)},t:{json.dumps(v[1], ensure_ascii=False)},p:{json.dumps(v[2], ensure_ascii=False)},f:()=>{v[3]}}}" for k, v in G.items())

    sub_graf = f"Dos {nA} em aberto hoje até os {nJ} que ficam para junho/27"
    leg_extra = f'<span><i style="background:var(--s3)"></i>Junho/27</span><span><i style="background:none;border-top:2px dashed #16a34a;height:0;width:16px;border-radius:0"></i>Restam {nJ} em junho/27</span>'
    css = CSS.read_text(encoding="utf-8") + f".plot{{grid-template-columns:repeat({ncols},1fr)!important}}"
    quando = agora.strftime("%d/%m/%Y, %Hh")
    consultado = agora.strftime("%d/%m/%Y às %Hh%M")

    # ---- card de meta
    span_m = max((prazo - hoje).days, 1)
    pm = min(100, max(0, round(100 * (max_ok - hoje).days / span_m, 1))) if max_ok else 0
    mini_html = (f'<div class="track"><div class="done" style="width:{pm}%"></div><div class="done" style="left:{pm}%;width:{100-pm}%;background:rgba(255,255,255,.45);border-radius:0 6px 6px 0"></div><div class="pin" style="left:{pm}%"></div></div>\n'
                 f'        <div class="lbls"><span style="position:absolute;left:0">Hoje {hoje:%d/%m}</span>'
                 + (f'<span style="position:absolute;left:{pm}%;transform:translateX(-100%);padding-right:14px;white-space:nowrap">{len(no_prazo)} de {nR} até <b>{fmt(max_ok)}</b></span>' if max_ok and 14 < pm < 92 else '')
                 + f'<span style="position:absolute;right:0"><b>Meta {prazo:%d/%m}</b></span></div>')
    _base = total_all - nM
    pg = round(100 * nC / _base) if _base else 0
    ev_html = (f'<div class="evol"><div class="evh"><span class="evtit">Evolução da Fase 4</span><b>{pg}%</b></div>'
               f'<div class="evt"><i style="width:{pg}%"></i></div><small>{nC} de {_base} concluídas</small></div>')
    g = {}
    for s in fora_prazo:
        g.setdefault(s["p"], []).append(s["n"])
    rows = [f'<div class="sr1"><i style="background:#86efac"></i><span><b>Até {prazo:%d/%m/%y}</b> · {len(no_prazo)} de {nR} nodes em aberto concluem</span></div>']
    for d in sorted(g):
        n = g[d]
        verbo = "conclui" if len(n) == 1 else "concluem"
        rows.append(f'<div class="sr1"><i style="background:#fb923c"></i><span><b>{br(d)}</b> · {len(n)} {verbo} depois da meta ({", ".join(n)})</span></div>')
    if nM:
        rows.append(f'<div class="sr1"><i style="background:#6b7280"></i><span><b>Junho/27</b> · {nM} {"node fica" if nM == 1 else "nodes ficam"} para junho de 2027</span></div>')
    story_html = "".join(rows)

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Binario Cloud | Relatório Migração BKP (Fase 4)</title>
{FAVICON}
<style>{css}</style>
</head>
<body>
<div class="wrap">

  <div class="top">
    <div class="brand">
      <div class="logo">BKP</div>
      <div><h1>Migração do legado de backup · Fase 4</h1></div>
    </div>
    <div class="chips">
      <span class="chip">Atualizado em <b>{quando}</b></span>
    </div>
  </div>

  <section class="hero">
    <div class="card lead">
      <div class="eyebrow">Resumo</div>
      <div class="flow">
        <div class="st mig" data-open="todos"><b>{total_all}</b><span>nodes na Fase 4</span></div>
        <i class="arr">→</i>
        <div class="st" data-open="abertas"><b>{nA}</b><span>a concluir até {prazo:%d/%m/%y}</span></div>
        <div class="st fin" data-open="concluidas"><b>{nC}</b><span>já concluídas</span></div>
      </div>
      <div class="split" aria-hidden="true"><i class="s1" style="flex:{nA}"></i><i class="s3" style="flex:{nC}"></i></div>
      <div class="objective obj2" data-open="semdata">
        <div class="orow"><span class="olab">Objetivo</span><span class="otxt">Concluir os <b>{nA} nodes</b> em aberto da Fase 4 (adição de nodes de backup) até <b>{prazo.strftime('%d/%m/%Y')}</b> (meta)</span></div>
{sd_html}
      </div>
    </div>
    <div class="card forecast" data-open="abertas">
      <div class="lbl">Meta de conclusão</div>
      <div class="ftop">
        <div>
          <div class="date">{meta_txt}</div>
          <div class="faltam">{dias_meta}</div>
        </div>
      </div>
      <div class="mini">
        {mini_html}
      </div>
      {ev_html}
      <div class="story">{story_html}</div>
    </div>
  </section>

  <section class="row">
    <div class="card sec">
      <div class="sh"><div><h3>Nodes da Fase 4 por data de conclusão</h3><p>{sub_graf} · clique na barra para ver quais</p></div></div>
      <div class="plot">
        <div class="goalline" style="bottom:{gl}%"></div>
{plot}      </div>
      <div class="leg2"><span><i style="background:var(--navy)"></i>Com data</span>{leg_extra}</div>
    </div>

    <div class="card sec">
      <div class="sh"><div><h3>Nodes da Fase 4</h3><p>{total_all} no total, por status no Painel de Metas</p></div></div>
      <div class="donutwrap">
        <div class="donut" data-open="todos">
          <svg viewBox="0 0 150 150" width="150" height="150" role="img" aria-label="{total_all} nodes: {aria}">
            <g transform="rotate(-90 75 75)" fill="none" stroke-width="16">
{circ}            </g>
          </svg>
          <div class="c"><b>{total_all}</b><span>nodes</span></div>
        </div>
        <div class="dleg">
{leg}        </div>
      </div>
    </div>
  </section>

  <section class="card sec" style="margin-bottom:20px">
    <div class="sh"><div><h3>Cronograma dos nodes em aberto</h3><p>Data vigente no Painel de Metas · clique em uma linha para detalhes</p></div><span class="tag">{nA} nodes</span></div>
    <div class="tw"><table class="sched" id="sched"></table></div>
  </section>

</div>
<div class="scrim" id="scrim"></div>
<aside class="drawer" id="drawer" aria-hidden="true" role="dialog">
  <div class="dh"><div><div class="k" id="dk"></div><h3 id="dt"></h3><p id="dp"></p></div><button class="x" id="dx" aria-label="Fechar">×</button></div>
  <div class="db" id="db"></div>
</aside>
<script>
const CU='https://app.clickup.com/t/';
// Fase 4 da meta 06 (Painel de Metas 2026), consultado em {consultado}
const S=[
{jsS}
];
const br=d=>d?d.split('-').reverse().join('/'):'Sem data';
const dd=s=>s.m?'Junho/27':br(s.p);
const G={{
{jsG}
}};
const $=id=>document.getElementById(id);
function esc(s){{return String(s).replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]))}}
function hist(s){{ if(!s.h.length) return ''; return s.h.map(esc).join(' → ')+' → <b>'+dd(s)+'</b>'; }}
function stc(s){{ return s.c?'st ok':(s.st==='Em andamento'?'st ok':(s.m?'st i':'st')); }}
function tabela(list){{
  const rows=list.map(s=>'<tr><td><a href="'+CU+s.id+'" target="_blank" rel="noopener">'+esc(s.n)+'</a>'+(s.h.length?'<small>Replanejado: '+hist(s)+'</small>':'')+'</td><td>'+s.f+'</td><td><span class="'+stc(s)+'">'+s.st+'</span></td><td><span class="st">'+(s.c?'Concluída':dd(s))+'</span></td></tr>').join('');
  return '<table class="srvl"><thead><tr><th>Node</th><th>Ambiente</th><th>Status</th><th>Conclusão</th></tr></thead><tbody>'+rows+'</tbody></table><p style="font-size:12px;color:var(--mut);margin-top:14px">Clique no nome da node para abrir o card no ClickUp.</p>';
}}
function abrir(k){{
  let g=G[k];
  if(!g && k.startsWith('srv:')){{ const s=S.find(x=>x.n===k.slice(4)); g={{k:s.f,t:s.n,p:'',f:()=>[s]}}; }}
  if(!g) return;
  $('dk').textContent=g.k; $('dt').textContent=g.t; $('dp').textContent=g.p||'';
  $('db').innerHTML=tabela(g.f());
  $('drawer').classList.add('on'); $('scrim').classList.add('on'); $('drawer').setAttribute('aria-hidden','false');
}}
function fechar(){{ $('drawer').classList.remove('on'); $('scrim').classList.remove('on'); $('drawer').setAttribute('aria-hidden','true'); }}
(function(){{
  const t=$('sched');
  let html='<thead><tr><th>Conclusão</th><th>Node</th><th>Ambiente</th><th>Status</th><th>Histórico de datas</th></tr></thead><tbody>';
  S.filter(s=>!s.c).forEach(s=>{{
    html+='<tr data-open="srv:'+esc(s.n)+'"><td class="dt">'+dd(s)+'</td><td><b>'+esc(s.n)+'</b></td><td>'+s.f+'</td><td><span class="'+stc(s)+'">'+s.st+'</span></td><td class="hs2">'+(s.h.length?s.h.map(esc).join(' → ')+' → '+dd(s)+' <span class="rp">'+s.h.length+'×</span>':'—')+'</td></tr>';
  }});
  html+='</tbody>'; t.innerHTML=html;
}})();
document.addEventListener('click',e=>{{
  if(e.target.closest('a')) return;
  const el=e.target.closest('[data-open]');
  if(el && !e.target.closest('#drawer')){{ e.stopPropagation(); abrir(el.getAttribute('data-open')); }}
}},true);
$('scrim').addEventListener('click',fechar); $('dx').addEventListener('click',fechar);
document.addEventListener('keydown',e=>{{ if(e.key==='Escape') fechar(); }});
</script>
</body>
</html>
"""
    SAIDA.write_text(html, encoding="utf-8")
    print(f"OK {SAIDA} — {total_all} nodes ({nC} concluídas, {nR} com data, {nM} sem data)")


if __name__ == "__main__":
    main()
