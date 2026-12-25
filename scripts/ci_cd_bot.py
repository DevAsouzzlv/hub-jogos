#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Robô de CI/CD para o Hub de Jogos (Python puro, zero dependências externas).

Modos de uso:
  1) Somente CI (validação de sintaxe, banco de dados e testes funcionais):
     python3 scripts/ci_cd_bot.py ci

  2) CI + CD (valida tudo e publica no Cloudflare Pages se o CI passar):
     CLOUDFLARE_API_TOKEN=... python3 scripts/ci_cd_bot.py deploy \\
       --account-id SEU_ACCOUNT_ID --project hub-jogos-preview \\
       --preview-url https://hub-jogos-preview.pages.dev

  3) Modo Robô Contínuo (monitora novos commits e roda CI/CD automaticamente):
     CLOUDFLARE_API_TOKEN=... python3 scripts/ci_cd_bot.py watch \\
       --interval 60 --deploy --account-id SEU_ACCOUNT_ID --project hub-jogos-preview
"""

import argparse
import base64
import json
import mimetypes
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# =====================================================================
# 1. BLAKE3 PURO EM PYTHON (para upload direto na API Cloudflare Pages)
# =====================================================================
_IV = [
    0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
    0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
]
_MSG_PERM = [2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8]
_CHUNK_START = 1 << 0
_CHUNK_END = 1 << 1
_PARENT = 1 << 2
_ROOT = 1 << 3
_BLOCK_LEN = 64
_CHUNK_LEN = 1024


def _rotr32(x, n):
    return ((x >> n) | ((x << (32 - n)) & 0xFFFFFFFF)) & 0xFFFFFFFF


def _g(state, a, b, c, d, mx, my):
    state[a] = (state[a] + state[b] + mx) & 0xFFFFFFFF
    state[d] = _rotr32(state[d] ^ state[a], 16)
    state[c] = (state[c] + state[d]) & 0xFFFFFFFF
    state[b] = _rotr32(state[b] ^ state[c], 12)
    state[a] = (state[a] + state[b] + my) & 0xFFFFFFFF
    state[d] = _rotr32(state[d] ^ state[a], 8)
    state[c] = (state[c] + state[d]) & 0xFFFFFFFF
    state[b] = _rotr32(state[b] ^ state[c], 7)


def _round(state, m):
    _g(state, 0, 4, 8, 12, m[0], m[1])
    _g(state, 1, 5, 9, 13, m[2], m[3])
    _g(state, 2, 6, 10, 14, m[4], m[5])
    _g(state, 3, 7, 11, 15, m[6], m[7])
    _g(state, 0, 5, 10, 15, m[8], m[9])
    _g(state, 1, 6, 11, 12, m[10], m[11])
    _g(state, 2, 7, 8, 13, m[12], m[13])
    _g(state, 3, 4, 9, 14, m[14], m[15])


def _compress(cv, block_words, counter, block_len, flags):
    state = [
        cv[0], cv[1], cv[2], cv[3], cv[4], cv[5], cv[6], cv[7],
        _IV[0], _IV[1], _IV[2], _IV[3],
        counter & 0xFFFFFFFF, (counter >> 32) & 0xFFFFFFFF,
        block_len, flags,
    ]
    m = list(block_words)
    for r in range(7):
        _round(state, m)
        if r < 6:
            m = [m[i] for i in _MSG_PERM]
    for i in range(8):
        state[i] ^= state[i + 8]
        state[i + 8] ^= cv[i]
    return state


def _words_from_bytes(b):
    b = b + b"\x00" * (_BLOCK_LEN - len(b))
    return list(struct.unpack("<16I", b))


def _chunk_output(chunk_bytes, chunk_counter):
    cv = list(_IV)
    if len(chunk_bytes) == 0:
        return (cv, _words_from_bytes(b""), chunk_counter, 0, _CHUNK_START | _CHUNK_END)
    offset = 0
    blocks_compressed = 0
    while offset + _BLOCK_LEN < len(chunk_bytes):
        block = chunk_bytes[offset:offset + _BLOCK_LEN]
        flags = _CHUNK_START if blocks_compressed == 0 else 0
        cv = _compress(cv, _words_from_bytes(block), chunk_counter, _BLOCK_LEN, flags)[:8]
        offset += _BLOCK_LEN
        blocks_compressed += 1
    last_block = chunk_bytes[offset:]
    flags = _CHUNK_END | (_CHUNK_START if blocks_compressed == 0 else 0)
    return (cv, _words_from_bytes(last_block), chunk_counter, len(last_block), flags)


def _parent_output(left_cv, right_cv):
    return (list(_IV), left_cv + right_cv, 0, _BLOCK_LEN, _PARENT)


def _output_cv(out):
    return _compress(*out)[:8]


def _output_root_bytes(out):
    cv, bw, ctr, bl, fl = out
    words = _compress(cv, bw, ctr, bl, fl | _ROOT)[:8]
    return struct.pack("<8I", *words)


def blake3_hex(data: bytes) -> str:
    cv_stack = []
    if len(data) == 0:
        return _output_root_bytes(_chunk_output(b"", 0)).hex()
    total_chunks = (len(data) + _CHUNK_LEN - 1) // _CHUNK_LEN
    for idx in range(total_chunks):
        chunk = data[idx * _CHUNK_LEN:(idx + 1) * _CHUNK_LEN]
        out = _chunk_output(chunk, idx)
        if idx == total_chunks - 1:
            while cv_stack:
                out = _parent_output(cv_stack.pop(), _output_cv(out))
            return _output_root_bytes(out).hex()
        new_cv = _output_cv(out)
        t = idx + 1
        while (t & 1) == 0:
            new_cv = _output_cv(_parent_output(cv_stack.pop(), new_cv))
            t >>= 1
        cv_stack.append(new_cv)
    raise RuntimeError("unreachable")


# =====================================================================
# 2. PIPELINE DE CI (INTEGRAÇÃO CONTÍNUA)
# =====================================================================
def log_step(icon, msg):
    print(f"{icon} {msg}", flush=True)


def check_js_syntax(repo_dir: Path) -> list:
    errors = []
    js_files = sorted((repo_dir / "js").glob("*.js"))
    if not js_files:
        return ["Nenhum arquivo JS encontrado em js/"]
    for js_file in js_files:
        res = subprocess.run(
            ["node", "--check", str(js_file)],
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            errors.append(f"Erro de sintaxe em {js_file.name}: {res.stderr.strip()}")
    return errors


def check_html_assets(repo_dir: Path) -> list:
    errors = []
    index_path = repo_dir / "index.html"
    if not index_path.exists():
        return ["index.html não encontrado"]
    html = index_path.read_text(encoding="utf-8")
    # Verifica se arquivos locais referenciados em href/src existem
    refs = re.findall(r'(?:src|href)="(?!https?://|data:|#)([^"]+)"', html)
    for ref in refs:
        clean_ref = ref.split("?")[0].lstrip("/")
        if not (repo_dir / clean_ref).exists():
            errors.append(f"Asset ausente referenciado em index.html: {ref}")
    return errors


def check_data_and_functional_tests(repo_dir: Path) -> list:
    """Executa validação do banco de dados e testes funcionais das regras em Node.js."""
    node_script = r"""
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const repoDir = process.argv[1];
const errors = [];

