import { Link } from "react-router-dom";
import { ArrowRight, BarChart3, Bot, ShieldCheck, Sparkles } from "lucide-react";

export function LandingPage() {
  return (
    <div className="min-h-screen bg-nexus-void text-zinc-100">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-6">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-nexus-emerald/40 bg-nexus-emerald/15 font-mono text-sm font-bold text-nexus-emerald">
            NX
          </div>
          <span className="text-base font-semibold tracking-wider">NEXUS INTELLIGENCE</span>
        </div>
        <div className="flex items-center gap-3">
          <Link to="/login" className="nexus-btn-secondary">
            Entrar
          </Link>
          <Link to="/register" className="nexus-btn-primary">
            Criar Conta
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 pb-24 pt-14">
        <div className="max-w-3xl">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-nexus-emerald/30 bg-nexus-emerald/10 px-3.5 py-1 text-xs font-medium text-nexus-emeraldBright">
            <Sparkles className="h-3.5 w-3.5" />
            Enterprise Business Intelligence & Predictive SaaS
          </div>
          <h1 className="text-4xl font-bold tracking-tight text-white sm:text-6xl">
            Understand your business.{" "}
            <span className="text-nexus-emerald">Predict what comes next.</span>
          </h1>
          <p className="mt-6 text-lg leading-relaxed text-zinc-400">
            Centralize planilhas e fontes operacionais com auditoria de qualidade, separe
            competência de caixa, detecte anomalias estatísticas e consulte seus indicadores com
            uma IA fundamentada exclusivamente nos dados reais da sua organização.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-4">
            <Link to="/register" className="nexus-btn-primary px-6 py-3 text-base">
              Iniciar Ambiente Isolado
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link to="/login" className="nexus-btn-secondary px-6 py-3 text-base">
              Acessar Plataforma
            </Link>
          </div>
        </div>

        <div className="mt-20 grid gap-6 md:grid-cols-3">
          <div className="nexus-card p-6">
            <ShieldCheck className="h-6 w-6 text-nexus-emerald" />
            <h2 className="mt-4 text-base font-semibold text-white">
              Isolamento Multi-Tenant Estrito
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-zinc-400">
              Segregação por organização na camada de domínio e PostgreSQL Row-Level Security, com
              controle granular de papéis e trilha de auditoria.
            </p>
          </div>

          <div className="nexus-card p-6">
            <BarChart3 className="h-6 w-6 text-nexus-emerald" />
            <h2 className="mt-4 text-base font-semibold text-white">
              Engenharia Analítica Auditável
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-zinc-400">
              Indicadores financeiros, comerciais, segmentação RFM e séries temporais com
              backtesting documentado — sem métricas inventadas.
            </p>
          </div>

          <div className="nexus-card p-6">
            <Bot className="h-6 w-6 text-nexus-emerald" />
            <h2 className="mt-4 text-base font-semibold text-white">
              NEXUS AI com Evidências
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-zinc-400">
              Assistente executivo conectado apenas a ferramentas analíticas autorizadas, citando
              período, fonte e indicadores verificados em cada resposta.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
