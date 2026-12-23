#!/usr/bin/env python3
"""
Gera relatorios/desmobilizacao-fisica.html: relatório unificado "Desmobilização física | Backup + Cloud 2.0"
  - Cloud 2.0: meta 07 do Rafael (fases 2 e 3)  - Backup: meta 06 do Rafael (fase 4, só "Adição node")
Fonte: automation/rafael.json do Painel de Metas 2026.   Uso: python3 scripts/gerar_relatorio_unificado.py [--local rafael.json]
Também grava redirecionamentos nos endereços antigos (cloud20-status.html e bkp-fases-4-5.html).
"""
import base64, html as _h, json, re, sys, urllib.request
from datetime import datetime, timezone, timedelta, date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
URL = "https://raw.githubusercontent.com/wbfelix240981/Binario_Cloud_Metas_de_Diretorias/main/automation/rafael.json"
SAIDA = RAIZ / "relatorios" / "desmobilizacao-fisica.html"
FAVICON = (Path(__file__).parent / "templates" / "favicon.html").read_text(encoding="utf-8")
LOGO = base64.b64encode((Path(__file__).parent / "templates" / "logo.svg").read_bytes()).decode()
BRT = timezone(timedelta(hours=-3))
META_NODE, META_BKP = date(2026, 12, 31), date(2027, 6, 30)
DATA_FORCADA = {"86aknxqzy": date(2026, 12, 31), "86aknxxa8": date(2026, 12, 31)}  # ajustes manuais (srv-nvme-16 e srv-hdd-02)
REMAP = {date(2026, 12, 4): date(2026, 12, 18)}  # ajuste manual: previsões vencidas em 04/12 passam a 18/12
CSS = """
*{box-sizing:border-box;margin:0}body{background:#fff;max-width:1640px;margin:0 auto;font-family:"Segoe UI",Inter,Arial,sans-serif;color:#0f1b3d;padding:30px 40px 40px}
.top{display:flex;align-items:center;justify-content:space-between;height:70px}.top img{height:46px}.ttl{display:flex;align-items:center;gap:18px}
h1{font-size:34px;font-weight:800;letter-spacing:-.01em}h1 span{font-weight:400;color:#8b95ad}.upd{text-align:right;font-size:13px;color:#8b95ad}.upd b{display:block;font-size:17px;font-weight:400;margin-top:4px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-top:6px}
.hero{background:#0f1b3d;color:#fff;border-radius:16px;height:136px;padding:16px 26px;display:grid;grid-template-columns:1fr 1fr;gap:30px}
.hero .k{font-size:12px;letter-spacing:.14em;font-weight:700;color:#8fa3ff;text-transform:uppercase}.hero .d{font-size:44px;font-weight:800;margin-top:10px}.hero .d small{font-size:21px;font-weight:400;color:#c4cbe0}.hero .f{font-size:15px;color:#c4cbe0;margin-top:6px}.hero .f b{color:#fff}
.hero .ev{text-align:right}.hero .ev .p{font-size:38px;font-weight:800;margin-top:2px}.hero .tr{height:10px;border-radius:9px;background:rgba(255,255,255,.18);margin-top:6px;overflow:hidden}.hero .tr i{display:block;height:100%;background:#4ade80;border-radius:9px}.hero .ev small{display:block;text-align:left;margin-top:6px;font-size:13px;color:#c4cbe0}
.panel{background:#f3f5f8;border-radius:16px;padding:14px 20px;margin-top:10px}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.t{background:#fff;border:1px solid #e2e6ee;border-radius:10px;padding:8px 18px}.t b{display:block;font-size:31px;line-height:1.1}.t span{font-size:15px;color:#5b6783}
.t.g{background:#ecfdf3;border-color:#bbf7d0}.t.g b{color:#16a34a}.t.b{background:#eef2ff;border-color:#c7d7fb}.t.b b{color:#1d4ed8}
.sec{font-size:12px;letter-spacing:.14em;font-weight:700;color:#2f56e8;text-transform:uppercase;margin:12px 0 6px}
.sbar{display:flex;height:24px;gap:3px}.sbar i{font-style:normal;color:#fff;font-weight:700;font-size:13px;display:flex;align-items:center;justify-content:center;min-width:26px}.sbar i:first-child{border-radius:4px 0 0 4px}.sbar i:last-child{border-radius:0 4px 4px 0}
.leg{display:flex;gap:22px;margin-top:8px;font-size:14px;font-weight:600}.leg b{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px}.leg em{font-style:normal;font-weight:400;color:#5b6783}
.chart{background:#f3f5f8;border-radius:16px;padding:16px 26px;margin-top:10px;min-height:408px}.chart h3{font-size:20px}.chart p{font-size:14px;color:#8b95ad;margin-top:4px;min-height:38px}
.plot{display:flex;align-items:flex-end;justify-content:space-around;height:275px;margin-top:10px;border-bottom:1px solid #cfd5e1}.c{display:flex;flex-direction:column;align-items:center;width:70px}.tv{font-size:20px;font-weight:800;color:#44506b;margin-bottom:6px}.stk{display:flex;flex-direction:column;width:64px}
.sr{background:#0f1b3d;color:#fff;display:flex;align-items:center;justify-content:center;font-size:13px;border-radius:5px 5px 0 0}.sm{background:#9ca3af;color:#fff;display:flex;align-items:center;justify-content:center;font-size:13px}
.lbs{display:flex;justify-content:space-around;margin-top:8px}.bl{font-size:20px;color:#44506b;text-align:center;position:absolute}
.plot{position:relative}.gl{position:absolute;left:0;right:0;border-top:2px dashed #16a34a;z-index:2;pointer-events:none}
.lg{display:flex;gap:30px;margin-top:22px;font-size:14px;color:#44506b}.lg b{display:inline-block;width:12px;height:12px;margin-right:8px;vertical-align:-1px}
.c .bl{position:static;margin-top:10px;white-space:nowrap}.bl small{display:block;font-size:13px;color:#8b95ad;margin-top:-2px}
.sa{background:#dc2626;color:#fff;display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700;border-radius:5px 5px 0 0}.sa+.sr{border-radius:0}
.al{margin-top:12px;background:#fef2f2;border:1px solid #fecaca;border-radius:10px;padding:10px 14px;font-size:14px;color:#7f1d1d}.al b{color:#b91c1c}.al ul{margin:6px 0 0 18px;padding:0}.al li{margin:2px 0}
[data-n]{cursor:pointer}[data-n]:hover{filter:brightness(1.2);outline:2px solid #2f56e8;outline-offset:-2px}.t[data-n]:hover{outline-offset:0}
#pop{position:fixed;z-index:50;background:#fff;border:1px solid #cfd5e1;border-radius:12px;box-shadow:0 10px 30px rgba(15,27,61,.25);padding:14px 18px;max-width:420px;max-height:60vh;overflow:auto;display:none}#pop h4{font-size:15px;margin-bottom:8px;display:flex;justify-content:space-between;gap:16px}#pop h4 span{cursor:pointer;color:#8b95ad}#pop li{margin:3px 0 3px 18px;font-size:14px}#pop em{color:#8b95ad;font-style:normal}
.al.ok{background:#ecfdf3;border-color:#bbf7d0;color:#14532d}

@media(max-width:1100px){.grid{grid-template-columns:1fr}.hero{height:auto}.tiles{grid-template-columns:repeat(2,1fr)}body{padding:20px}}
.chart{height:auto;padding-bottom:20px}
"""