// Mock leve de DOM/Storage para testar filters.js e game.js em isolamento
const storageMap = new Map();
const localStorageMock = {
  getItem: (k) => (storageMap.has(k) ? storageMap.get(k) : null),
  setItem: (k, v) => storageMap.set(k, String(v)),
  removeItem: (k) => storageMap.delete(k),
  clear: () => storageMap.clear(),
};

function makeEl(id = "") {
  return {
    id,
    innerHTML: "",
    textContent: "",
    style: {},
    disabled: false,
    scrollTop: 0,
    listeners: {},
    classList: { toggle() {}, add() {}, remove() {} },
    addEventListener(ev, fn) { (this.listeners[ev] = this.listeners[ev] || []).push(fn); },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    click() {},
  };
}

const elCache = {
  card: makeEl("card"),
  main: makeEl("main"),
  prox: makeEl("prox"),
  revelar: makeEl("revelar"),
  again: makeEl("again"),
  trocar: makeEl("trocar"),
  "btn-voltar": makeEl("btn-voltar"),
  sub: makeEl("sub"),
  "top-nav": makeEl("top-nav"),
};

const documentMock = {
  readyState: "complete",
  getElementById: (id) => elCache[id] || null,
  querySelectorAll: () => [],
  addEventListener: () => {},
};

