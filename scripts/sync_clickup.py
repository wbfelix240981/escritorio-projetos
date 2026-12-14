#!/usr/bin/env python3
"""
Sincroniza o % de progresso dos projetos vinculados ao ClickUp no index.html
do Escritório de Projetos - Binario Cloud.

Para cada projeto mapeado em PROJECTS, busca a lista correspondente no
ClickUp (API v2), calcula % = tarefas com status 'fechado' / total, e
atualiza:
  - o card na grade (card-pct e data-pct da barra)
  - o objeto de dados do modal (pct:, tag de %, e a linha "Progresso (ClickUp)")

Não mexe em nenhum outro texto (checklist, escopo, status manual, etc.) —
só nos números derivados do ClickUp.

Uso:
    CLICKUP_TOKEN=xxx python3 scripts/sync_clickup.py [--dry-run] [--file index.html]
"""
import os
import re
import sys
import json
import argparse
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta

CLICKUP_API = "https://api.clickup.com/api/v2"

# key = chave do objeto de dados no index.html (ex: migstorware:{...})
# list_id = ID da lista no ClickUp
PROJECTS = {
    # "migstorware" removido em 2026-11-26: colocado em HOLD (0%). Reativar aqui quando sair do Hold. Lista 901328225370.
    "ceph30":          "901328082201",
    # "claudiamelhoria" e "obsmelhoria" removidos em 2026-09-15: projetos colocados
    # em HOLD manualmente (pausados). Não devem ser sobrescritos pela sincronização
    # automática enquanto estiverem em Hold — reativar aqui quando saírem do Hold.
    "soprema":         "901328281164",
    "senai":           "901328281738",
    # "pleion" removido em 2026-10-27: finalizado manualmente a pedido (não sobrescrever na sincronização).
    "insper":          "901328340803",
    "neugebauer":      "901328018187",
    "btechcloud":      "901329035922",
    "neoviasolution":  "901328971347",
    "sopremafirewal":  "901328361858",
    # "apm" removido em 2026-10-30: finalizado manualmente a pedido (não sobrescrever na sincronização).
    # "amigoconnecting" removido em 2026-10-28: finalizado manualmente a pedido (não sobrescrever na sincronização).
    # "brainlaw" removido do painel em 2026-10-01 (frente retirada a pedido).
    # "senaishield" colocado em HOLD manualmente em 2026-10-30 (pausado). Reativar aqui ao sair do Hold: "senaishield": "901329087162",
    "desmob20":         "901329094841",
    # "grupoabl" removido em 2026-10-27: finalizado manualmente a pedido (não sobrescrever na sincronização).
    "mfavpn":           "901329173422",
    "algartelecom":     "901329196221",
    "bestsmart":        "901329181833",
    "rareyu":           "1400550000003133",
    "gslopes":          "1400550000004296",
    "digicon":          "1400550000004258",
    "r4digital":        "1400550000004767",
    "trapezio":         "1400550000005997",  # 2026-12-14: iniciado e vinculado à lista Trapezio (saiu do Hold)
    # "fspsce" removido em 2026-11-24: colocado em HOLD (aguardando assinatura de contrato). Reativar aqui quando sair do Hold.
    # "psdovidro" removido intencionalmente: projeto foi finalizado manualmente
    # em 2026-08-31 por decisão do escritório de projetos, mesmo com 2 tarefas
    # ainda abertas no ClickUp. Não deve ser sobrescrito pela sincronização.
    # "ceph30" (Migração Ceph) agora usa TASK_CHECKLISTS abaixo, não uma lista.
}

# Piso de % por projeto (nunca exibe menos que isso; só sobe). Remover a chave para voltar ao cálculo puro.
# Início fixado manualmente (AAAA-MM-DD): prevalece sobre a data de criação das tarefas no ClickUp.
# Pedido 2026-11-19: Fspsce começa em 19/11 (a lista foi criada em 11/11, antes do início real).
# Projetos sem 'Previsão término' (removida a pedido em 02/12/2026)
PREVISAO_OCULTA = {"desmob20"}
INICIO_FIXO = {
    "trapezio": "2026-12-14",  # início real em 14/12/2026 (tarefas do template foram criadas antes)
    # "fspsce": início removido em 2026-11-27 (Não iniciado)
}

