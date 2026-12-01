#!/usr/bin/env python3
"""
Gera relatorios/bkp-fases-4-5.html: relatório executivo das Fases 4 e 5 da meta 06 do Rafael
(Painel de Metas 2026 — "Concluir migração do legado de backup e descomissionar ambiente antigo").

Fonte: automation/rafael.json do repositório público do Painel de Metas.
Uso:  python3 scripts/gerar_relatorio_bkp.py [--local caminho/rafael.json]
O visual (CSS) é reaproveitado de relatorios/cloud20-status.html.
"""
import json, re, sys, urllib.request
from datetime import datetime, timezone, timedelta, date
from html import escape
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
URL = "https://raw.githubusercontent.com/wbfelix240981/Binario_Cloud_Metas_de_Diretorias/main/automation/rafael.json"
SAIDA = RAIZ / "relatorios" / "bkp-fases-4-5.html"
BASE_CSS = RAIZ / "relatorios" / "cloud20-status.html"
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


def main():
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
    for f in meta["fases"]:
        n = int(re.match(r"FASE0*(\d+)", f["n"]).group(1))
        if n not in FASES_FOCO:
            continue
        fases.append({"n": n, "nome": f["n"].split(" - ", 1)[-1], "status": f["status"], "due": ms_to_date(f.get("due")),
                      "pct": round(100 * prog_fase(f)), "tot": len(f["ativ"]),
                      "ok": sum(a["status"] == "shipped" for a in f["ativ"])})
        for a in f["ativ"]:
            hist = [ms_to_date(x) for x in a.get("date_history", [])]
            vig = ms_to_date(a.get("nova_previsao")) or ms_to_date(a.get("due"))  # due vazio = sem data
            acts.append({"fase": n, "n": a["n"], "id": a["id"], "st": STATUS.get(a["status"], a["status"]), "raw": a["status"],
                         "p": vig, "h": hist[:-1] if len(hist) > 1 and hist[-1] == vig else hist if vig and hist and hist[-1] != vig else [] })
    # histórico: datas anteriores à vigente
    for a in acts:
        a["h"] = [d for d in a["h"] if d and d != a["p"]]

    tot = len(acts)
    concl = [a for a in acts if a["raw"] == "shipped"]
    andam = [a for a in acts if a["raw"] in ("in progress", "in planning", "in test", "in review")]
    nini = [a for a in acts if a["raw"] == "backlog"]
    bloq = [a for a in acts if a["raw"] == "blocked"]
    abertas = [a for a in acts if a["raw"] != "shipped"]
    sem_data = [a for a in abertas if not a["p"]]
    datas = sorted({a["p"] for a in abertas if a["p"]})
    ultima = max(datas) if datas else None
    prazo_meta = ms_to_date(meta["due"])
    atrasada = prazo_meta and prazo_meta < hoje

    def ordena(a):
        return (a["fase"], a["p"] or date(2100, 1, 1), a["n"])
    acts.sort(key=ordena)

    # ---- dados para o JS
    js_acts = []
    for a in acts:
        js_acts.append({"n": a["n"], "fase": a["fase"], "st": a["st"], "raw": a["raw"], "p": a["p"].isoformat() if a["p"] else None,
                        "h": [d.strftime("%d/%m/%Y") for d in a["h"]], "id": a["id"]})

    # ---- gráfico por data vigente
    cols = [("Concluídas", None, len(concl), "ok")]
    for d in datas:
        cols.append((d.strftime("%d/%m/%y") if d.year != hoje.year else d.strftime("%d/%m"), d.isoformat(),
                     sum(1 for a in abertas if a["p"] == d), "d"))
    if sem_data:
        cols.append(("Sem data", "semdata", len(sem_data), "nd"))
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
        sub = {"ok": "feitas", "nd": "sem prazo", "d": ("1 atividade" if n == 1 else f"{n} atividades")}[kind]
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
    for f in fases:
        venc = f["due"] and f["due"] < hoje and f["pct"] < 100
        prazo = f"Prazo {br(f['due'])}" if f["due"] else "Sem prazo definido"
        tag = ' <span class="st v">Prazo vencido</span>' if venc else (' <span class="st">Sem prazo</span>' if not f["due"] else "")
        fases_html += (f'<div class="card sec" data-open="f{f["n"]}"><div class="sh"><div><h3>Fase {f["n"]} · {escape(f["nome"])}</h3>'
                       f'<p>{prazo} · {f["ok"]} de {f["tot"]} atividades concluídas{tag}</p></div><span class="tag">{f["pct"]}%</span></div>'
                       f'<div style="height:10px;border-radius:999px;background:var(--bg);overflow:hidden"><div style="height:100%;width:{max(f["pct"],1)}%;background:{"#16a34a" if f["pct"]==100 else "var(--navy)"};border-radius:999px"></div></div></div>\n')

    # ---- textos
    cor_dot, status_txt = ("#dc2626", "Prazo da meta vencido") if atrasada else ("#16a34a", "No prazo")
    frase = f"{len(concl)} de {tot} atividades das Fases 4 e 5 estão concluídas."
    frase2 = ""
    if sem_data:
        frase2 = f"{len(sem_data)} atividades da Fase 5 ainda não têm data."
    if ultima:
        meses = round((ultima - prazo_meta).days / 30.4) if prazo_meta else 0
        delta = f"{meses} meses após o prazo da meta ({br(prazo_meta)})" if meses > 0 else f"Prazo da meta: {br(prazo_meta)}"
        data_big = f'{ultima.day} {["jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"][ultima.month-1]}<small>{ultima.year}</small>'
    else:
        delta, data_big = "Sem datas replanejadas", "A definir"
    if sem_data:
        delta += f" · {len(sem_data)} sem data"
    ult_nome = ", ".join(a["n"] for a in abertas if a["p"] == ultima) if ultima else ""

    css = re.search(r"<style>(.*?)</style>", BASE_CSS.read_text(encoding="utf-8"), re.S).group(1)
    extra_css = f".plot{{grid-template-columns:repeat({ncols},1fr)!important}}.hero .forecast .date{{font-size:48px}}"

    sched_tag = f"{tot} atividades"
    quando = agora.strftime("%d/%m/%Y, %Hh")
    consultado = agora.strftime("%d/%m/%Y às %Hh%M")

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Migração do legado de backup — Fases 4 e 5 ({agora.strftime('%d/%m/%Y')})</title>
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
        <h2>{frase} <span>{frase2} A meta ({escape(meta['short'])}) está {prog_meta}% concluída no Painel de Metas.</span></h2>
      </div>
      <div class="objective" data-open="todos">Objetivo: <b>Ceph Replica no ambiente novo e descomissionamento do legado</b></div>
    </div>
    <div class="card forecast" data-open="abertas">
      <div class="lbl">Última data replanejada</div>
      <div class="date">{data_big}</div>
      <span class="delta"><i style="background:#f87171"></i>{escape(delta)}</span>
      <div class="mini">
        <div class="track"><div class="late" style="left:0"></div><div class="pin" style="left:0"></div></div>
        <div class="lbls"><span style="position:absolute;left:0">Hoje {hoje.strftime('%d/%m')}</span><span style="position:absolute;right:0"><b>{br(ultima)}</b></span></div>
      </div>
    </div>
  </section>

  <section class="kpis k5">
    <div class="card kpi" data-open="todos"><div class="l"><i style="background:var(--ink)"></i>Total de atividades</div><div class="v">{tot}</div><div class="n">Fases 4 e 5</div></div>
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
      <div class="sh"><div><h3>Atividades abertas por data vigente</h3><p>Data replanejada atual no Painel de Metas · clique na barra para ver quais</p></div><span class="tag">{hoje.strftime('%d/%m')} – {br(ultima)}</span></div>
      <div class="plot">
{plot}      </div>
    </div>

    <div class="card sec">
      <div class="sh"><div><h3>Atividades por status</h3><p>{tot} atividades nas Fases 4 e 5</p></div></div>
      <div class="donutwrap">
        <div class="donut" data-open="todos">
          <svg viewBox="0 0 150 150" width="150" height="150" role="img" aria-label="{tot} atividades por status">
            <g transform="rotate(-90 75 75)" fill="none" stroke-width="16">
{circles}            </g>
          </svg>
          <div class="c"><b>{tot}</b><span>atividades</span></div>
        </div>
        <div class="dleg">
{legend}        </div>
      </div>
      <div class="callout" data-open="semdata">Fase 5 inteira sem data: remoção dos últimos nodes e adição dos nodes 01, 03 e 06 no ambiente novo.</div>
    </div>
  </section>

  <section class="card sec" style="margin-bottom:20px">
    <div class="sh"><div><h3>Cronograma por atividade</h3><p>Data vigente e histórico de replanejamentos no Painel de Metas · clique em uma linha para detalhes</p></div><span class="tag">{sched_tag}</span></div>
    <div class="tw"><table class="sched" id="sched"></table></div>
  </section>

  <footer><span>Fonte: Painel de Metas 2026 · meta 06 (consultado em {consultado}) e ClickUp (meta Migração Ceph)</span><span>Data vigente = última data replanejada da atividade</span></footer>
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
 todos:{{k:'Total',t:'{tot} atividades nas Fases 4 e 5',p:'{len(concl)} concluídas, {len(andam)} em andamento ou planejamento, {len(nini)} não iniciadas{(", "+str(len(bloq))+" bloqueadas") if bloq else ""}.',f:()=>A}},
 abertas:{{k:'Atividades abertas',t:'{len(abertas)} atividades abertas',p:'Última data replanejada: {br(ultima)}.',f:()=>abertas()}},
 concl:{{k:'Concluídas',t:'{len(concl)} atividades concluídas',p:'Entregues no Painel de Metas.',f:()=>A.filter(a=>a.raw==='shipped')}},
 andamento:{{k:'Em andamento / planejamento',t:'{len(andam)} atividades iniciadas',p:'Em execução ou em planejamento.',f:()=>A.filter(a=>['in progress','in planning','in test','in review'].includes(a.raw))}},
 naoiniciado:{{k:'Não iniciadas',t:'{len(nini)} atividades não iniciadas',p:'Backlog no Painel de Metas.',f:()=>A.filter(a=>a.raw==='backlog')}},
 bloqueado:{{k:'Bloqueadas',t:'{len(bloq)} atividades bloqueadas',p:'Status bloqueado no Painel de Metas.',f:()=>A.filter(a=>a.raw==='blocked')}},
 semdata:{{k:'Sem data',t:'{len(sem_data)} atividades sem data',p:'Ainda sem prazo definido no Painel de Metas.',f:()=>abertas().filter(a=>!a.p)}},
 f4:{{k:'Fase 4',t:'Migração de nodes de backup / clientes',p:'Todas as atividades da fase.',f:()=>A.filter(a=>a.fase===4)}},
 f5:{{k:'Fase 5',t:'Descomissionamento final',p:'Todas as atividades da fase.',f:()=>A.filter(a=>a.fase===5)}}
}};
const $=id=>document.getElementById(id);
function esc(s){{return String(s).replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]))}}
function stc(s){{return s.raw==='shipped'?'st ok':(s.raw==='blocked'?'st v':(s.raw==='in progress'||s.raw==='in planning'?'st i':'st'));}}
function tabela(list){{
  const rows=list.map(s=>'<tr><td><a href="'+CU+s.id+'" target="_blank" rel="noopener">'+esc(s.n)+'</a><small>Fase '+s.fase+(s.h.length?' · Replanejado: '+s.h.join(' → ')+' → <b>'+br(s.p)+'</b>':'')+'</small></td><td><span class="'+stc(s)+'">'+s.st+'</span></td><td><span class="st">'+br(s.p)+'</span></td></tr>').join('');
  return '<table class="srvl"><thead><tr><th>Atividade</th><th>Status</th><th>Data vigente</th></tr></thead><tbody>'+rows+'</tbody></table><p style="font-size:12px;color:var(--mut);margin-top:14px">Clique no nome da atividade para abrir o card no ClickUp.</p>';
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
  let html='<thead><tr><th>Fase</th><th>Atividade</th><th>Status</th><th>Data vigente</th><th>Histórico de datas</th></tr></thead><tbody>';
  A.forEach(s=>{{
    html+='<tr data-open="srv:'+esc(s.n)+'"><td>Fase '+s.fase+'</td><td><b>'+esc(s.n)+'</b></td><td><span class="'+stc(s)+'">'+s.st+'</span></td><td class="dt">'+(s.raw==='shipped'&&!s.p?'—':br(s.p))+'</td><td class="hs2">'+(s.h.length?s.h.join(' → ')+' → '+br(s.p)+' <span class="rp">'+s.h.length+'×</span>':'—')+'</td></tr>';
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