const sandbox = {
  console,
  Math,
  Date,
  Set,
  Map,
  Array,
  Object,
  JSON,
  Boolean,
  Number,
  String,
  Uint32Array,
  crypto: { getRandomValues: (arr) => { arr[0] = Math.floor(Math.random() * 1e9); return arr; } },
  localStorage: localStorageMock,
  document: documentMock,
  alert: () => {},
  confirm: () => true,
  clearInterval: () => {},
  setInterval: () => 1,
};
sandbox.window = sandbox;

function loadJs(rel) {
  const code = fs.readFileSync(path.join(repoDir, rel), "utf8");
  vm.runInNewContext(code, sandbox, { filename: rel });
}

loadJs("js/data.js");
loadJs("js/filters.js");
loadJs("js/online.js");
loadJs("js/game.js");

const DB = vm.runInNewContext("THEME_DATABASE", sandbox);
const PARES = vm.runInNewContext("PARES", sandbox);
const getHintForWord = vm.runInNewContext("getHintForWord", sandbox);
const GameFilters = vm.runInNewContext("GameFilters", sandbox);
const HubGame = vm.runInNewContext("HubGame", sandbox);
const HubOnline = vm.runInNewContext("HubOnline", sandbox);

// 1) Integridade de THEME_DATABASE e PARES
const themeNames = Object.keys(DB);
if (themeNames.length < 15) {
  errors.push(`Esperados >= 15 temas, encontrados ${themeNames.length}`);
}

const warnings = [];
for (const tName of themeNames) {
  const t = DB[tName];
  const subs = Object.keys(t.subcategories || {});
  if (!subs.length) errors.push(`Tema sem subcategorias: ${tName}`);
  if (!Array.isArray(t.items) || !t.items.length) errors.push(`Tema sem itens: ${tName}`);
  const itemSet = new Set();
  for (const it of t.items) {
    if (!it.name) errors.push(`Item sem nome em ${tName}`);
    if (!subs.includes(it.sub)) errors.push(`Subcategoria inválida "${it.sub}" em ${tName}/${it.name}`);
    itemSet.add(it.name);
  }
  const pairs = PARES[tName] || [];
  let orphanCount = 0;
  for (const pair of pairs) {
    const parts = pair.split("|");
    if (parts.length !== 2 || !parts[0].trim() || !parts[1].trim()) {
      errors.push(`Par malformado em ${tName}: ${pair}`);
    } else if (!itemSet.has(parts[0]) || !itemSet.has(parts[1])) {
      orphanCount++;
    }
  }
  if (orphanCount > 0) {
    warnings.push(`${tName}: ${orphanCount} par(es) em PARES sem correspondência exata em THEME_DATABASE (coberto pelo fallback de Mímica)`);
  }
}

