#!/usr/bin/env python3
"""
Gera relatorios/cloud20-status.html: relatório executivo da Desmobilização da Cloud 2.0
(meta 07 do Rafael no Painel de Metas 2026).

Fonte: automation/rafael.json do repositório público do Painel de Metas.
Uso:  python3 scripts/gerar_relatorio_cloud20.py [--local caminho/rafael.json]
CSS compartilhado: scripts/templates/relatorio.css
"""
import json, re, sys, urllib.request
from datetime import datetime, timezone, timedelta, date
from html import escape
from pathlib import Path
META_GERAL = date(2026, 12, 31)
FAVICON = (Path(__file__).parent/'templates'/'favicon.html').read_text(encoding='utf-8')

RAIZ = Path(__file__).resolve().parent.parent
URL = "https://raw.githubusercontent.com/wbfelix240981/Binario_Cloud_Metas_de_Diretorias/main/automation/rafael.json"
SAIDA = RAIZ / "relatorios" / "cloud20-status.html"
CSS = RAIZ / "scripts" / "templates" / "relatorio.css"
META_NUM = 7
BRT = timezone(timedelta(hours=-3))

# Ajustes manuais (a pedido) — têm prioridade sobre o Painel de Metas
DATA_FORCADA = {"86aknxqzy": date(2026, 12, 31), "86aknxxa8": date(2026, 12, 31)}  # srv-nvme-16: "último dia de julho de 2027" (era 31/07/2027; em 03/12/2026 passou a 31/12/2026, dentro da meta); srv-hdd-02: 31/12/2026 (pedido de 03/12/2026, dentro da meta)
OBS = {
    "srv-hdd-05": "Replanejado por atraso do srv-hdd-06.",
    "br-sp-02-node01": "Saiu de impedimento em 26/11; não fica para a Magalu.",
    "srv-nvme-16": "Saiu do Atendimento Magalu; data considerada: último dia de julho de 2027 (definida em 01/12/2026).",
}
STATUS = {"in progress": "Em andamento", "blocked": "Bloqueada", "backlog": "Não iniciado", "in planning": "Em andamento",
          "in test": "Em andamento", "in review": "Em andamento"}
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def d_ms(ms):
    return (datetime.fromtimestamp(ms / 1000, timezone.utc) + timedelta(hours=12)).date() if ms else None


def br(d):
    return d.strftime("%d/%m/%Y") if d else "A definir"


def carregar(local=None):
    if local:
        return json.load(open(local, encoding="utf-8"))
    with urllib.request.urlopen(URL, timeout=30) as r:
        return json.load(r)