PCT_PISO = {
    "soprema": 42,   # 2026-10-21: 4 tarefas novas derrubaram de 42% para 38%; mantido 42% a pedido
}

# key = chave do objeto de dados no index.html
# task_id = ID da tarefa no ClickUp cujo checklist define o % (resolved/total)
# OBS: "ceph30" (Otimização Ceph) voltou a usar lista completa (ver PROJECTS acima).
# "desmob20" (Desmobilização física 2.0) ganhou lista dedicada em 2026-09-16
# ("Migração Técnica da Cloud 2 para 3", 901329094841) e também foi movido pra
# PROJECTS acima — não precisa mais de checklist manual.
TASK_CHECKLISTS = {
}


def fetch_list_tasks(list_id, token):
    """Busca todas as tarefas (com paginação e closed) de uma lista do ClickUp."""
    tasks = []
    page = 0
    while True:
        url = f"{CLICKUP_API}/list/{list_id}/task?include_closed=true&subtasks=true&page={page}"
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": token,
                "User-Agent": "escritorio-projetos-sync/1.0",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            raise RuntimeError(f"HTTP {e.code} na lista {list_id} (page {page}): {body[:300]}")
        except urllib.error.URLError as e:
            raise RuntimeError(f"Erro de rede na lista {list_id} (page {page}): {e.reason}")
        page_tasks = data.get("tasks", [])
        tasks.extend(page_tasks)
        if not page_tasks or len(page_tasks) < 100:
            break
        page += 1
        if page > 20:  # trava de segurança
            break
    return tasks