// 2) Teste de dicas distintas para múltiplos impostores
const sampleTheme = DB[themeNames[0]];
const sampleWord = sampleTheme.items[0].name;
const h1 = getHintForWord(sampleWord, "word", 0, []);
const h2 = getHintForWord(sampleWord, "word", 1, [h1]);
if (!h1 || !h2 || h1 === h2) {
  errors.push(`getHintForWord não retornou dicas distintas: "${h1}" vs "${h2}"`);
}

// 3) Teste funcional: navegação para modo_offline atualiza currentScreen e exibe botão Voltar
HubGame.showScreen("inicio", true);
HubGame.showScreen("modo_offline");
if (HubGame.currentScreen !== "modo_offline") {
  errors.push(`showScreen("modo_offline") falhou; currentScreen=${HubGame.currentScreen}`);
}
if (elCache["btn-voltar"].style.display === "none") {
  errors.push("Botão Voltar ficou oculto na tela modo_offline");
}

// 4) Teste funcional: atualização in-place do filtro não recria card.innerHTML (preserva scroll)
HubGame.filtroTemaAtual = themeNames[0];
HubGame.showScreen("filtro_tema");
const initialHtml = elCache.card.innerHTML;
const subKeys = Object.keys(DB[themeNames[0]].subcategories);
let renderFiltroCalls = 0;
const origRenderFiltro = HubGame.renderFiltroTema.bind(HubGame);
HubGame.renderFiltroTema = function(...args) {
  renderFiltroCalls++;
  return origRenderFiltro(...args);
};
const changeListeners = elCache.card.listeners["change"] || [];
const fakeChip = { classList: { toggle() {} } };
const fakeTarget = {
  checked: false,
  matches: (sel) => sel === "[data-filter-theme][data-filter-sub]",
  getAttribute: (attr) => (attr === "data-filter-theme" ? themeNames[0] : subKeys[0]),
  closest: () => fakeChip,
};
changeListeners.forEach((fn) => fn({ target: fakeTarget }));
HubGame.renderFiltroTema = origRenderFiltro;
if (renderFiltroCalls > 0) {
  errors.push("Mudar checkbox no filtro chamou renderFiltroTema() inteiro (causa reset do scroll para o topo)");
}
if (elCache.card.innerHTML !== initialHtml) {
  errors.push("Mudar checkbox no filtro sobrescreveu card.innerHTML");
}

// 4b) Teste funcional: clearAll + sair da tela restaura ao menos 1 categoria ativa
GameFilters.clearAll(themeNames[0]);
if (GameFilters.getActiveWordsCount(themeNames[0]) !== 0) {
  errors.push("clearAll não zerou a seleção temporária na tela de filtro");
}
HubGame.showScreen("temas");
if (GameFilters.getActiveWordsCount(themeNames[0]) === 0) {
  errors.push("Sair do filtro com 0 marcadas não restaurou categorias válidas");
}
GameFilters.selectAll(themeNames[0]);

// 5) Teste funcional: subtítulo é atualizado ao entrar em renderJogo()
HubGame.gameEnvironment = "offline";
HubGame.modo = "impostor";
HubGame.filtroTemaAtual = themeNames[0];
HubGame.showScreen("filtro_tema");
HubGame.iniciarPartida(themeNames[0]);
if (elCache.sub.textContent.includes("Personalize as categorias")) {
  errors.push(`Subtítulo ficou preso na tela de filtro durante a rodada: "${elCache.sub.textContent}"`);
}

// 6) Teste funcional: sortearMimica funciona em TODOS os temas mesmo sem pares internos no filtro
HubGame.modo = "mimica";
const origGetPairs = GameFilters.getPairsForTheme.bind(GameFilters);
GameFilters.getPairsForTheme = () => [];
try {
  for (const tName of themeNames) {
    HubGame.tema = tName;
    HubGame.sortearMimica();
    if (!HubGame.mmPal || HubGame.mmPal.length !== 2 || !HubGame.mmPal[0] || !HubGame.mmPal[1] || HubGame.mmPal[0] === HubGame.mmPal[1]) {
      errors.push(`sortearMimica() gerou par inválido em ${tName}: ${JSON.stringify(HubGame.mmPal)}`);
    }
  }
} catch (err) {
  errors.push(`sortearMimica() lançou exceção sem pares no filtro: ${err.message}`);
} finally {
  GameFilters.getPairsForTheme = origGetPairs;
}