def d_ms(ms):
    return (datetime.fromtimestamp(ms / 1000, timezone.utc) + timedelta(hours=12)).date() if ms else None


def carregar(local=None):
    if local:
        return json.load(open(local, encoding="utf-8"))
    with urllib.request.urlopen(URL, timeout=30) as r:
        return json.load(r)


def vigente(a, usar_nova=True):
    hist = [d_ms(x) for x in a.get("date_history", []) if x]
    if usar_nova and a.get("nova_previsao"):
        return d_ms(a["nova_previsao"])
    return hist[-1] if hist else d_ms(a.get("due"))


def main():
    local = sys.argv[sys.argv.index("--local") + 1] if "--local" in sys.argv else None
    metas = carregar(local)
    m7 = next(m for m in metas if m["num"] == 7)
    m6 = next(m for m in metas if m["num"] == 6)
    agora = datetime.now(BRT)
    hoje = agora.date()
    fmt = lambda d: d.strftime("%d/%m") if d.year == hoje.year else d.strftime("%d/%m/%y")

    # ---------- Cloud 2.0 (meta 07)
    aberto, nomes_a, magalu, concl, total_f = [], [], 0, 0, 0
    fech_n, mag_n = [], []
    for f in m7["fases"]:
        fase_ev = re.search(r"FASE\s*0?([23])\b", f["n"], re.I)
        for a in f["ativ"]:
            fora = bool(a.get("fora_pct"))
            if fase_ev and not fora:
                total_f += 1
                concl += a["status"] == "shipped"
                if a["status"] == "shipped":
                    fech_n.append((a["n"], None))
            if a["status"] == "shipped":
                continue
            if fora:
                magalu += 1
                mag_n.append((a["n"], None))
            else:
                dt_a = DATA_FORCADA.get(a["id"]) or vigente(a, False)
                aberto.append(REMAP.get(dt_a, dt_a))
                nomes_a.append((a["n"], REMAP.get(dt_a, dt_a)))
    nR, nM = len(aberto), magalu

    def L(lst):
        return [n if not d else f"{n} · {fmt(d)}" for n, d in lst]

    def lk(titulo, lst):
        return f' data-t="{_h.escape(titulo, True)}" data-n="{_h.escape(json.dumps(L(lst), ensure_ascii=False), True)}"'

    def lk_c(cls, titulo, lst):
        return f' class="{cls}"' + lk(titulo, lst)

    ev_n = round(100 * concl / total_f) if total_f else 0
    atr_n = sorted([(d, n) for n, d in nomes_a if d and d < hoje])
    aN = len(atr_n)
    atr_nl = [(n, d) for d, n in atr_n]
    prazo_n = [(n, d) for n, d in nomes_a if not d or d >= hoje]
    cols_n, rest = [("Hoje", nR + nM, nR - aN, aN, prazo_n, atr_nl, mag_n, "Hoje")], nR
    for d in sorted({d for d in aberto if d and d > hoje}):
        rest = nR - sum(1 for x in aberto if x and hoje <= x <= d)
        cols_n.append((fmt(d), rest - aN + nM, rest - aN, 0, [(n, dd) for n, dd in prazo_n if not dd or dd > d], [], mag_n, "Após " + fmt(d)))
    cols_n.append(("Magalu", nM, 0, 0, [], [], mag_n, "Magalu"))

    # ---------- Backup (meta 06, fase 4, só "Adição node")
    f4 = next(f for f in m6["fases"] if re.match(r"FASE0*4\b", f["n"]))
    nodes = [a for a in f4["ativ"] if a["n"].startswith("Adição node")]
    conc_b = sum(1 for a in nodes if a["status"] == "shipped")
    fech_b = [(a["n"], None) for a in nodes if a["status"] == "shipped"]
    ab_n = [(a["n"], vigente(a)) for a in nodes if a["status"] != "shipped"]
    ab_b = [d for _, d in ab_n]
    ev_b = round(100 * conc_b / len(nodes)) if nodes else 0
    jun = [d for d in ab_b if d and d >= date(2027, 6, 1)]
    ate = [d for d in ab_b if not d or d < date(2027, 6, 1)]
    nA, nJ, nRJ = len(ab_b), len(jun), len(ate)
    atr_b = sorted([(d, n) for n, d in ab_n if d and d < hoje])
    aB = len(atr_b)
    atr_bl = [(n, d) for d, n in atr_b]
    jun_n = [(n, d) for n, d in ab_n if d and d >= date(2027, 6, 1)]
    prazo_b = [(n, d) for n, d in ab_n if (not d or d < date(2027, 6, 1)) and not (d and d < hoje)]
    cols_b, rest = [("Hoje", nA, nRJ - aB, aB, prazo_b, atr_bl, jun_n, "Hoje")], nRJ
    for d in sorted({d for d in ate if d and d > hoje}):
        rest = nRJ - sum(1 for x in ate if x and hoje <= x <= d)
        cols_b.append((fmt(d), rest - aB + nJ, rest - aB, 0, [(n, dd) for n, dd in prazo_b if not dd or dd > d], [], jun_n, "Após " + fmt(d)))
    cols_b.append(("Jun/27", nJ, 0, 0, [], [], jun_n, "Previstos jun/27"))
    _u = max([d for d in ate if d], default=hoje)
    ate_lbl = ["jan","fev","mar","abr","mai","jun","jul","ago","set","out","nov","dez"][_u.month - 1] + _u.strftime("/%y")

    # mesma escala (px por node) nos dois gráficos
    un = 190 / max(cols_n[0][1], cols_b[0][1], 1)

    def alerta(lista, tipo):
        if not lista:
            return ""
        altura = 45 + 19 * max(len(atr_n), len(atr_b))
        itens = ""
        for d, n in lista:
            atraso = (hoje - d).days
            plural = "s" if atraso > 1 else ""
            itens += f"<li>{n} <em>· previsto {fmt(d)} · {atraso} dia{plural} de atraso</em></li>"
        tit = f"{len(lista)} node com previsão vencida e ainda em aberto" if len(lista) == 1 else f"{len(lista)} nodes com previsão vencida e ainda em aberto"
        return f'<div class="al" style="min-height:{altura}px"><b>⚠ {tit}</b><ul>{itens}</ul></div>'

    LEG_ATR = '<span><b style="background:#dc2626"></b>Atrasados (previsão vencida)</span>'
    NOTA = " · em vermelho: atrasados (previsão vencida), fora das colunas seguintes"
    nota_n = NOTA if aN else ""
    nota_b = NOTA if aB else ""
    leg_n = LEG_ATR if aN else ""
    leg_b = LEG_ATR if aB else ""

    def bars(cols, base, rot):
        out = f'<div class="gl" style="bottom:{32 + round(un * base)}px"></div>'
        for lbl, tv, ret, atr, l_ret, l_atr, l_base, nome in cols:
            hr, hb, ha = round(un * ret), round(un * base), round(un * atr)
            out += (f'<div class="c"><div class="tv">{tv}</div><div class="stk">' + (f'<div class="sa"{lk("Atrasados · " + nome, l_atr)} style="height:{ha}px">{atr if ha >= 12 else ""}</div>' if atr else '')
                    + (f'<div class="sr"{lk(rot + " · " + nome, l_ret)} style="height:{hr}px">{ret if hr >= 12 else ""}</div>' if ret else '')
                    + f'<div class="sm"{lk("Permanecem · " + nome, l_base)} style="height:{hb}px">{base}</div></div><div class="bl">{lbl}<small{"" if lbl == "Hoje" else " style=visibility:hidden"}>{hoje:%d/%m}</small></div></div>')
        return out

    def stat(segs):
        return (''.join(f'<i{lk(n, l)} style="flex:{v};background:{c}">{v}</i>' for n, v, c, l in segs if v),
                ''.join(f'<span><b style="background:{c}"></b>{n} <em>{v}</em></span>' for n, v, c, l in segs if v))
    sn, ln = stat([("Concluídos", concl, "#4ade80", fech_n), ("Em andamento", nR - aN, "#2563eb", prazo_n), ("Atrasados", aN, "#dc2626", atr_nl), ("Atendimento Magalu", nM, "#6b7280", mag_n)])
    sb, lb = stat([("Concluídas", conc_b, "#4ade80", fech_b), ("Em andamento", nA - aB, "#2563eb", prazo_b + jun_n), ("Atrasadas", aB, "#dc2626", atr_bl)])
    dias = lambda d: (d - hoje).days
    quando = agora.strftime("%d/%m/%y, %Hh")

    html = f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Binario Cloud | Desmobilização física – Cloud 2.0 + Backup</title>
{FAVICON}
<style>{CSS}</style></head><body>
<div class="top"><div class="ttl"><img src="data:image/svg+xml;base64,{LOGO}" alt="Binario Cloud"><h1>Desmobilização física <span>| Cloud 2.0 + Backup</span></h1></div><div class="upd">Atualizado em:<b>{quando}</b></div></div>
<div class="grid">
<div>
 <div class="hero"><div><div class="k">Cloud 2.0 · Migração para Cloud 3.0</div><div class="d">{META_NODE.day} {['jan','fev','mar','abr','mai','jun','jul','ago','set','out','nov','dez'][META_NODE.month-1]} <small>{META_NODE.year}</small></div><div class="f">Meta de conclusão · faltam <b>{dias(META_NODE)} dias</b></div></div>
  <div class="ev"><div class="p">{ev_n}%</div><div class="tr"><i style="width:{ev_n}%"></i></div><small>{concl} de {total_f} concluídos</small></div></div>
 <div class="panel"><div class="tiles"><div{lk_c("t g", "Já migrados", fech_n)}><b>{concl}</b><span>já migrados</span></div><div{lk_c("t", "Na Cloud 2.0", nomes_a + mag_n)}><b>{nR + nM}</b><span>na Cloud 2.0</span></div><div{lk_c("t b", "Migram até " + META_NODE.strftime("%d/%m"), nomes_a)}><b>{nR}</b><span>migram até {META_NODE:%d/%m}</span></div><div{lk_c("t", "Ficam p/ Magalu", mag_n)}><b>{nM}</b><span>ficam p/ Magalu</span></div></div>
  <div class="sec">Status no Painel de Metas · {concl + nR + nM} nodes</div><div class="sbar">{sn}</div><div class="leg">{ln}</div></div>
 <div class="chart"><h3>Nodes na Cloud 2.0 por data de saída</h3><p>Nodes restantes após cada data de saída · hoje = {hoje:%d/%m}{nota_n}</p><div class="plot">{bars(cols_n, nM, 'A retirar')}</div><div class="lg"><span><b style="background:#0f1b3d"></b>A retirar</span>{leg_n}<span><b style="background:#9ca3af"></b>Atendimento Magalu (permanece)</span></div></div>
