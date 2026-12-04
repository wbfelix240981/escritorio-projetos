#!/usr/bin/env python3
"""
Gera relatorios/bkp-fases-4-5.html: relatório executivo das Fases 4 e 5 da meta 06 do Rafael
(Painel de Metas 2026 — "Concluir migração do legado de backup e descomissionar ambiente antigo").

Fonte: automation/rafael.json do repositório público do Painel de Metas.
Uso:  python3 scripts/gerar_relatorio_bkp.py [--local caminho/rafael.json]
O visual (CSS) fica em scripts/templates/relatorio.css (compartilhado com gerar_relatorio_cloud20.py).
"""
import json, re, sys, urllib.request
from datetime import datetime, timezone, timedelta, date
from html import escape
from pathlib import Path
META_GERAL = date(2026, 12, 31)
FAVICON = (Path(__file__).parent/'templates'/'favicon.html').read_text(encoding='utf-8')

RAIZ = Path(__file__).resolve().parent.parent
URL = "https://raw.githubusercontent.com/wbfelix240981/Binario_Cloud_Metas_de_Diretorias/main/automation/rafael.json"
# Em manutenção: enquanto True, o relatório publica só a página de aviso (mude para False para voltar ao relatório completo).
MANUTENCAO = False
SAIDA = RAIZ / "relatorios" / "bkp-fases-4-5.html"
BASE_CSS = RAIZ / "scripts" / "templates" / "relatorio.css"
META_NUM = 6
FASES_FOCO = (4, 5)
BRT = timezone(timedelta(hours=-3))

STATUS = {"shipped": "Concluída", "in progress": "Em andamento", "in planning": "Planejamento",
          "backlog": "Não iniciado", "blocked": "Bloqueada", "in test": "Em teste", "in review": "Em revisão"}


def ms_to_date(ms):
    return (datetime.fromtimestamp(ms / 1000, timezone.utc) + timedelta(hours=12)).date() if ms else None


def br(d):
    return d.strftime("%d/%m/%Y") if d else "A definir"


def carregar(local=None):
    if local:
        return json.load(open(local, encoding="utf-8"))
    with urllib.request.urlopen(URL, timeout=30) as r:
        return json.load(r)