// 7) Teste funcional: iniciarPartidaOnline em modo mimica distribui 2 palavras distintas (não IMPOSTOR)
HubGame.gameEnvironment = "online";
HubGame.modo = "mimica";
HubOnline.isOnline = true;
HubOnline.isHost = true;
HubOnline.players = [
  { id: "host", name: "Host", isHost: true },
  { id: "p2", name: "Ana", isHost: false },
  { id: "p3", name: "Bia", isHost: false },
];
let distributedMap = null;
const origDist = HubOnline.hostDistributeCards.bind(HubOnline);
HubOnline.hostDistributeCards = (map) => { distributedMap = map; };
try {
  HubGame.iniciarPartidaOnline();
  const cards = Object.values(distributedMap || {}).map((x) => x.card);
  if (!cards.length || cards.includes("IMPOSTOR")) {
    errors.push(`Mímica online distribuiu cartas inválidas: ${JSON.stringify(cards)}`);
  }
} catch (err) {
  errors.push(`iniciarPartidaOnline() em mimica lançou erro: ${err.message}`);
} finally {
  HubOnline.hostDistributeCards = origDist;
  HubGame.gameEnvironment = "offline";
}

// 8) Teste funcional: goBack durante jogo no modo pergunta volta para jogadores (não temas)
HubGame.gameEnvironment = "offline";
HubGame.modo = "pergunta";
HubGame.currentScreen = "jogo";
HubGame.goBack();
if (HubGame.currentScreen !== "jogadores") {
  errors.push(`goBack() no modo pergunta foi para "${HubGame.currentScreen}" em vez de "jogadores"`);
}

// 9) Teste funcional: memória persistente sobrevive a reload (com carta fechada) e recupera após Voltar acidental
HubGame.clearSessionState();
HubGame.gameEnvironment = "offline";
HubGame.modo = "impostor";
HubGame.iniciarPartida(themeNames[0]);
const savedCards = HubGame.cartas.slice();
HubGame.indiceAtual = 2;
HubGame.visivel = true; // simula recarregar com palavra aberta na tela
HubGame.visto = false;
HubGame.saveSessionState();

// Simula reload total da página
HubGame.currentScreen = "inicio";
HubGame.cartas = [];
HubGame.indiceAtual = 0;
HubGame.visivel = false;
const restored = HubGame.restoreSessionState();
if (!restored || HubGame.currentScreen !== "jogo" || HubGame.indiceAtual !== 2 || HubGame.cartas.length !== savedCards.length) {
  errors.push(`restoreSessionState() falhou ao restaurar partida: restored=${restored}, screen=${HubGame.currentScreen}, idx=${HubGame.indiceAtual}`);
}
if (HubGame.visivel !== false) {
  errors.push("restoreSessionState() deixou a carta visível (violação de privacidade após reload)");
}

// Simula clique acidental em Voltar durante a partida e retomada em 1 toque
HubGame.goBack();
if (!HubGame.lastInterruptedRound || HubGame.currentScreen !== "temas") {
  errors.push("goBack() durante jogo não salvou snapshot de partida interrompida");
}
const resumed = HubGame.resumeInterruptedRound();
if (!resumed || HubGame.currentScreen !== "jogo" || HubGame.indiceAtual !== 2 || HubGame.visivel !== false) {
  errors.push("resumeInterruptedRound() não recuperou a partida interrompida corretamente");
}

