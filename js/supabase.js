/**
 * HUB DE JOGOS - MÓDULO SUPABASE (BANCO DE DADOS EM NUVEM)
 * Conexão direta com Supabase para carregamento dinâmico de palavras,
 * temas e perguntas invertidas.
 *
 * Benefícios:
 * - Sincronização em segundo plano via REST API nativo (fetch) sem bibliotecas pesadas.
 * - Cache automático no localStorage (funciona 100% offline mesmo sem internet).
 * - Atualizações dinâmicas: novas palavras ou perguntas cadastradas no Supabase
 *   aparecem instantaneamente para os jogadores sem necessidade de novo deploy!
 */

const HubSupabase = {
  url: "https://grjacmwxphvyklrbukvo.supabase.co/rest/v1",
  anonKey: "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImdyamFjbXd4cGh2eWtscmJ1a3ZvIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTQ1OTEzOTAsImV4cCI6MjExMDE2NzM5MH0.64wOvckBQlIU07fxeHKZsayOtKAzaKqd2oe97j1Ttx4",
  isOnline: false,
  lastSync: null,
  cacheKey: "hub_supabase_cache_v2",

  getHeaders() {
    return {
      "apikey": this.anonKey,
      "Authorization": `Bearer ${this.anonKey}`,
      "Content-Type": "application/json"
    };
  },

  async init() {
    // 1. Aplica o cache salvo previamente no localStorage para disponibilidade instantânea
    this.loadFromCache();

    // 2. Busca dados atualizados da nuvem Supabase em segundo plano
    await this.syncFromCloud();
  },

  loadFromCache() {
    try {
      const raw = localStorage.getItem(this.cacheKey);
      if (!raw) return;
      const data = JSON.parse(raw);
      if (data && data.perguntas && data.perguntas.length) {
        this.applyPerguntas(data.perguntas);
      }
      if (data && data.pares) {
        this.applyPares(data.pares);
      }
      this.lastSync = data.timestamp || null;
      this.updateStatusBadge(true);
    } catch (e) {
      console.warn("HubSupabase: Falha ao carregar cache local:", e);
    }
  },

  async syncFromCloud() {
    try {
      // 1. Busca perguntas invertidas atualizadas do Supabase
      const resP = await fetch(`${this.url}/hub_perguntas?select=tema,pergunta,impostor&order=id.asc`, {
        headers: this.getHeaders()
      });
      let perguntasNovas = [];
      if (resP.ok) {
        perguntasNovas = await resP.json();
        if (perguntasNovas && perguntasNovas.length) {
          this.applyPerguntas(perguntasNovas);
          this.isOnline = true;
        }
      }

      // 2. Busca pares atualizados do Supabase
      let paresList = [];
      try {
        const resPares = await fetch(`${this.url}/hub_pares?select=tema,pares`, {
          headers: this.getHeaders()
        });
        if (resPares.ok) {
          paresList = await resPares.json();
          if (paresList && paresList.length) {
            this.applyPares(paresList);
          }
        }
      } catch (e) {
        // Pares opcionais
      }

      // 3. Salva no localStorage para uso offline instantâneo
      const cacheData = {
        timestamp: Date.now(),
        perguntas: typeof PERGUNTAS_INVERTIDAS !== "undefined" ? PERGUNTAS_INVERTIDAS : perguntasNovas,
        pares: paresList
      };
      localStorage.setItem(this.cacheKey, JSON.stringify(cacheData));
      this.lastSync = cacheData.timestamp;
      this.updateStatusBadge(true);

      console.log(`☁️ Supabase conectado! (${typeof PERGUNTAS_INVERTIDAS !== 'undefined' ? PERGUNTAS_INVERTIDAS.length : 0} perguntas ativas)`);
    } catch (err) {
      console.log("HubSupabase: Modo offline ativo (usando banco local):", err.message);
      this.updateStatusBadge(false);
    }
  },

  applyPerguntas(perguntasNovas) {
    if (!perguntasNovas || !perguntasNovas.length) return;
    if (typeof PERGUNTAS_INVERTIDAS === "undefined") {
      window.PERGUNTAS_INVERTIDAS = [];
    }

    const existingSet = new Set(PERGUNTAS_INVERTIDAS.map(p => (p.pergunta || "").trim().toLowerCase()));
    let adicionadas = 0;
    perguntasNovas.forEach(p => {
      const chave = (p.pergunta || "").trim().toLowerCase();
      if (!existingSet.has(chave)) {
        PERGUNTAS_INVERTIDAS.push({
          tema: p.tema || "Geral",
          pergunta: p.pergunta,
          impostor: p.impostor
        });
        existingSet.add(chave);
        adicionadas++;
      }
    });

    if (adicionadas > 0) {
      console.log(`☁️ HubSupabase: +${adicionadas} perguntas sincronizadas da nuvem!`);
    }
  },

  applyPares(paresList) {
    if (!paresList || !paresList.length || typeof PARES === "undefined") return;
    paresList.forEach(item => {
      if (item.tema && item.pares) {
        PARES[item.tema] = item.pares;
      }
    });
  },

  updateStatusBadge(connected) {
    const badge = document.getElementById("supabase-status");
    if (!badge) return;
    if (connected) {
      badge.textContent = "☁️ Supabase";
      badge.title = "Conectado ao Supabase (Sincronizado)";
      badge.style.color = "#27ae60";
    } else {
      badge.textContent = "⚡ Offline";
      badge.title = "Modo Offline ativo (Banco local)";
      badge.style.color = "var(--mut)";
    }
  }
};

// Inicialização automática
if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => HubSupabase.init());
  } else {
    HubSupabase.init();
  }
}