def pagina_manutencao():
    agora = datetime.now(BRT)
    html = f'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Binario Cloud | Relatório BKP — Em manutenção</title>
{FAVICON}
<style>
*{{box-sizing:border-box}}body{{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#f4f6fa;font-family:Inter,'Segoe UI',system-ui,sans-serif;color:#0f1b3d}}
.box{{max-width:460px;margin:24px;padding:44px 40px;background:#fff;border:1px solid #e3e8f0;border-radius:20px;text-align:center;box-shadow:0 10px 30px rgba(15,27,61,.06)}}
.ic{{width:64px;height:64px;margin:0 auto 20px;border-radius:50%;background:#fff4d6;display:flex;align-items:center;justify-content:center;font-size:30px}}
h1{{margin:0 0 10px;font-size:24px;letter-spacing:-.01em}}p{{margin:0;color:#5b6b80;font-size:15px;line-height:1.5}}
.up{{margin-top:24px;font-size:12px;color:#8a97ab}}
</style>
</head>
<body>
<div class="box"><div class="ic">🛠️</div><h1>Relatório em manutenção</h1><p>O relatório de Migração do legado de backup (Fases 4 e 5) está passando por ajustes e voltará em breve.</p><div class="up">Atualizado em {agora.strftime('%d/%m/%Y, %Hh')}</div></div>
</body>
</html>
'''
    SAIDA.write_text(html, encoding="utf-8")
    print(f"OK {SAIDA} — página de manutenção")


def main():
    if MANUTENCAO:
        return pagina_manutencao()
    local = sys.argv[sys.argv.index("--local") + 1] if "--local" in sys.argv else None
    metas = carregar(local)
    meta = next(m for m in metas if m["num"] == META_NUM)
    agora = datetime.now(BRT)
    hoje = agora.date()

    # progresso da meta (mesma regra do painel: média do % das fases)
    def prog_fase(f):
        if f["status"] == "shipped":
            return 1.0
        base = [a for a in f.get("ativ", []) if not a.get("fora_pct")]
        return (sum(a["status"] == "shipped" for a in base) / len(base)) if base else 0.0
    prog_meta = round(100 * sum(prog_fase(f) for f in meta["fases"]) / len(meta["fases"]))

    acts, fases = [], []
    for idx, f in enumerate(meta["fases"], start=1):
        mf = re.match(r"FASE0*(\d+)", f["n"])
        n = int(mf.group(1)) if mf else idx  # fase sem prefixo "FASEnn": vale a posição
        if n not in FASES_FOCO:
            continue
        fases.append({"n": n, "nome": f["n"].split(" - ", 1)[-1], "status": f["status"], "due": ms_to_date(f.get("due")),
                      "pct": round(100 * prog_fase(f)), "tot": len(f["ativ"]),
                      "ok": sum(a["status"] == "shipped" for a in f["ativ"])})
        ativs = f["ativ"] or [{"n": f["n"].split(" - ", 1)[-1], "id": f["id"], "status": f["status"], "due": f.get("due"),
                               "date_history": []}]  # fase sem atividades: a própria fase vira o item
        for a in ativs:
            hist = [ms_to_date(x) for x in a.get("date_history", [])]
            vig = ms_to_date(a.get("nova_previsao")) or ms_to_date(a.get("due"))  # due vazio = sem data
            acts.append({"fase": n, "n": a["n"], "id": a["id"], "st": STATUS.get(a["status"], a["status"]), "raw": a["status"],
                         "p": vig, "h": hist[:-1] if len(hist) > 1 and hist[-1] == vig else hist if vig and hist and hist[-1] != vig else [] })
    # histórico: datas anteriores à vigente
    for a in acts:
        a["h"] = [d for d in a["h"] if d and d != a["p"]]

    # Agrupa as etapas do mesmo node (ex.: retirada no ambiente antigo + adição no ambiente novo) em um único item
    padrao = re.compile(r"^(Retirada|Adição) node (\d+) ambiente (antigo|novo)$", re.I)
    grupos, ordem = {}, []
    for a in acts:
        m = padrao.match(a["n"])
        chave = (a["fase"], f"Node {m.group(2)}") if m else (a["fase"], a["n"])
        etapa = dict(a, rot=(f"{m.group(1).capitalize()} · ambiente {m.group(3).lower()}" if m else a["n"]))
        if chave not in grupos:
            grupos[chave] = []
            ordem.append(chave)
        grupos[chave].append(etapa)
    acts_etapas = acts
    acts = []
    for chave in ordem:
        et = sorted(grupos[chave], key=lambda e: (0 if e["rot"].startswith("Retirada") else 1))
        pend = [e for e in et if e["raw"] != "shipped"]
        if not pend:
            raw, st = "shipped", "Concluída"
        else:
            pri = {"blocked": 0, "in progress": 1, "in test": 1, "in review": 1, "in planning": 2, "backlog": 3}
            ref = min(pend, key=lambda e: pri.get(e["raw"], 3))
            raw, st = ref["raw"], ref["st"]
        datas_et = [e["p"] for e in pend if e["p"]]
        p = None if (pend and any(not e["p"] for e in pend)) else (max(datas_et) if datas_et else None)
        if not pend:
            ds = [e["p"] for e in et if e["p"]]
            p = max(ds) if ds else None
        acts.append({"fase": chave[0], "n": chave[1], "id": et[0]["id"], "st": st, "raw": raw, "p": p, "et": et,
                     "h": [d for e in et for d in e["h"]]})
    # Só entram no relatório (contagens, gráfico, tabela) os nodes; as demais atividades ficam de fora
    fora = [a["n"] for a in acts if not a["n"].startswith("Node ")]
    acts = [a for a in acts if a["n"].startswith("Node ")]
    tot = len(acts)
    concl = [a for a in acts if a["raw"] == "shipped"]
    andam = [a for a in acts if a["raw"] in ("in progress", "in planning", "in test", "in review")]
    nini = [a for a in acts if a["raw"] == "backlog"]
    bloq = [a for a in acts if a["raw"] == "blocked"]
    abertas = [a for a in acts if a["raw"] != "shipped"]
    sem_data = [a for a in abertas if not a["p"]]
    datas = sorted({a["p"] for a in abertas if a["p"]})
    ultima = max(datas) if datas else None
    prazo_meta = META_GERAL  # meta geral definida: 31/12/2026 (a meta do Painel é 30/11/2026)
    atrasada = prazo_meta and prazo_meta < hoje

    def ordena(a):
        return (a["fase"], a["p"] or date(2100, 1, 1), a["n"])
    acts.sort(key=ordena)

    # ---- dados para o JS
    js_acts = []
    for a in acts:
        js_acts.append({"n": a["n"], "fase": a["fase"], "st": a["st"], "raw": a["raw"], "p": a["p"].isoformat() if a["p"] else None,
                        "id": a["id"],
                        "et": [{"rot": e["rot"], "st": e["st"], "raw": e["raw"], "p": e["p"].isoformat() if e["p"] else None,
                                "h": [d.strftime("%d/%m/%Y") for d in e["h"]], "id": e["id"]} for e in a["et"]] if len(a["et"]) > 1 or a["et"][0]["h"] else []})

    # ---- gráfico por data vigente
    cols = []
    if sem_data:
        cols.append(("Sem data", "semdata", len(sem_data), "nd"))  # sem data sempre no início da fila
    for d in datas:
        _n = (d - hoje).days
        _em = "hoje" if _n <= 0 else ("em 1 dia" if _n == 1 else f"em {_n} dias")
        cols.append(((d.strftime("%d/%m/%y") if d.year != hoje.year else d.strftime("%d/%m")), d.isoformat(),
                     sum(1 for a in abertas if a["p"] == d), "d"))
    cols.append(("Concluídas", None, len(concl), "ok"))  # concluídas sempre no último pilar
    mx = max(c[2] for c in cols) or 1
    plot = ""
    for lbl, key, n, kind in cols:
        h = round(100 * n / mx * 0.82, 1)
        if kind == "ok":
            op, inner, cls = "concl", f'<div class="sm" style="height:{h}%;background:#86efac;border-radius:8px 8px 0 0"><span>{n}</span></div>', "col2"
        elif kind == "nd":
            op, inner, cls = "semdata", f'<div class="sm" style="height:{h}%;background:var(--s2);border-radius:8px 8px 0 0"><span style="color:#fff">{n}</span></div>', "col2"
        else:
            op, inner, cls = "d" + key, f'<div class="sr" style="height:{h}%"><span>{n}</span></div>', "col2"
        sub = {"ok": "feitas", "nd": "sem prazo", "d": ("1 node" if n == 1 else f"{n} nodes")}[kind]
        plot += f'<div class="{cls}" data-open="{op}"><div class="stk"><div class="tv">{n}</div>{inner}</div><div class="bl2">{lbl}<small>{sub}</small></div></div>\n'
    ncols = len(cols)

    # ---- donut
    C = 2 * 3.14159265 * 56
    segs = [("Concluídas", len(concl), "#86efac", "concl", "Entregues"),
            ("Em andamento / planejamento", len(andam), "var(--acc)", "andamento", "Já iniciadas"),
            ("Não iniciadas", len(nini), "var(--navy)", "naoiniciado", "Backlog"),
            ("Bloqueadas", len(bloq), "var(--s2)", "bloqueado", "Impedimento")]
    segs = [s for s in segs if s[1] > 0]
    off, circles, legend = 0.0, "", ""
    for nome, n, cor, op, sub in segs:
        ln = C * n / tot
        circles += f'<circle cx="75" cy="75" r="56" data-open="{op}" stroke="{cor}" stroke-dasharray="{max(ln-2,1):.1f} {C-max(ln-2,1):.1f}" stroke-dashoffset="{-off:.1f}"/>\n'
        off += ln
        legend += f'<div class="dl" data-open="{op}"><i style="background:{cor}"></i><div><b>{nome}</b><small>{sub}</small></div><em>{n}</em></div>\n'

    # ---- fases
    fases_html = ""
    for f in [x for x in fases if any(a["fase"] == x["n"] for a in acts)]:
        its = [a for a in acts if a["fase"] == f["n"]]
        f["tot"], f["ok"] = len(its), sum(1 for a in its if a["raw"] == "shipped")
        f["pct"] = round(100 * f["ok"] / f["tot"]) if f["tot"] else 0
        venc = f["due"] and f["due"] < hoje and f["pct"] < 100
        prazo = f"Prazo {br(f['due'])}" if f["due"] else "Sem prazo definido"
        tag = ' <span class="st v">Prazo vencido</span>' if venc else (' <span class="st">Sem prazo</span>' if not f["due"] else "")
        fases_html += (f'<div class="card sec" data-open="f{f["n"]}"><div class="sh"><div><h3>Fase {f["n"]} · {escape(f["nome"])}</h3>'
                       f'<p>{prazo} · {f["ok"]} de {f["tot"]} nodes concluídos{tag}</p></div><span class="tag">{f["pct"]}%</span></div>'
                       f'<div style="height:10px;border-radius:999px;background:var(--bg);overflow:hidden"><div style="height:100%;width:{max(f["pct"],1)}%;background:{"#16a34a" if f["pct"]==100 else "var(--navy)"};border-radius:999px"></div></div></div>\n')

    # ---- textos
    cor_dot, status_txt = ("#dc2626", "Prazo da meta vencido") if atrasada else (("#dc2626", f"Meta de {prazo_meta.strftime('%d/%m')} em risco") if (ultima and ultima > prazo_meta) else ("#16a34a", "No prazo"))
    frase = f"{len(concl)} de {tot} nodes concluídos."
    frase2 = ""
    if sem_data:
        frase2 = f"{len(sem_data)} sem data."
    MES = ["jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"]
    data_big = f'{prazo_meta.day} {MES[prazo_meta.month-1]}<small>{prazo_meta.year}</small>'
    depois = [a for a in abertas if a["p"] and a["p"] > prazo_meta]
    ate = [a for a in abertas if a["p"] and a["p"] <= prazo_meta]
    delta = (f"{len(depois)} {'node' if len(depois)==1 else 'nodes'} fora da meta · última data {br(ultima)}" if depois else f"Todos com data dentro da meta")
    if sem_data:
        delta += f" · {len(sem_data)} sem data"
    span_m = max((prazo_meta - hoje).days, 1)
    ult_ok = max((a["p"] for a in ate), default=None)
    pm = min(100, max(0, round(100 * (ult_ok - hoje).days / span_m, 1))) if ult_ok else 0
    n_ok = len(concl) + len(ate)
    _tt = len(acts); _tc = sum(1 for a in acts if a["raw"] == "shipped")
    _pg = round(100 * _tc / _tt) if _tt else 0
    ev_html = (f'<div class="evol"><div class="evh"><span class="evtit">Evolução da migração (fases 4 e 5)</span><b>{_pg}%</b></div><div class="evt"><i style="width:{_pg}%"></i></div><small>{_tc} de {_tt} concluídos</small></div>') if _tt else ""
    mini_html = (f'<div class="track"><div class="done" style="width:{pm}%"></div><div class="done" style="left:{pm}%;width:{100-pm}%;background:rgba(255,255,255,.45);border-radius:0 6px 6px 0"></div><div class="pin" style="left:{pm}%"></div></div>\n'
                 f'        <div class="lbls"><span style="position:absolute;left:0">Hoje {hoje:%d/%m}</span>'
                 + (f'<span style="position:absolute;left:{pm}%;transform:translateX(-100%);padding-right:14px;white-space:nowrap">{n_ok} de {tot} até <b>{br(ult_ok)}</b></span>' if ult_ok and 14 < pm < 92 else '')
                 + f'<span style="position:absolute;right:0"><b>Meta {prazo_meta:%d/%m}</b></span></div>')
    ult_nome = ", ".join(a["n"] for a in abertas if a["p"] == ultima) if ultima else ""

    css = BASE_CSS.read_text(encoding="utf-8")
    extra_css = f".plot{{grid-template-columns:repeat({ncols},1fr)!important}}.hero .forecast .date{{font-size:48px}}"

    sched_tag = f"{tot} nodes"
    quando = agora.strftime("%d/%m/%Y, %Hh")
    consultado = agora.strftime("%d/%m/%Y às %Hh%M")

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Binario Cloud | Relatório BKP — Fases 4 e 5</title>
{FAVICON}
<style>{css}{extra_css}</style>
</head>
<body>
<div class="wrap">
  <div class="top">
    <div class="brand">
      <div class="logo">BKP</div>
      <div><h1>Migração do legado de backup — Fases 4 e 5</h1><p>Status executivo para diretoria</p></div>
    </div>
    <div class="chips">
      <span class="chip"><span class="dot" style="background:{cor_dot};box-shadow:0 0 0 4px rgba(220,38,38,.15)"></span>Status <b>{status_txt}</b></span>
      <span class="chip hint">Clique nos dados para ver as atividades</span>
      <span class="chip">Atualizado em <b>{quando}</b></span>
    </div>
  </div>

  <section class="hero">
    <div class="card lead">
      <div>
        <div class="eyebrow">Resumo</div>
        <h2>{frase} <span>{frase2} Meta em {prog_meta}%.</span></h2>
      </div>
      <div class="objective" data-open="todos">Objetivo: <b>Ceph Replica no ambiente novo e descomissionamento do legado</b></div>
    </div>
    <div class="card forecast" data-open="abertas">
      <div class="lbl">Meta de conclusão</div>
      <div class="date">{data_big}</div>
      <span class="delta"><i style="background:#f87171"></i>{escape(delta)}</span>
      <div class="mini">
        {mini_html}
      </div>
      {ev_html}
    </div>
  </section>

  <section class="kpis k5">
    <div class="card kpi" data-open="todos"><div class="l"><i style="background:var(--ink)"></i>Total de nodes</div><div class="v">{tot}</div><div class="n">Node 01 a 09</div></div>
    <div class="card kpi" data-open="concl"><div class="l"><i style="background:#16a34a"></i>Concluídas</div><div class="v">{len(concl)}</div><div class="n">{round(100*len(concl)/tot)}% do total</div></div>
    <div class="card kpi" data-open="andamento"><div class="l"><i style="background:var(--acc)"></i>Em andamento / planejamento</div><div class="v">{len(andam)}</div><div class="n">{', '.join(a['n'] for a in andam)[:60]}</div></div>
    <div class="card kpi" data-open="naoiniciado"><div class="l"><i style="background:var(--navy)"></i>Não iniciadas</div><div class="v">{len(nini)}</div><div class="n">Backlog</div></div>
    <div class="card kpi" data-open="semdata"><div class="l"><i style="background:var(--s2)"></i>Sem data</div><div class="v">{len(sem_data)}</div><div class="n">Sem prazo no Painel de Metas</div></div>
  </section>

  <section class="row" style="grid-template-columns:1fr 1fr;margin-bottom:20px">
    {fases_html}
  </section>

  <section class="row">
    <div class="card sec">
      <div class="sh"><div><h3>Nodes abertos por data final</h3><p>Data replanejada atual no Painel de Metas · clique na barra para ver quais</p></div><span class="tag">{hoje:%d/%m} – {br(ultima)}</span></div>
      <div class="plot">
{plot}      </div>
    </div>

    <div class="card sec">
      <div class="sh"><div><h3>Nodes por status</h3><p>{tot} nodes</p></div></div>
      <div class="donutwrap">
        <div class="donut" data-open="todos">
          <svg viewBox="0 0 150 150" width="150" height="150" role="img" aria-label="{tot} atividades por status">
            <g transform="rotate(-90 75 75)" fill="none" stroke-width="16">
{circles}            </g>
          </svg>
          <div class="c"><b>{tot}</b><span>nodes</span></div>
        </div>
        <div class="dleg">
{legend}        </div>
      </div>
      <div class="callout" data-open="semdata">Sem data no Painel de Metas: {escape(", ".join(a["n"] for a in sem_data))}.</div>
    </div>
  </section>

  <section class="card sec" style="margin-bottom:20px">
    <div class="sh"><div><h3>Cronograma por node</h3><p>Data vigente e histórico de replanejamentos no Painel de Metas · clique em uma linha para detalhes</p></div><span class="tag">{sched_tag}</span></div>
    <div class="tw"><table class="sched" id="sched"></table></div>
  </section>

  <footer><span>Fonte: Painel de Metas 2026 · meta 06 (consultado em {consultado}) e ClickUp (meta Migração Ceph)</span><span>Cada node aparece uma única vez, com suas etapas (retirada no ambiente antigo e adição no ambiente novo); a data final é a da última etapa pendente. Fora da contagem: {escape(', '.join(fora)) if fora else 'nenhuma outra atividade'}</span></footer>
</div>
<div class="scrim" id="scrim"></div>
<aside class="drawer" id="drawer" aria-hidden="true" role="dialog">
  <div class="dh"><div><div class="k" id="dk"></div><h3 id="dt"></h3><p id="dp"></p></div><button class="x" id="dx" aria-label="Fechar">×</button></div>
  <div class="db" id="db"></div>
</aside>
<script>
const CU='https://app.clickup.com/t/';
const A={json.dumps(js_acts, ensure_ascii=False)};
const br=d=>d?d.split('-').reverse().join('/'):'A definir';
const abertas=()=>A.filter(a=>a.raw!=='shipped');
const G={{
 todos:{{k:'Total',t:'{tot} nodes',p:'{len(concl)} concluídas, {len(andam)} em andamento ou planejamento, {len(nini)} não iniciadas{(", "+str(len(bloq))+" bloqueadas") if bloq else ""}.',f:()=>A}},
 abertas:{{k:'Atividades abertas',t:'{len(abertas)} atividades abertas',p:'Última data replanejada: {br(ultima)}.',f:()=>abertas()}},
 concl:{{k:'Concluídas',t:'{len(concl)} atividades concluídas',p:'Entregues no Painel de Metas.',f:()=>A.filter(a=>a.raw==='shipped')}},
 andamento:{{k:'Em andamento / planejamento',t:'{len(andam)} atividades iniciadas',p:'Em execução ou em planejamento.',f:()=>A.filter(a=>['in progress','in planning','in test','in review'].includes(a.raw))}},
 naoiniciado:{{k:'Não iniciadas',t:'{len(nini)} atividades não iniciadas',p:'Backlog no Painel de Metas.',f:()=>A.filter(a=>a.raw==='backlog')}},
 bloqueado:{{k:'Bloqueadas',t:'{len(bloq)} atividades bloqueadas',p:'Status bloqueado no Painel de Metas.',f:()=>A.filter(a=>a.raw==='blocked')}},
 semdata:{{k:'Sem data',t:'{len(sem_data)} atividades sem data',p:'Ainda sem prazo definido no Painel de Metas.',f:()=>abertas().filter(a=>!a.p)}},
 f4:{{k:'Fase 4',t:'Migração de nodes de backup / clientes',p:'Todas as atividades da fase.',f:()=>A.filter(a=>a.fase===4)}},
 f5:{{k:'Fase 5',t:'Remoção dos últimos nodes do cluster',p:'Todos os itens da fase.',f:()=>A.filter(a=>a.fase===5)}}
}};
const $=id=>document.getElementById(id);
function esc(s){{return String(s).replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]))}}
function stc(s){{return s.raw==='shipped'?'st ok':(s.raw==='blocked'?'st v':(s.raw==='in progress'||s.raw==='in planning'?'st i':'st'));}}
function etapas(s){{ return (s.et||[]).map(e=>'<small><a href="'+CU+e.id+'" target="_blank" rel="noopener" style="font-weight:500">'+esc(e.rot)+'</a> · '+e.st+' · '+(e.raw==='shipped'&&!e.p?'—':br(e.p))+(e.h.length?' · replanejada '+e.h.length+'×: '+e.h.join(' → ')+' → '+br(e.p):'')+'</small>').join(''); }}
function tabela(list){{
  const rows=list.map(s=>'<tr><td><a href="'+CU+s.id+'" target="_blank" rel="noopener">'+esc(s.n)+'</a><small>Fase '+s.fase+'</small>'+etapas(s)+'</td><td><span class="'+stc(s)+'">'+s.st+'</span></td><td><span class="st">'+br(s.p)+'</span></td></tr>').join('');
  return '<table class="srvl"><thead><tr><th>Node</th><th>Status</th><th>Data final</th></tr></thead><tbody>'+rows+'</tbody></table><p style="font-size:12px;color:var(--mut);margin-top:14px">Clique no nome da etapa para abrir o card no ClickUp.</p>';
}}
function abrir(k){{
  let g=G[k];
  if(!g && k.startsWith('d')){{ const d=k.slice(1); g={{k:'Data vigente',t:'Atividades em '+br(d),p:'Data replanejada vigente no Painel de Metas.',f:()=>abertas().filter(a=>a.p===d)}}; }}
  if(!g && k.startsWith('srv:')){{ const s=A.find(x=>x.n===k.slice(4)); g={{k:'Fase '+s.fase,t:s.n,p:'',f:()=>[s]}}; }}
  if(!g) return;
  $('dk').textContent=g.k; $('dt').textContent=g.t; $('dp').textContent=g.p||'';
  $('db').innerHTML=tabela(g.f());
  $('drawer').classList.add('on'); $('scrim').classList.add('on'); $('drawer').setAttribute('aria-hidden','false');
}}
function fechar(){{ $('drawer').classList.remove('on'); $('scrim').classList.remove('on'); $('drawer').setAttribute('aria-hidden','true'); }}
(function(){{
  let html='<thead><tr><th>Fase</th><th>Node</th><th>Status</th><th>Data final</th><th>Etapas e replanejamentos</th></tr></thead><tbody>';
  A.forEach(s=>{{
    html+='<tr data-open="srv:'+esc(s.n)+'"><td>Fase '+s.fase+'</td><td><b>'+esc(s.n)+'</b></td><td><span class="'+stc(s)+'">'+s.st+'</span></td><td class="dt">'+(s.raw==='shipped'&&!s.p?'—':br(s.p))+'</td><td class="hs2" style="white-space:normal;min-width:300px">'+((s.et&&s.et.length)?s.et.map(e=>esc(e.rot)+': '+e.st+' · '+(e.raw==='shipped'&&!e.p?'—':br(e.p))+(e.h.length?' <span class="rp">'+e.h.length+'×</span>':'')).join('<br>'):'—')+'</td></tr>';
  }});
  html+='</tbody>'; $('sched').innerHTML=html;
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
    print(f"OK {SAIDA} — {tot} atividades, {len(concl)} concluídas, última data {br(ultima)}, {len(sem_data)} sem data")


if __name__ == "__main__":
    main()