</div>
<div>
 <div class="hero"><div><div class="k">Backup</div><div class="d">{META_BKP.day} jun <small>{META_BKP.year}</small></div><div class="f">Meta de conclusão · faltam <b>{dias(META_BKP)} dias</b></div></div>
  <div class="ev"><div class="p">{ev_b}%</div><div class="tr"><i style="width:{ev_b}%"></i></div><small>{conc_b} de {len(nodes)} concluídas</small></div></div>
 <div class="panel"><div class="tiles"><div{lk_c("t g", "Concluídas", fech_b)}><b>{conc_b}</b><span>concluídas</span></div><div{lk_c("t", "Em aberto", ab_n)}><b>{nA}</b><span>em aberto</span></div><div{lk_c("t b", "Saem até " + ate_lbl, [(n, d) for n, d in ab_n if not d or d < date(2027, 6, 1)])}><b>{nRJ}</b><span>saem até {ate_lbl}</span></div><div{lk_c("t", "Previstos jun/27", jun_n)}><b>{nJ}</b><span>previstos jun/27</span></div></div>
  <div class="sec">Status no Painel de Metas · {conc_b + nA} nodes</div><div class="sbar">{sb}</div><div class="leg">{lb}</div></div>
 <div class="chart"><h3>Nodes da Fase 4 em aberto por data de conclusão</h3><p>Nodes em aberto após cada data de conclusão · hoje = {hoje:%d/%m}{nota_b}</p><div class="plot">{bars(cols_b, nJ, 'Com data definida')}</div><div class="lg"><span><b style="background:#0f1b3d"></b>Com data definida</span>{leg_b}<span><b style="background:#9ca3af"></b>Previstos para junho/27</span></div></div>