// 10) Teste funcional: botões X fecham avisos in-place e dismiss-interrupted limpa lastInterruptedRound
HubGame.goBack();
if (!elCache.card.innerHTML.includes("data-action=\"dismiss-interrupted\"")) {
  errors.push("Aviso de partida interrompida não renderizou botão X (dismiss-interrupted)");
}
let removedBox = false;
const fakeBox = { remove() { removedBox = true; } };
const clickListeners = elCache.card.listeners["click"] || [];
const fakeDismissBtn = {
  closest: (sel) => (sel === "[data-action]" ? fakeDismissBtn : (sel === ".dismissible-notice" ? fakeBox : null)),
  getAttribute: (attr) => (attr === "data-action" ? "dismiss-interrupted" : null),
};
clickListeners.forEach((fn) => fn({ target: fakeDismissBtn }));
if (!removedBox || HubGame.lastInterruptedRound !== null) {
  errors.push("dismiss-interrupted não removeu o aviso nem limpou lastInterruptedRound");
}
HubGame.clearSessionState();

if (errors.length) {
  console.error(JSON.stringify(errors, null, 2));
  process.exit(1);
}
console.log(JSON.stringify({ ok: true, themes: themeNames.length }));
"""
    res = subprocess.run(
        ["node", "-e", node_script, str(repo_dir)],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        try:
            return json.loads(res.stderr)
        except Exception:
            return [f"Falha nos testes Node: {(res.stderr or res.stdout).strip()}"]
    return []


def run_ci(repo_dir: Path) -> bool:
    log_step("🤖", f"Iniciando CI em {repo_dir}")
    all_errors = []

    log_step("1/3", "Validando sintaxe JavaScript (node --check)...")
    errs = check_js_syntax(repo_dir)
    all_errors.extend(errs)

    log_step("2/3", "Validando referências de assets em index.html...")
    errs = check_html_assets(repo_dir)
    all_errors.extend(errs)

    log_step("3/3", "Validando banco de dados e rodando testes funcionais...")
    errs = check_data_and_functional_tests(repo_dir)
    all_errors.extend(errs)

    if all_errors:
        log_step("❌", f"CI falhou com {len(all_errors)} erro(s):")
        for e in all_errors:
            print(f"   - {e}")
        return False

    log_step("✅", "CI aprovado! Todos os testes e validações passaram.")
    return True


# =====================================================================
# 3. PIPELINE DE CD (DEPLOY NO CLOUDFLARE PAGES)
# =====================================================================
def _http_json(url, method="GET", token=None, body=None):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} em {url}: {err_body}")


def _http_multipart(url, token, fields):
    boundary = "----HubJogosCICD" + uuid.uuid4().hex
    parts = []
    for name, value in fields.items():
        parts.append(f"--{boundary}\r\n".encode("utf-8"))
        parts.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        parts.append(value.encode("utf-8"))
        parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
    }
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} em {url}: {err_body}")


def stage_static_bundle(repo_dir: Path, staging_dir: Path, preview_url: str = None):
    shutil.copy2(repo_dir / "index.html", staging_dir / "index.html")
    shutil.copytree(repo_dir / "css", staging_dir / "css")
    shutil.copytree(repo_dir / "js", staging_dir / "js")
    for extra in ("og-preview.png", "og-preview.jpg", "favicon.ico", "favicon.svg"):
        src = repo_dir / extra
        if src.exists():
            shutil.copy2(src, staging_dir / extra)

    if preview_url:
        clean_url = preview_url.rstrip("/")
        idx_file = staging_dir / "index.html"
        html = idx_file.read_text(encoding="utf-8")
        html = html.replace("https://hub-jogos-iota.vercel.app", clean_url)
        idx_file.write_text(html, encoding="utf-8")


def run_deploy(repo_dir: Path, account_id: str, project: str, branch: str, preview_url: str = None) -> bool:
    api_token = os.environ.get("CLOUDFLARE_API_TOKEN") or os.environ.get("CF_DEPLOY_TOKEN")
    if not api_token:
        log_step("❌", "Variável CLOUDFLARE_API_TOKEN não definida.")
        return False

    commit_msg = "deploy: atualização automática via ci_cd_bot.py"
    git_res = subprocess.run(
        ["git", "-C", str(repo_dir), "log", "-1", "--pretty=%s"],
        capture_output=True,
        text=True,
    )
    if git_res.returncode == 0 and git_res.stdout.strip():
        commit_msg = git_res.stdout.strip()

    with tempfile.TemporaryDirectory(prefix="hub-jogos-cd-") as tmp:
        dist_dir = Path(tmp) / "dist"
        dist_dir.mkdir(parents=True, exist_ok=True)
        stage_static_bundle(repo_dir, dist_dir, preview_url=preview_url)

        files = {}
        manifest = {}
        for root, _, filenames in os.walk(dist_dir):
            for fn in sorted(filenames):
                full = Path(root) / fn
                rel = "/" + full.relative_to(dist_dir).as_posix()
                raw = full.read_bytes()
                b64 = base64.b64encode(raw).decode("ascii")
                ext = full.suffix.lstrip(".")
                key = blake3_hex((b64 + ext).encode("utf-8"))[:32]
                ctype, _ = mimetypes.guess_type(fn)
                files[key] = {
                    "key": key,
                    "value": b64,
                    "metadata": {"contentType": ctype or "application/octet-stream"},
                    "base64": True,
                    "size": len(b64),
                }
                manifest[rel] = key

        log_step("📦", f"Empacotados {len(manifest)} arquivos estáticos. Obtendo token de upload...")
        tok_res = _http_json(
            f"https://api.cloudflare.com/client/v4/accounts/{account_id}/pages/projects/{project}/upload-token",
            token=api_token,
        )
        jwt = tok_res["result"]["jwt"]

        all_hashes = list(files.keys())
        miss_res = _http_json(
            "https://api.cloudflare.com/client/v4/pages/assets/check-missing",
            method="POST",
            token=jwt,
            body={"hashes": all_hashes},
        )
        missing = miss_res.get("result", all_hashes)
        log_step("☁️", f"Assets alterados para upload: {len(missing)}/{len(all_hashes)}")

        batch = []
        batch_size = 0
        for h in missing:
            entry = files[h]
            payload = {
                "key": entry["key"],
                "value": entry["value"],
                "metadata": entry["metadata"],
                "base64": True,
            }
            if batch and batch_size + entry["size"] > 8_000_000:
                _http_json(
                    "https://api.cloudflare.com/client/v4/pages/assets/upload",
                    method="POST",
                    token=jwt,
                    body=batch,
                )
                batch = []
                batch_size = 0
            batch.append(payload)
            batch_size += entry["size"]
        if batch:
            _http_json(
                "https://api.cloudflare.com/client/v4/pages/assets/upload",
                method="POST",
                token=jwt,
                body=batch,
            )

        _http_json(
            "https://api.cloudflare.com/client/v4/pages/assets/upsert-hashes",
            method="POST",
            token=jwt,
            body={"hashes": all_hashes},
        )

        dep_res = _http_multipart(
            f"https://api.cloudflare.com/client/v4/accounts/{account_id}/pages/projects/{project}/deployments",
            token=api_token,
            fields={
                "manifest": json.dumps(manifest),
                "branch": branch,
                "commit_message": commit_msg,
            },
        )
        dep = dep_res.get("result", {})
        dep_id = dep.get("id")
        dep_url = dep.get("url")
        log_step("🚀", f"Deploy iniciado: {dep_url} (aguardando confirmação...)")

        for _ in range(15):
            time.sleep(2)
            st = _http_json(
                f"https://api.cloudflare.com/client/v4/accounts/{account_id}/pages/projects/{project}/deployments/{dep_id}",
                token=api_token,
            ).get("result", {})
            stage = st.get("latest_stage", {})
            if stage.get("name") == "deploy" and stage.get("status") == "success":
                log_step("✅", f"Deploy concluído com sucesso! URL: {dep_url}")
                return True
            if stage.get("status") == "failure":
                log_step("❌", f"Deploy falhou no estágio {stage.get('name')}")
                return False

        log_step("⚠️", f"Deploy ainda em processamento; acompanhe em {dep_url}")
        return True


# =====================================================================
# 4. MODO ROBÔ CONTÍNUO (WATCH)
# =====================================================================
def get_head_sha(repo_dir: Path) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
    )
    return res.stdout.strip() if res.returncode == 0 else ""


def run_watch(args):
    repo_dir = Path(args.repo).resolve()
    last_sha = None
    log_step("🤖", f"Robô CI/CD ativo monitorando {repo_dir} a cada {args.interval}s (Ctrl+C para parar)")
    while True:
        try:
            if args.pull:
                subprocess.run(["git", "-C", str(repo_dir), "pull", "--ff-only"], capture_output=True)
            sha = get_head_sha(repo_dir)
            if sha != last_sha:
                log_step("🔄", f"Novo commit detectado: {sha[:8]}")
                if run_ci(repo_dir):
                    if args.deploy:
                        run_deploy(repo_dir, args.account_id, args.project, args.branch, args.preview_url)
                last_sha = sha
            time.sleep(args.interval)
        except KeyboardInterrupt:
            log_step("👋", "Robô CI/CD encerrado pelo usuário.")
            return 0


def main():
    parser = argparse.ArgumentParser(description="Robô de CI/CD para o Hub de Jogos")
    parser.add_argument("--repo", default=str(ROOT), help="Diretório do repositório")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("ci", help="Roda apenas validação e testes automatizados")

    p_dep = sub.add_parser("deploy", help="Roda CI e, se aprovado, faz deploy no Cloudflare Pages")
    p_dep.add_argument("--account-id", required=True, help="Account ID da Cloudflare")
    p_dep.add_argument("--project", required=True, help="Nome do projeto no Cloudflare Pages")
    p_dep.add_argument("--branch", default="main", help="Branch alvo do deploy (padrão: main)")
    p_dep.add_argument("--preview-url", default=None, help="URL base para ajustar meta tags Open Graph no build")
    p_dep.add_argument("--skip-ci", action="store_true", help="Pula etapa de CI (não recomendado)")

    p_watch = sub.add_parser("watch", help="Roda em loop contínuo monitorando novos commits")
    p_watch.add_argument("--interval", type=int, default=60, help="Intervalo em segundos (padrão: 60)")
    p_watch.add_argument("--pull", action="store_true", help="Executa git pull --ff-only antes de checar")
    p_watch.add_argument("--deploy", action="store_true", help="Faz deploy automático após CI aprovado")
    p_watch.add_argument("--account-id", default="", help="Account ID da Cloudflare (se --deploy)")
    p_watch.add_argument("--project", default="", help="Projeto no Cloudflare Pages (se --deploy)")
    p_watch.add_argument("--branch", default="main", help="Branch alvo do deploy")
    p_watch.add_argument("--preview-url", default=None, help="URL base para Open Graph no build")

    args = parser.parse_args()
    repo_dir = Path(args.repo).resolve()

    if args.cmd == "ci":
        return 0 if run_ci(repo_dir) else 1

    if args.cmd == "deploy":
        if not args.skip_ci and not run_ci(repo_dir):
            log_step("🛑", "Deploy abortado porque o CI falhou.")
            return 1
        return 0 if run_deploy(repo_dir, args.account_id, args.project, args.branch, args.preview_url) else 1

    if args.cmd == "watch":
        if args.deploy and (not args.account_id or not args.project):
            parser.error("--deploy requer --account-id e --project")
        return run_watch(args)

    return 0


if __name__ == "__main__":
    sys.exit(main())