def main():
    local = sys.argv[sys.argv.index("--local") + 1] if "--local" in sys.argv else None
    meta = next(m for m in carregar(local) if m["num"] == META_NUM)
    agora = datetime.now(BRT)
    hoje = agora.date()
    prazo = META_GERAL  # meta geral definida: 31/12/2026

    def fmt(d):
        return d.strftime("%d/%m") if d.year == hoje.year else d.strftime("%d/%m/%y")

    S = []
    for f in meta["fases"]:
        frente = "Compute" if re.search(r"Node", f["n"], re.I) and "Storage" not in f["n"] else "Storage"
        for a in f["ativ"]:
            if a["status"] == "shipped":
                continue
            hist = [d_ms(x) for x in a.get("date_history", []) if x]
            mg = bool(a.get("fora_pct"))
            vig = None if mg else (DATA_FORCADA.get(a["id"]) or (hist[-1] if hist else d_ms(a.get("due"))))
            anteriores = [d for d in hist if d != vig]
            S.append({"n": a["n"], "f": frente, "st": "Atendimento Magalu" if mg else STATUS.get(a["status"], a["status"]),
                      "p": vig, "h": anteriores, "id": a["id"], "m": mg, "obs": OBS.get(a["n"], "")})
    R = sorted([s for s in S if not s["m"]], key=lambda s: (s["p"] or date(2100, 1, 1), s["n"]))
    M = [s for s in S if s["m"]]
    S = R + M
    total, nR, nM = len(S), len(R), len(M)

    por_st = lambda st: [s for s in R if s["st"] == st]
    andam, nini, bloq = por_st("Em andamento"), por_st("Não iniciado"), por_st("Bloqueada")
    datas = sorted({s["p"] for s in R if s["p"]})
    ultima = max(datas) if datas else None
    no_prazo = [s for s in R if s["p"] and prazo and s["p"] <= prazo]
    fora_prazo = [s for s in R if not (s["p"] and prazo and s["p"] <= prazo)]
    max_ok = max((s["p"] for s in no_prazo), default=None)
    risco = bool(fora_prazo)

    def lista_datas(lst):
        ds = sorted({s["p"] for s in lst if s["p"]})
        if not ds:
            return "Sem data"
        t = [fmt(d) for d in ds]
        return "Saem em " + (t[0] if len(t) == 1 else ", ".join(t[:-1]) + " e " + t[-1])

    # ---- hero
    if risco:
        h2 = f"{total} nodes na Cloud 2.0<br>{nR} serão migrados para Cloud 3.0<br>{nM} permanecem para a Magalu"
        status_txt, cor = f"Meta de {prazo.strftime('%d/%m')} em risco", "220,38,38"
        meses = round((ultima - prazo).days / 30.4)
        delta = (f"{meses} meses após o prazo da meta ({br(prazo)})" if meses >= 1 else f"{(ultima-prazo).days} dias após o prazo da meta ({br(prazo)})")
        delta_cor = "#f87171"
    else:
        h2 = f"{total} nodes na Cloud 2.0<br>{nR} serão migrados para Cloud 3.0<br>{nM} permanecem para a Magalu"
        status_txt, cor = "No prazo", "22,163,74"
        delta = f"Antes da meta de {prazo.strftime('%d/%m')} · última saída: {R[-1]['n']}"
        delta_cor = "#4ade80"
    cor_hex = "#dc2626" if risco else "#16a34a"
    mag_chips = ''.join(f'<span>{escape(x["n"])}</span>' for x in M)
    mag_nomes = ", ".join(s["n"] for s in M)
    mag_nomes = mag_nomes.replace(", " + M[-1]["n"], " e " + M[-1]["n"]) if len(M) > 1 else mag_nomes
    # progresso da barra: de hoje até a previsão
    span = max((ultima - hoje).days, 1)
    pct_marker = min(100, max(0, round(100 * (max_ok - hoje).days / span, 1))) if (risco and max_ok) else 100
    ult_txt = f'{ultima.day} {MESES[ultima.month-1]}<small>{ultima.year}</small>'

    # ---- gráfico
    cols = [("Hoje", hoje.strftime("%d/%m"), "todos", total, nR, False)]
    def em_dias(d):
        n = (d - hoje).days
        return "hoje" if n <= 0 else ("em 1 dia" if n == 1 else f"em {n} dias")
    restante = nR
    for d in datas:
        sai = sum(1 for s in R if s["p"] == d)
        restante -= sai
        cols.append((fmt(d), f"{'migra 1' if sai == 1 else f'migram {sai}'}", "d" + d.isoformat(), restante + nM, restante, False))
    cols.append(("Magazine Luiza", f"ficam {nM}", "magalu", nM, 0, True))
    plot = ""
    for lbl, sub, op, tv, ret, goal in cols:
        hr, hm = round(100 * ret / total, 1), round(100 * nM / total, 1)
        plot += (f'        <div class="col2{" goal" if goal else ""}{" sai" if op.startswith("d") and not goal else ""}" data-open="{op}">\n          <div class="stk">\n'
                 f'            <div class="tv">{tv}</div>\n            <div class="sr" style="height:{hr}%">{f"<span>{ret}</span>" if ret and hr > 9 else ""}</div>\n'
                 f'            <div class="sm" style="height:{hm}%"><span>{nM}</span></div>\n          </div>\n'
                 f'          <div class="bl2">{lbl}<small>{sub}</small></div>\n        </div>\n')
    ncols = len(cols)
    # quebra de escala: se a última data estiver muito distante da anterior, mostra "N meses depois"
    leg_quebra = ''
    quebra = len(datas) >= 2 and (datas[-1] - datas[-2]).days > 60
    if quebra:
        meses = max(2, round((datas[-1] - datas[-2]).days / 30.4))
        gap = (f'        <div class="brk" aria-hidden="true"><i class="zl"></i><i class="zr"></i>'
               f'</div>\n')
        i = plot.rindex('        <div class="col2')
        plot = plot[:i] + gap + plot[i:]
        ncols += 1
        leg_quebra = f'<span><i style="background:none;border-left:2px dashed #9aa3b2;height:12px;width:0;border-radius:0"></i>Intervalo de {meses} meses sem saídas (de {fmt(datas[-2])} a {fmt(datas[-1])})</span>'
    gl = round(100 * nM / total, 1)

    # ---- donut
    Cc = 2 * 3.14159265 * 56
    segs = [("andamento", "var(--acc)", andam + bloq, "Em andamento", "Migração iniciada"),
            ("naoiniciado", "var(--navy)", nini, "Não iniciados", f"Com data até {fmt(max((s['p'] for s in nini if s['p']), default=hoje))}"),
            ("magalu", "#6b7280", M, "Atendimento Magalu", "Permanecem na 2.0")]
    off, circ, leg = 0.0, "", ""
    for op, cor_s, lst, nome, sub in segs:
        if not lst:
            continue
        ln = Cc * len(lst) / total
        circ += f'              <circle cx="75" cy="75" r="56" data-open="{op}" stroke="{cor_s}" stroke-dasharray="{max(ln-2,1):.1f} {Cc-max(ln-2,1):.1f}" stroke-dashoffset="{-off:.1f}"/>\n'
        leg += f'          <div class="dl" data-open="{op}"><i style="background:{cor_s}"></i><div><b>{nome}</b></div><em>{len(lst)}</em></div>\n'
        off += ln
    aria = ", ".join(f"{len(l)} {n.lower()}" for _, _, l, n, _ in segs if l)

    # ---- replanejamentos
    repl1 = sum(1 for s in R if len(s["h"]) >= 1)
    repl2 = sum(1 for s in R if len(s["h"]) >= 2)

    # ---- JS
    jsS = ",\n".join(" " + json.dumps({"n": s["n"], "f": s["f"], "st": s["st"], "p": s["p"].isoformat() if s["p"] else None,
                                       "h": [d.strftime("%d/%m/%Y") for d in s["h"]], "id": s["id"], **({"m": 1} if s["m"] else {}),
                                       **({"obs": s["obs"]} if s["obs"] else {})}, ensure_ascii=False) for s in S)
    G = {
        "todos": ("Total", f"{total} servidores na Cloud 2.0",
                  f"{len(andam) + len(bloq)} em andamento, {len(nini)} não iniciados e {nM} de atendimento Magalu.", "S"),
        "aretirar": ("Servidores a retirar", f"{nR} servidores a retirar",
                     f"Última data replanejada: {br(ultima)}.", "R"),
        "naoiniciado": ("Não iniciados", f"{len(nini)} servidores não iniciados", lista_datas(nini) + ".", "R.filter(s=>s.st==='Não iniciado')"),
        "andamento": ("Em andamento", f"{len(andam) + len(bloq)} servidores em andamento", lista_datas(andam + bloq) + ".", "R.filter(s=>s.st==='Em andamento'||s.st==='Bloqueada')"),
        "bloqueados": ("Bloqueados", f"{len(bloq)} servidores com status bloqueado", "Status no Painel de Metas. " + lista_datas(bloq) + ".", "R.filter(s=>s.st==='Bloqueada')"),
        "magalu": ("Permanecem na Cloud 2.0", f"{nM} servidores para atender a Magalu",
                   "Atendimento Magazine Luiza · sem prazo definido · não entram na contagem do projeto", "S.filter(s=>s.m)"),
    }
    restante = nR
    for d in datas:
        sai = sum(1 for s in R if s["p"] == d)
        restante -= sai
        if restante:
            G["d" + d.isoformat()] = (f"Lote de {fmt(d)}", f"{sai} servidor{'es saem' if sai > 1 else ' sai'} em {fmt(d)}",
                                      f"Restar{'ão' if restante > 1 else 'á'} {restante} servidor{'es' if restante > 1 else ''} a retirar.",
                                      f"R.filter(s=>s.p==='{d.isoformat()}')")
        else:
            G["d" + d.isoformat()] = (f"Lote de {fmt(d)}", f"Último{'s' if sai > 1 else ''} servidor{'es saem' if sai > 1 else ' sai'} em {fmt(d)}",
                                      "Conclusão do projeto" + (f": {round((d-prazo).days/30.4)} meses após a meta de {br(prazo)}." if d > prazo and (d - prazo).days > 45 else "."),
                                      f"R.filter(s=>s.p==='{d.isoformat()}')")
    jsG = ",\n".join(f" {json.dumps(k)}:{{k:{json.dumps(v[0], ensure_ascii=False)},t:{json.dumps(v[1], ensure_ascii=False)},p:{json.dumps(v[2], ensure_ascii=False)},f:()=>{v[3]}}}" for k, v in G.items())

    css = CSS.read_text(encoding="utf-8") + (f".plot{{grid-template-columns:repeat({ncols-2},1fr) 1.15fr 1fr!important}}" if quebra else f".plot{{grid-template-columns:repeat({ncols},1fr)!important}}")
    quando = agora.strftime("%d/%m/%Y, %Hh")
    consultado = agora.strftime("%d/%m/%Y às %Hh%M")

    span_m = max((prazo - hoje).days, 1)
    pm = min(100, max(0, round(100 * (max_ok - hoje).days / span_m, 1))) if max_ok else 0
    mini_html = (f'<div class="track"><div class="done" style="width:{pm}%"></div><div class="done" style="left:{pm}%;width:{100-pm}%;background:rgba(255,255,255,.45);border-radius:0 6px 6px 0"></div><div class="pin" style="left:{pm}%"></div></div>\n'
                 f'        <div class="lbls"><span style="position:absolute;left:0">Hoje {hoje:%d/%m}</span>'
                 + (f'<span style="position:absolute;left:{pm}%;transform:translateX(-100%);padding-right:14px;white-space:nowrap">{len(no_prazo)} de {nR} até <b>{fmt(max_ok)}</b></span>' if max_ok and 14 < pm < 92 else '')
                 + f'<span style="position:absolute;right:0"><b>Meta {prazo:%d/%m}</b></span></div>')
    # % atual da meta (mesma regra do painel): só os que serão migrados, sem os "fora_pct" (Atendimento Magalu)
    _soma = 0.0
    for _f in meta["fases"]:
        _base = [a for a in _f.get("ativ", []) if not a.get("fora_pct")]
        if _f.get("status") == "shipped":
            _soma += 1
        elif _base:
            _soma += sum(1 for a in _base if a["status"] == "shipped") / len(_base)
    pct_ok = round(100 * _soma / len(meta["fases"])) if meta["fases"] else 0
    # Evolução (%) das Fases 2 e 3: concluídos / total, sem os "fora_pct" (Magalu)
    _ev = []
    _tt = _tc = 0
    for _f in meta["fases"]:
        _m = re.search(r"FASE\s*0?([23])\b", _f["n"], re.I)
        if not _m:
            continue
        _b = [a for a in _f.get("ativ", []) if not a.get("fora_pct")]
        _c = sum(1 for a in _b if a["status"] == "shipped")
        _tt += len(_b); _tc += _c
        _rot = "Nodes" if _m.group(1) == "2" else "Storage nodes"
        _p = round(100 * _c / len(_b)) if _b else 0
        _ev.append(f'<div class="ev"><div class="evh"><span>Fase {_m.group(1)} · {_rot}</span><b>{_p}%</b></div><div class="evt"><i style="width:{_p}%"></i></div><small>{_c} de {len(_b)} concluídos</small></div>')
    _pg = round(100 * _tc / _tt) if _tt else 0
    ev_html = (f'<div class="evol"><div class="evh"><span class="evtit">Evolução da migração (fases 2 e 3)</span><b>{_pg}%</b></div><div class="evt"><i style="width:{_pg}%"></i></div><small>{_tc} de {_tt} concluídos</small></div>') if _tt else ""
    _dm = (prazo - hoje).days
    dias_meta = 'Meta vencida' if _dm < 0 else ('A meta é hoje' if _dm == 0 else f'Faltam <b>{_dm} dias</b> para a meta')
    _g = {}
    for _s in fora_prazo:
        _g.setdefault(_s["p"], []).append(_s["n"])
    _qtd_ok = str(nR) if len(no_prazo) == nR else f"{len(no_prazo)} de {nR}"
    _rows = [f'<div class="sr1"><i style="background:#86efac"></i><span><b>Até {prazo:%d/%m}</b> · {_qtd_ok} migram para o novo ambiente</span></div>']
    for _d in sorted(_g):
        _n = _g[_d]
        _rows.append(f'<div class="sr1"><i style="background:#fb923c"></i><span><b>{br(_d)}</b> · {len(_n)} {"migra" if len(_n) == 1 else "migram"} depois da meta ({", ".join(_n)})</span></div>')
    _rows.append(f'<div class="sr1"><i style="background:#6b7280"></i><span><b>Sem prazo</b> · {nM} {"fica" if nM == 1 else "ficam"} para a Magazine Luiza, sem prazo definido</span></div>')
    story_html = "".join(_rows)
    meta_txt = f'{prazo.day} {MESES[prazo.month-1]}<small>{prazo.year}</small>'
    if fora_prazo:
        delta_meta = f"{len(fora_prazo)} de {nR} fora da meta · última data {br(ultima)}"
    else:
        delta_meta = f"{nR} de {nR} dentro da meta · última data {br(ultima)}"
    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Binario Cloud | Relatório Desmobilização Cloud 2.0</title>
{FAVICON}
<style>{css}</style>
</head>
<body>
<div class="wrap">

  <div class="top">
    <div class="brand">
      <div class="logo">2.0</div>
      <div><h1>Desmobilização da Cloud 2.0</h1></div>
    </div>
    <div class="chips">
      <span class="chip">Atualizado em <b>{quando}</b></span>
    </div>
  </div>

  <section class="hero">
    <div class="card lead">
      <div class="eyebrow">Resumo</div>
      <div class="flow flow4">
        <div class="st fin" style="cursor:default"><b>{_tc}</b><span>já migrados</span></div>
        <i class="arr">+</i>
        <div class="st" data-open="todos"><b>{total}</b><span>ainda na Cloud 2.0</span></div>
        <i class="arr">→</i>
        <div class="st mig" data-open="aretirar"><b>{nR}</b><span>serão migrados para a Cloud 3.0</span></div>
        <div class="st mag" data-open="magalu"><b>{nM}</b><span>ficam para a Magalu</span></div>
      </div>
      <div class="split" aria-hidden="true"><i class="s1" style="flex:{nR}"></i><i class="s2" style="flex:{nM}"></i></div>
      <div class="objective obj2" data-open="magalu">
        <div class="orow"><span class="olab">Objetivo</span><span class="otxt">Migrar <b>{nR} nodes</b> para a Cloud 3.0 até <b>{prazo.strftime('%d/%m')}</b> (meta)</span></div>
        <div class="orow"><span class="olab ok">Magazine Luiza</span><span class="otxt">{nM} nodes permanecem para atendimento, <b>sem prazo definido</b></span></div>
        <div class="chips2">{mag_chips}</div>
      </div>
    </div>
    <div class="card forecast" data-open="aretirar">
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
      <div class="sh"><div><h3>Servidores na Cloud 2.0 por data de saída</h3><p>Dos {total} de hoje até os {nM} que ficam para a Magalu · clique na barra para ver quem sai</p></div></div>
      <div class="plot">
        <div class="goalline" style="bottom:{gl}%"></div>
{plot}      </div>
      <div class="leg2"><span><i style="background:var(--navy)"></i>A retirar</span><span><i style="background:var(--s3)"></i>Atendimento Magalu (permanecem)</span><span><i style="background:none;border-top:2px dashed #16a34a;height:0;width:16px;border-radius:0"></i>Meta: {nM} servidores na 2.0</span></div>
    </div>

    <div class="card sec">
      <div class="sh"><div><h3>Servidores na Cloud 2.0</h3><p>{total} hoje, por status no Painel de Metas</p></div></div>
      <div class="donutwrap">
        <div class="donut" data-open="todos">
          <svg viewBox="0 0 150 150" width="150" height="150" role="img" aria-label="{total} servidores: {aria}">
            <g transform="rotate(-90 75 75)" fill="none" stroke-width="16">
{circ}            </g>
          </svg>
          <div class="c"><b>{total}</b><span>servidores</span></div>
        </div>
        <div class="dleg">
{leg}        </div>
      </div>
    </div>
  </section>

  <section class="card sec" style="margin-bottom:20px">
    <div class="sh"><div><h3>Cronograma de saída por servidor</h3><p>Data replanejada vigente no Painel de Metas · clique em uma linha para detalhes</p></div><span class="tag">{nR} servidores</span></div>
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
// Datas replanejadas: Painel de Metas 2026, meta 07 ({consultado}); srv-nvme-16 e srv-hdd-02 em 31/12/2026, a pedido
const S=[
{jsS}
];
const br=d=>d?d.split('-').reverse().join('/'):'—';
const R=S.filter(s=>!s.m);
const G={{
{jsG}
}};
const $=id=>document.getElementById(id);
function esc(s){{return String(s).replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]))}}
function hist(s){{ if(!s.h.length) return ''; return s.h.map(esc).join(' → ')+' → <b>'+br(s.p)+'</b>'; }}
function stc(s){{ return s.st==='Bloqueada'?'st':(s.st==='Em andamento'?'st ok':(s.m?'st i':'st')); }}
function tabela(list){{
  const rows=list.map(s=>'<tr><td><a href="'+CU+s.id+'" target="_blank" rel="noopener">'+esc(s.n)+'</a>'+(s.h.length?'<small>Replanejado: '+hist(s)+'</small>':'')+(s.obs?'<small>'+esc(s.obs)+'</small>':'')+'</td><td>'+s.f+'</td><td><span class="'+stc(s)+'">'+s.st+'</span></td><td><span class="st">'+(s.p?br(s.p):'Permanece')+'</span></td></tr>').join('');
  return '<table class="srvl"><thead><tr><th>Servidor</th><th>Frente</th><th>Status</th><th>Saída</th></tr></thead><tbody>'+rows+'</tbody></table><p style="font-size:12px;color:var(--mut);margin-top:14px">Clique no nome do servidor para abrir o card no ClickUp.</p>';
}}
function abrir(k){{
  let g=G[k];
  if(!g && k.startsWith('srv:')){{ const s=S.find(x=>x.n===k.slice(4)); g={{k:s.f,t:s.n,p:s.obs||'',f:()=>[s]}}; }}
  if(!g) return;
  $('dk').textContent=g.k; $('dt').textContent=g.t; $('dp').textContent=g.p||'';
  $('db').innerHTML=tabela(g.f());
  $('drawer').classList.add('on'); $('scrim').classList.add('on'); $('drawer').setAttribute('aria-hidden','false');
}}
function fechar(){{ $('drawer').classList.remove('on'); $('scrim').classList.remove('on'); $('drawer').setAttribute('aria-hidden','true'); }}
(function(){{
  const t=$('sched');
  let html='<thead><tr><th>Saída</th><th>Servidor</th><th>Frente</th><th>Status</th><th>Histórico de datas</th></tr></thead><tbody>';
  R.forEach(s=>{{
    html+='<tr data-open="srv:'+esc(s.n)+'"><td class="dt">'+br(s.p)+'</td><td><b>'+esc(s.n)+'</b></td><td>'+s.f+'</td><td><span class="'+stc(s)+'">'+s.st+'</span></td><td class="hs2">'+(s.h.length?s.h.map(esc).join(' → ')+' → '+br(s.p)+' <span class="rp">'+s.h.length+'×</span>':'—')+'</td></tr>';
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
    print(f"OK {SAIDA} — {total} servidores ({nR} a retirar, {nM} Magalu), previsão {br(ultima)}, risco={risco}")


if __name__ == "__main__":
    main()