</div></div>
<div id="pop"><h4><b id="pt"></b><span onclick="this.parentNode.parentNode.style.display='none'">✕</span></h4><ul id="pl"></ul></div>
<script>
(function(){{var pop=document.getElementById('pop');
document.addEventListener('click',function(e){{var el=e.target.closest('[data-n]');
if(!el){{if(!e.target.closest('#pop'))pop.style.display='none';return;}}
var n=JSON.parse(el.getAttribute('data-n'));
document.getElementById('pt').textContent=el.getAttribute('data-t')+' ('+n.length+')';
document.getElementById('pl').innerHTML=n.length?n.map(function(x){{var i=x.indexOf(' · ');return '<li>'+(i<0?x:x.slice(0,i)+' <em>· '+x.slice(i+3)+'</em>')+'</li>';}}).join(''):'<li><em>Nenhum</em></li>';
pop.style.display='block';var r=el.getBoundingClientRect(),w=pop.offsetWidth,h=pop.offsetHeight;
var x=Math.min(Math.max(8,r.left+r.width/2-w/2),innerWidth-w-8),y=r.top-h-8;if(y<8)y=Math.min(r.bottom+8,innerHeight-h-8);
pop.style.left=x+'px';pop.style.top=y+'px';}});
document.addEventListener('keydown',function(e){{if(e.key==='Escape')pop.style.display='none';}});}})();
</script></body></html>"""
    SAIDA.write_text(html, encoding="utf-8")
    redir = '<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>Binario Cloud | Desmobilização física</title><meta http-equiv="refresh" content="0; url=desmobilizacao-fisica.html"><link rel="canonical" href="desmobilizacao-fisica.html"></head><body><p>Relatório movido: <a href="desmobilizacao-fisica.html">Desmobilização física | Backup + Cloud 2.0</a></p></body></html>'
    for nome in ("cloud20-status.html", "bkp-fases-4-5.html"):
        (RAIZ / "relatorios" / nome).write_text(redir, encoding="utf-8")
    print(f"OK {SAIDA} — Cloud 2.0: {concl}/{total_f} ({ev_n}%), {nR} migram, {nM} Magalu · Backup: {conc_b}/{len(nodes)} ({ev_b}%), {nA} em aberto")


if __name__ == "__main__":
    main()