def fetch_task_checklist(task_id, token):
    """Busca uma tarefa do ClickUp e retorna a lista de itens do(s) checklist(s)."""
    url = f"{CLICKUP_API}/task/{task_id}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": token,
            "User-Agent": "escritorio-projetos-sync/1.0",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        raise RuntimeError(f"HTTP {e.code} na tarefa {task_id}: {body[:300]}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"Erro de rede na tarefa {task_id}: {e.reason}")

    items = []
    for checklist in data.get("checklists", []):
        items.extend(checklist.get("items", []))
    return items


def calc_pct_checklist(items):
    """% = itens resolvidos / total de itens do checklist. Piso de 2% (nunca 0%)."""
    total = len(items)
    if total == 0:
        return 2, 0, total
    resolvidos = sum(1 for it in items if it.get("resolved"))
    pct = round(100 * resolvidos / total)
    pct = max(pct, 2)
    return pct, resolvidos, total


def update_modal_pct_checklist(html, key, new_pct, resolvidos, total):
    """Mesma lógica do update_modal_pct, mas com texto de checklist (resolvidos/total)."""
    marker = f"  {key}:{{"
    idx = html.find(marker)
    if idx == -1:
        return html, False
    next_key_match = re.search(r"\n  [a-zA-Z0-9_]+:\{", html[idx + len(marker):])
    window_end = idx + len(marker) + next_key_match.start() if next_key_match else min(len(html), idx + 4000)
    block = html[idx:window_end]
    changed = False

    new_block, n = re.subn(r"(title:'[^']*',pct:)(\d+)", rf"\g<1>{new_pct}", block, count=1)
    if n and new_block != block:
        changed = True
        block = new_block

    new_block2, n2 = re.subn(r"\['(\d+)%','(blue|green|orange)'\]", lambda m: f"['{new_pct}%','{m.group(2)}']", block, count=1)
    if n2 and new_block2 != block:
        changed = True
        block = new_block2

    novo_texto = f"{new_pct}% — {resolvidos} de {total} itens do checklist concluídos"
    new_block3, n3 = re.subn(r"\['📊','[^']*'\]", f"['📊','{novo_texto}']", block, count=1)
    if n3 and new_block3 != block:
        changed = True
        block = new_block3

    if changed:
        html = html[:idx] + block + html[window_end:]
    return html, changed


def calc_previsao_termino(tasks):
    """
    'Previsão término' = maior due_date (data de vencimento) entre as tarefas da lista.
    Retorna string 'YYYY-MM-DD' ou None se nenhuma tarefa tiver due_date preenchido
    (comum — a maioria das listas do ClickUp não usa esse campo).
    """
    br_tz = timezone(timedelta(hours=-3))
    datas = []
    for t in tasks:
        due = t.get("due_date")
        if due:
            try:
                dt = datetime.fromtimestamp(int(due) / 1000, tz=br_tz)
                datas.append(dt)
            except (ValueError, TypeError):
                continue
    if not datas:
        return None
    return max(datas).strftime("%Y-%m-%d")


def card_start(html, idx):
    """Início do card que contém a posição idx (evita 'vazar' para o card vizinho)."""
    j = html.rfind('<div class="card ', 0, idx)
    return j if j != -1 else max(0, idx - 3400)


# Projetos cujas datas das linhas "Início:"/"Previsão de término:" do modal foram definidas à mão (não sobrescrever).
MODAL_LINHAS_MANUAIS = {"rareyu"}


def patch_modal_rows(html, key, rotulo, valor_br):
    """Atualiza no modal (bloco key:{...}) o texto '<rotulo>: dd/mm/aaaa' para ficar igual ao card."""
    if key in MODAL_LINHAS_MANUAIS:
        return html, False
    marker = f"  {key}:{{"
    midx = html.find(marker)
    if midx == -1:
        return html, False
    nk = re.search(r"\n  [a-zA-Z0-9_]+:\{", html[midx + len(marker):])
    end = midx + len(marker) + nk.start() if nk else min(len(html), midx + 4000)
    block = html[midx:end]
    new_block = re.sub(rf"{rotulo}: [0-9]{{2}}/[0-9]{{2}}/[0-9]{{4}}", f"{rotulo}: {valor_br}", block)
    if new_block == block:
        return html, False
    return html[:midx] + new_block + html[end:], True


def update_previsao(html, key, previsao):
    """
    Atualiza a 'Previsão término' no card (span.prazo-valor mais próximo do anchor
    openModal('key')) e no modal (campo previsao: na definição do projeto).
    Se previsao for None, mantém '—' / null (não sobrescreve com vazio à toa, só
    grava quando há um valor real vindo do ClickUp).
    """
    if not previsao:
        return html, False
    changed = False
    previsao_fmt = previsao.split('-')[::-1]
    previsao_fmt = '/'.join(previsao_fmt)

    # --- CARD no grid ---
    anchor = f"openModal('{key}')"
    idx = html.find(anchor)
    if idx != -1:
        window_start = card_start(html, idx)
        window = html[window_start:idx]
        matches = list(re.finditer(r'<span class="prazo-valor">[^<]*</span>', window))
        if matches:
            m = matches[-1]
            abs_start = window_start + m.start()
            abs_end = window_start + m.end()
            novo = f'<span class="prazo-valor">{previsao_fmt}</span>'
            if html[abs_start:abs_end] != novo:
                html = html[:abs_start] + novo + html[abs_end:]
                changed = True

    # --- MODAL ---
    marker = f"  {key}:{{"
    midx = html.find(marker)
    if midx != -1:
        next_key_match = re.search(r"\n  [a-zA-Z0-9_]+:\{", html[midx + len(marker):])
        window_end = midx + len(marker) + next_key_match.start() if next_key_match else min(len(html), midx + 4000)
        block = html[midx:window_end]
        new_block, n = re.subn(r"previsao:(?:null|'[0-9-]*'),", f"previsao:'{previsao}',", block, count=1)
        if n and new_block != block:
            html = html[:midx] + new_block + html[window_end:]
            changed = True

    html, ch2 = patch_modal_rows(html, key, "Previsão de término", previsao_fmt)
    changed = changed or ch2
    return html, changed


def calc_inicio(tasks):
    """Data de início = data de criação da tarefa mais antiga da lista (America/Sao_Paulo), 'YYYY-MM-DD'."""
    from datetime import datetime, timezone, timedelta
    vals = []
    for t in tasks:
        try:
            vals.append(int(t.get("date_created")))
        except (TypeError, ValueError):
            pass
    if not vals:
        return None
    dt = datetime.fromtimestamp(min(vals) / 1000, tz=timezone(timedelta(hours=-3)))
    return dt.strftime("%Y-%m-%d")


def update_inicio(html, key, inicio):
    """Atualiza <span class="inicio-valor"> do card (se o card tiver o campo)."""
    if not inicio:
        return html, False
    idx = html.find(f"openModal('{key}')")
    if idx == -1:
        return html, False
    ws = card_start(html, idx)
    ms = list(re.finditer(r'<span class="inicio-valor">[^<]*</span>', html[ws:idx]))
    if not ms:
        return html, False
    m = ms[-1]
    novo = '<span class="inicio-valor">' + '/'.join(inicio.split('-')[::-1]) + '</span>'
    a, b = ws + m.start(), ws + m.end()
    html_antes = html
    if html[a:b] != novo:
        html = html[:a] + novo + html[b:]
    html, ch2 = patch_modal_rows(html, key, "Início", '/'.join(inicio.split('-')[::-1]))
    return html, (html != html_antes)


def calc_pct(tasks):
    """
    % = (fechadas * 1.0 + em_andamento * 0.5) / total, arredondado.
    Tarefas 'em andamento' contam como progresso parcial (peso 0.5), não só as fechadas.
    Regra do piso: nenhum projeto vinculado ao ClickUp fica em 0% — o mínimo exibido é 2%
    (representa que o projeto já foi iniciado/cadastrado), e só cresce a partir daí.
    Retorna (pct, fechado, em_andamento, total).
    """
    total = len(tasks)
    if total == 0:
        return 2, 0, 0, 0
    def status_of(t):
        return (t.get("status", {}).get("status") or "").strip().lower()
    fechado = sum(1 for t in tasks if status_of(t) in ("fechado", "closed", "complete", "concluído", "concluido", "concluida", "concluída", "done"))
    em_andamento = sum(1 for t in tasks if status_of(t) in ("em andamento", "in progress", "andamento"))
    pct = round(100 * (fechado * 1.0 + em_andamento * 0.5) / total)
    pct = max(pct, 2)  # piso: nunca mostrar 0%
    return pct, fechado, em_andamento, total

# ── Régua do painel da Algar (binario-cloud-algar.pages.dev) ─────────────────────────────
# Pedido 2026-11-09: o card da Algar tem que bater com o % do painel dedicado dela.
# Regras do painel: (1) só as atividades dos marcos entram — os próprios marcos ("Fase N") não contam;
# (2) subtarefas de atividades não contam (só filhas diretas dos marcos); (3) as Fases 5 e 6
# (Relatório de utilização de VMs / Alarmística de coleta + Jira) ficam fora (Fase 2 do projeto);
# (4) peso por status: concluída 100, revisão 75, em andamento 50, aguardando retorno 25, planejamento 10,
# aberta/bloqueada 0; rejeitadas ignoradas.
ALGAR_FORA_IDS = {"86aktjpk4", "86aktjpr4"}
ALGAR_FORA_NOME = re.compile(r"relat[óo]rio de utiliza[çc][ãa]o de vms|alarm[íi]stica de coleta", re.I)
_PESO_ALGAR = {"waiting": 0.25, "planejamento": 0.1, "em andamento": 0.5, "in progress": 0.5,
               "revisando": 0.75, "em revisão": 0.75, "em revisao": 0.75, "in review": 0.75}
_FECHADOS = ("fechado", "closed", "complete", "concluído", "concluido", "concluida", "concluída", "done")


def calc_pct_algar(tasks):
    """Retorna (pct, fechado, em_andamento, total) pela régua do painel da Algar."""
    def st(t):
        return (t.get("status", {}).get("status") or "").strip().lower()
    by = {t["id"]: t for t in tasks}
    def pai(t):
        pid = t.get("parent")
        return by.get(pid) if pid else None
    fases = {t["id"] for t in tasks if not pai(t)}                      # marcos (topo)
    fora = {t["id"] for t in tasks if t["id"] in ALGAR_FORA_IDS or ALGAR_FORA_NOME.search(t.get("name", ""))}
    principais = []
    for t in tasks:
        p = pai(t)
        if not p or p["id"] not in fases or p["id"] in fora:             # só filhas diretas de um marco que conta
            continue
        if st(t) in ("rejeitada", "rejected"):
            continue
        principais.append(t)
    total = len(principais)
    if total == 0:
        return 2, 0, 0, 0
    fechado = sum(1 for t in principais if st(t) in _FECHADOS)
    em_andamento = sum(1 for t in principais if st(t) in ("em andamento", "in progress", "revisando", "em revisão", "em revisao", "in review"))
    pontos = sum(1.0 if st(t) in _FECHADOS else _PESO_ALGAR.get(st(t), 0.0) for t in principais)
    pct = max(round(100 * pontos / total), 2)
    return pct, fechado, em_andamento, total


# BCP 2.0 Off (ceph30): % pelo Grafana (Portal Executivo de Inventário), definido em 26/11/2026:
# 445 recursos no início, 123 restantes -> (445-123)/445 = 72%. Atualizar GRAFANA_CEPH30_RESTANTES
# a cada atualização completa (o sync do ClickUp não enxerga o Grafana).
GRAFANA_CEPH30_TOTAL = 445
GRAFANA_CEPH30_RESTANTES = 123


def calc_pct_ceph30(tasks):
    pct, fechado, em_andamento, total = calc_pct(tasks)
    pct = round(100 * (GRAFANA_CEPH30_TOTAL - GRAFANA_CEPH30_RESTANTES) / GRAFANA_CEPH30_TOTAL)
    return pct, fechado, em_andamento, total


# Desmobilização física 2.0 (desmob20): % igual ao do Painel de Metas (meta 07 do Rafael),
# lido do repositório público do painel. Mesma regra do painel: média do % das fases; % da fase =
# atividades concluídas / atividades (exceto as marcadas fora_pct, ex. Atendimento Magalu).
METAS_RAFAEL_URL = "https://raw.githubusercontent.com/wbfelix240981/Binario_Cloud_Metas_de_Diretorias/main/automation/rafael.json"


def calc_pct_desmob20(tasks):
    pct, fechado, em_andamento, total = calc_pct(tasks)
    try:
        with urllib.request.urlopen(METAS_RAFAEL_URL, timeout=30) as r:
            metas = json.load(r)
        meta = next(m for m in metas if m.get("num") == 7)
        soma = 0.0
        for f in meta["fases"]:
            base = [a for a in f.get("ativ", []) if not a.get("fora_pct")]
            if f.get("status") == "shipped":
                soma += 1
            elif base:
                soma += sum(1 for a in base if a["status"] == "shipped") / len(base)
        pct = round(100 * soma / len(meta["fases"]))
    except Exception as e:
        print(f"  ⚠️ desmob20: não consegui ler o Painel de Metas ({e}) — usando % do ClickUp ({pct}%)")
    return pct, fechado, em_andamento, total


# Soprema: considerado CONCLUÍDO (100%) a pedido em 2026-11-27, mesmo com a tarefa "Assinatura da TEP"
# ainda em andamento no ClickUp. Remover esta linha de PCT_CUSTOM se for preciso voltar ao cálculo real.
def calc_pct_soprema(tasks):
    pct, fechado, em_andamento, total = calc_pct(tasks)
    return 100, fechado, em_andamento, total


PCT_CUSTOM = {"soprema": calc_pct_soprema, "algartelecom": calc_pct_algar, "ceph30": calc_pct_ceph30, "desmob20": calc_pct_desmob20}


def update_card_pct(html, key, new_pct):
    """Atualiza card-pct e data-pct do card na grade, localizado via openModal('key')."""
    anchor = f"openModal('{key}')"
    idx = html.find(anchor)
    if idx == -1:
        print(f"  ⚠️  Card de '{key}' não encontrado (openModal não existe) — pulando card.")
        return html, False

    window_start = card_start(html, idx)
    window = html[window_start:idx]

    changed = False

    # card-pct">NN%</span>  (pega a ÚLTIMA ocorrência antes do anchor)
    matches = list(re.finditer(r'card-pct">(\d+)%</span>', window))
    if matches:
        m = matches[-1]
        old_pct = m.group(1)
        if old_pct != str(new_pct):
            abs_start = window_start + m.start()
            abs_end = window_start + m.end()
            html = html[:abs_start] + f'card-pct">{new_pct}%</span>' + html[abs_end:]
            changed = True
            # reconstroi window/idx pois o html mudou de tamanho
            idx = html.find(anchor)
            window_start = card_start(html, idx)
            window = html[window_start:idx]

    # data-pct="NN" (bar-fill, última ocorrência antes do anchor)
    matches2 = list(re.finditer(r'data-pct="(\d+)"', window))
    if matches2:
        m = matches2[-1]
        old_pct = m.group(1)
        if old_pct != str(new_pct):
            abs_start = window_start + m.start()
            abs_end = window_start + m.end()
            html = html[:abs_start] + f'data-pct="{new_pct}"' + html[abs_end:]
            changed = True

    # regra: se % > 1, o card nunca pode ficar com pill "Não iniciado"
    if new_pct > 1:
        matches3 = list(re.finditer(r'<span class="pill pill-prog">○ Não iniciado</span>', window))
        if matches3:
            m = matches3[-1]
            abs_start = window_start + m.start()
            abs_end = window_start + m.end()
            html = html[:abs_start] + '<span class="pill pill-prog">● Em progresso</span>' + html[abs_end:]
            changed = True

    return html, changed


def update_modal_pct(html, key, new_pct, fechado, em_andamento, total):
    """Atualiza pct:, a tag de % e a linha 'Progresso (ClickUp)' no objeto de dados do modal."""
    marker = f"  {key}:{{"
    idx = html.find(marker)
    if idx == -1:
        print(f"  ⚠️  Modal de '{key}' não encontrado — pulando modal.")
        return html, False

    # janela de trabalho: da chave até o início do PRÓXIMO objeto de projeto
    # (linha "  outraChave:{" no início da linha), nunca ultrapassando esse limite
    next_key_match = re.search(r"\n  [a-zA-Z0-9_]+:\{", html[idx + len(marker):])
    if next_key_match:
        window_end = idx + len(marker) + next_key_match.start()
    else:
        window_end = min(len(html), idx + 4000)
    block = html[idx:window_end]
    changed = False

    # pct:NN,  logo após title:'...'
    new_block, n = re.subn(r"(title:'[^']*',\s*pct:)(\d+)", rf"\g<1>{new_pct}", block, count=1)
    if n and new_block != block:
        changed = True
        block = new_block

    # tag de porcentagem dentro de tags:[...]  ex: ['4%','blue']  ou ['Em progresso','green'],['4%','green']
    new_block2, n2 = re.subn(r"\['(\d+)%','(blue|green|orange)'\]", lambda m: f"['{new_pct}%','{m.group(2)}']", block, count=1)
    if n2 and new_block2 != block:
        changed = True
        block = new_block2

    # linha "Progresso (ClickUp)": ['📊', '...'] — regex resiliente a qualquer formato de texto anterior
    andamento_txt = f" + {em_andamento} em andamento" if em_andamento else ""
    novo_texto = f"{new_pct}% — {fechado} fechadas{andamento_txt} de {total} tarefas"
    new_block3, n3 = re.subn(
        r"\['📊','[^']*'\]",
        f"['📊','{novo_texto}']",
        block, count=1
    )
    if n3 and new_block3 != block:
        changed = True
        block = new_block3

    # regra: se % > 1, o modal nunca pode ficar com pill "Não iniciado"
    if new_pct > 1:
        new_block4, n4 = re.subn(
            r'pill:\'<span class="pill pill-prog">○ Não iniciado</span>\'',
            'pill:\'<span class="pill pill-prog">● Em progresso</span>\'',
            block, count=1
        )
        if n4 and new_block4 != block:
            changed = True
            block = new_block4

    if changed:
        html = html[:idx] + block + html[window_end:]

    return html, changed


def sync_finalized_state(html, key, new_pct):
    """
    Projeto (Cliente ou Estruturante) que chega a 100% deve:
      - ganhar pill "✓ Finalizado" (no card do grid E no modal)
      - ganhar completed:'YYYY-MM-DD' (data de hoje, só na primeira vez que bate 100%)
    Isso faz o card DESAPARECER automaticamente do grid ativo (enforceFinalizedRule,
    no JS do próprio site, já esconde qualquer card com pill-done) e aparecer nas
    visões de "Projetos Finalizados" (que filtram por completed / pill Finalizado).

    Se o projeto reabrir depois (pct cai de volta pra <100), desfaz o Finalizado
    automaticamente: volta o pill pra "Em progresso" e limpa o completed.
    """
    changed = False
    br_tz = timezone(timedelta(hours=-3))
    hoje = datetime.now(br_tz).strftime("%Y-%m-%d")

    # --- CARD no grid (localizado via openModal('key')) ---
    anchor = f"openModal('{key}')"
    idx = html.find(anchor)
    if idx != -1:
        window_start = card_start(html, idx)
        window = html[window_start:idx]
        if new_pct == 100:
            matches = list(re.finditer(r'<span class="pill pill-prog">[^<]*</span>', window))
        else:
            matches = list(re.finditer(r'<span class="pill pill-done">✓ Finalizado</span>', window))
        if matches:
            m = matches[-1]  # a ÚLTIMA ocorrência antes do anchor é a do card certo
            novo = '<span class="pill pill-done">✓ Finalizado</span>' if new_pct == 100 else '<span class="pill pill-prog">● Em progresso</span>'
            abs_start = window_start + m.start()
            abs_end = window_start + m.end()
            html = html[:abs_start] + novo + html[abs_end:]
            changed = True

    # --- MODAL (objeto de dados) ---
    marker = f"  {key}:{{"
    midx = html.find(marker)
    if midx != -1:
        next_key_match = re.search(r"\n  [a-zA-Z0-9_]+:\{", html[midx + len(marker):])
        window_end = midx + len(marker) + next_key_match.start() if next_key_match else min(len(html), midx + 4000)
        block = html[midx:window_end]
        block_changed = False

        if new_pct == 100:
            new_block, n1 = re.subn(
                r"pill:'<span class=\"pill pill-prog\">[^<]*</span>'",
                "pill:'<span class=\"pill pill-done\">✓ Finalizado</span>'",
                block, count=1
            )
            if n1 and new_block != block:
                block = new_block
                block_changed = True
            # só grava a data na PRIMEIRA vez que chega em 100% (completed:null,)
            new_block2, n2 = re.subn(r"completed:null,", f"completed:'{hoje}',", block, count=1)
            if n2 and new_block2 != block:
                block = new_block2
                block_changed = True
        else:
            new_block, n1 = re.subn(
                r"pill:'<span class=\"pill pill-done\">✓ Finalizado</span>'",
                "pill:'<span class=\"pill pill-prog\">● Em progresso</span>'",
                block, count=1
            )
            if n1 and new_block != block:
                block = new_block
                block_changed = True
            new_block2, n2 = re.subn(r"completed:'\d{4}-\d{2}-\d{2}',", "completed:null,", block, count=1)
            if n2 and new_block2 != block:
                block = new_block2
                block_changed = True

        if block_changed:
            html = html[:midx] + block + html[window_end:]
            changed = True

    return html, changed


def update_sync_timestamp(html):
    """
    Atualiza os spans #syncTimestampClientes e #syncTimestampEstruturante com a
    data/hora atual no horário de Brasília. Roda sempre, mesmo sem mudança de %,
    pra o indicador nunca ficar desatualizado. Não depende de nenhuma chamada de
    rede no navegador do visitante — o valor já vem pronto no HTML.
    """
    br_tz = timezone(timedelta(hours=-3))  # horário de Brasília (sem horário de verão)
    now = datetime.now(br_tz)

    meses = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
    data_curta = now.strftime("%d/%m/%Y")
    hora = now.strftime("%H:%M")
    texto = f"Atualizado em {data_curta}, {hora} (horário de Brasília)"

    changed = False
    for span_id in ("syncTimestampClientes", "syncTimestampEstruturante"):
        pattern = re.compile(r'(<div style="opacity:.75;" id="' + span_id + r'">)[^<]*(</div>)')
        new_html, n = pattern.subn(rf"\g<1>{texto}\g<2>", html, count=1)
        if n:
            html = new_html
            changed = True
        else:
            print(f"  ⚠️  Placeholder #{span_id} não encontrado — pulando.")
    return html, changed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default="index.html")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    token = os.environ.get("CLICKUP_TOKEN")
    if not token:
        print("ERRO: variável de ambiente CLICKUP_TOKEN não definida.")
        sys.exit(1)

    if not os.path.exists(args.file):
        print(f"ERRO: arquivo {args.file} não encontrado.")
        sys.exit(1)

    with open(args.file, "r", encoding="utf-8") as f:
        html = f.read()

    any_change = False
    any_error = False
    report = []

    for key, list_id in PROJECTS.items():
        try:
            tasks = fetch_list_tasks(list_id, token)
        except Exception as e:
            print(f"  ❌ {key} (lista {list_id}): falha ao buscar tarefas — {e}")
            any_error = True
            continue

        pct, fechado, em_andamento, total = PCT_CUSTOM.get(key, calc_pct)(tasks)
        # Piso manual (pedido em 2026-10-21): o % não cai abaixo do valor fixado, mesmo que
        # entrem tarefas novas na lista. Só sobe quando o cálculo real ultrapassar o piso.
        piso = PCT_PISO.get(key)
        if piso and pct < piso:
            print(f"  {key}: cálculo real {pct}% < piso {piso}% — mantendo {piso}%")
            pct = piso
        previsao = calc_previsao_termino(tasks)
        inicio = calc_inicio(tasks)
        inicio = INICIO_FIXO.get(key, inicio)

        html, changed_card = update_card_pct(html, key, pct)
        html, changed_modal = update_modal_pct(html, key, pct, fechado, em_andamento, total)
        html, changed_fin = sync_finalized_state(html, key, pct)
        if key in PREVISAO_OCULTA:
            changed_prev = False  # previsão de término removida a pedido (não repor a data do ClickUp)
        else:
            html, changed_prev = update_previsao(html, key, previsao)
        html, changed_ini = update_inicio(html, key, inicio)
        changed = changed_card or changed_modal or changed_fin or changed_prev or changed_ini

        status = "ATUALIZADO" if changed else "sem mudança"
        print(f"  {key}: {pct}% ({fechado} fechadas + {em_andamento} em andamento de {total}) — {status}")
        report.append({"key": key, "list_id": list_id, "pct": pct, "fechado": fechado, "em_andamento": em_andamento, "total": total, "changed": changed})

        if changed:
            any_change = True

    for key, task_id in TASK_CHECKLISTS.items():
        try:
            items = fetch_task_checklist(task_id, token)
        except Exception as e:
            print(f"  ❌ {key} (tarefa {task_id}): falha ao buscar checklist — {e}")
            any_error = True
            continue

        pct, resolvidos, total = calc_pct_checklist(items)

        html, changed_card = update_card_pct(html, key, pct)
        html, changed_modal = update_modal_pct_checklist(html, key, pct, resolvidos, total)
        html, changed_fin = sync_finalized_state(html, key, pct)
        changed = changed_card or changed_modal or changed_fin

        status = "ATUALIZADO" if changed else "sem mudança"
        print(f"  {key}: {pct}% ({resolvidos}/{total} itens do checklist) — {status}")
        report.append({"key": key, "task_id": task_id, "pct": pct, "resolvidos": resolvidos, "total": total, "changed": changed})

        if changed:
            any_change = True

    html, ts_changed = update_sync_timestamp(html)
    if ts_changed:
        any_change = True

    if args.dry_run:
        print("\n[DRY-RUN] Nenhum arquivo foi escrito.")
    elif any_change:
        with open(args.file, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"\n✅ {args.file} atualizado.")
    else:
        print("\nNada mudou — nenhuma escrita necessária.")

    # saída em JSON pra facilitar debug/logs do Actions
    print("\n" + json.dumps(report, ensure_ascii=False))

    if any_error:
        print("\n⚠️  Uma ou mais listas falharam ao buscar dados do ClickUp — verifique o CLICKUP_TOKEN e a conectividade.")
        sys.exit(1)

    sys.exit(0)


if __name__ == "__main__":
    main()
