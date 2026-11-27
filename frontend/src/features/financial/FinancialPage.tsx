import { useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Calculator, Info } from "lucide-react";
import type { EChartsOption } from "echarts";
import { apiRequest } from "@/shared/lib/api";
import {
  downloadCsvFile,
  formatCurrency,
  formatPercent,
  getDefaultDateRange,
} from "@/shared/lib/formatters";
import { useAuthStore } from "@/shared/stores/authStore";
import type {
  FinancialIntelligenceResponse,
  ScenarioSimulationResponse,
} from "@/shared/types/analytics";
import { NexusChart } from "@/shared/components/charts/NexusChart";
import { AnalyticsFilterBar } from "@/shared/components/filters/AnalyticsFilterBar";

export function FinancialPage() {
  const activeOrgId = useAuthStore((s) => s.activeOrgId);
  const initialRange = useMemo(() => getDefaultDateRange(90), []);

  const [startDate, setStartDate] = useState(initialRange.startDate);
  const [endDate, setEndDate] = useState(initialRange.endDate);

  // Controles do simulador de cenários
  const [revenueDelta, setRevenueDelta] = useState<number>(10);
  const [expenseDelta, setExpenseDelta] = useState<number>(-5);

  const finQuery = useQuery({
    queryKey: ["financial-summary", activeOrgId, startDate, endDate],
    queryFn: () =>
      apiRequest<FinancialIntelligenceResponse>(
        `/financial/summary/?start_date=${startDate}&end_date=${endDate}`
      ),
    enabled: Boolean(activeOrgId),
  });

  const simulateMutation = useMutation({
    mutationFn: () =>
      apiRequest<ScenarioSimulationResponse>("/financial/simulate/", {
        method: "POST",
        body: JSON.stringify({
          start_date: startDate,
          end_date: endDate,
          revenue_delta_pct: revenueDelta.toFixed(2),
          expense_delta_pct: expenseDelta.toFixed(2),
        }),
      }),
  });

  const data = finQuery.data;
  const currency = data?.currency || "BRL";

  const comparisonChartOption: EChartsOption = useMemo(() => {
    const series = data?.monthly_series ?? [];
    return {
      backgroundColor: "transparent",
      tooltip: {
        trigger: "axis",
        backgroundColor: "#111317",
        borderColor: "#232830",
        textStyle: { color: "#F4F4F5", fontSize: 12 },
      },
      legend: {
        top: 0,
        textStyle: { color: "#A1A1AA", fontSize: 11 },
      },
      grid: { left: 16, right: 16, top: 38, bottom: 16, containLabel: true },
      xAxis: {
        type: "category",
        data: series.map((s) => s.month),
        axisLine: { lineStyle: { color: "#232830" } },
        axisLabel: { color: "#A1A1AA", fontSize: 11 },
      },
      yAxis: {
        type: "value",
        splitLine: { lineStyle: { color: "#1B1E24" } },
        axisLabel: { color: "#A1A1AA", fontSize: 11 },
      },
      series: [
        {
          name: "Resultado Operacional (Competência)",
          type: "bar",
          data: series.map((s) => s.operating_result),
          itemStyle: { color: "#10B981", borderRadius: [4, 4, 0, 0] },
        },
        {
          name: "Fluxo de Caixa Líquido (Caixa)",
          type: "line",
          smooth: true,
          data: series.map((s) => s.net_cash_flow),
          itemStyle: { color: "#F59E0B" },
          lineStyle: { width: 2.5 },
        },
      ],
    };
  }, [data]);

  const costBarOption: EChartsOption = useMemo(() => {
    const items = (data?.cost_distribution ?? []).slice(0, 8);
    return {
      backgroundColor: "transparent",
      tooltip: {
        trigger: "axis",
        backgroundColor: "#111317",
        borderColor: "#232830",
        textStyle: { color: "#F4F4F5", fontSize: 12 },
      },
      grid: { left: 12, right: 24, top: 12, bottom: 12, containLabel: true },
      xAxis: {
        type: "value",
        splitLine: { lineStyle: { color: "#1B1E24" } },
        axisLabel: { color: "#A1A1AA", fontSize: 11 },
      },
      yAxis: {
        type: "category",
        inverse: true,
        data: items.map((i) => i.category),
        axisLine: { lineStyle: { color: "#232830" } },
        axisLabel: { color: "#D4D4D8", fontSize: 11 },
      },
      series: [
        {
          name: "Despesa",
          type: "bar",
          data: items.map((i) => i.amount),
          itemStyle: { color: "#F43F5E", borderRadius: [0, 4, 4, 0] },
        },
      ],
    };
  }, [data]);

  const handleExport = () => {
    if (!data) return;
    downloadCsvFile(
      `nexus_financial_${startDate}_${endDate}.csv`,
      ["Mês", "Receita Competência", "Despesas Competência", "Resultado Operacional", "Entradas Caixa", "Saídas Caixa", "Fluxo Caixa Líquido"],
      data.monthly_series.map((m) => [
        m.month,
        m.accrual_revenue,
        m.accrual_expenses,
        m.operating_result,
        m.cash_inflows,
        m.cash_outflows,
        m.net_cash_flow,
      ])
    );
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div>
        <p className="font-mono text-xs uppercase tracking-wider text-nexus-emerald">
          Financial Intelligence
        </p>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-white">
          Inteligência Financeira: Competência & Caixa
        </h1>
        <p className="mt-1 text-sm text-zinc-400">
          Separação rigorosa entre resultado econômico (fato gerador) e liquidez efetiva (caixa).
        </p>
      </div>

      <AnalyticsFilterBar
        startDate={startDate}
        endDate={endDate}
        onStartDateChange={setStartDate}
        onEndDateChange={setEndDate}
        onPresetSelect={(days) => {
          const r = getDefaultDateRange(days);
          setStartDate(r.startDate);
          setEndDate(r.endDate);
        }}
        onExportCsv={data ? handleExport : undefined}
      />

      {/* Bloco Competência vs Caixa */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Regime de Competência */}
        <div className="nexus-card space-y-4 p-6">
          <div className="flex items-center justify-between border-b border-nexus-border pb-3">
            <div>
              <h2 className="text-base font-semibold text-white">Regime de Competência</h2>
              <p className="text-xs text-zinc-400">Reconhecimento por data do fato gerador</p>
            </div>
            <span className="rounded border border-nexus-emerald/30 bg-nexus-emerald/10 px-2.5 py-0.5 font-mono text-[11px] text-nexus-emeraldBright">
              ACCRUAL
            </span>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="rounded-lg border border-nexus-border bg-nexus-graphite/60 p-3.5">
              <p className="text-xs text-zinc-400">Receita Bruta</p>
              <p className="mt-1 font-mono text-lg font-bold text-white">
                {formatCurrency(data?.accrual.gross_revenue ?? 0, currency)}
              </p>
            </div>
            <div className="rounded-lg border border-nexus-border bg-nexus-graphite/60 p-3.5">
              <p className="text-xs text-zinc-400">Receita Líquida</p>
              <p className="mt-1 font-mono text-lg font-bold text-nexus-emeraldBright">
                {formatCurrency(data?.accrual.net_revenue ?? 0, currency)}
              </p>
            </div>
            <div className="rounded-lg border border-nexus-border bg-nexus-graphite/60 p-3.5">
              <p className="text-xs text-zinc-400">Despesas Totais</p>
              <p className="mt-1 font-mono text-lg font-bold text-rose-400">
                {formatCurrency(data?.accrual.expenses ?? 0, currency)}
              </p>
            </div>
            <div className="rounded-lg border border-nexus-border bg-nexus-graphite/60 p-3.5">
              <p className="text-xs text-zinc-400">Resultado Operacional</p>
              <p className="mt-1 font-mono text-lg font-bold text-white">
                {formatCurrency(data?.accrual.operating_result ?? 0, currency)}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-nexus-border bg-nexus-obsidian px-4 py-2.5 text-xs">
            <span className="text-zinc-400">
              Margem Operacional:{" "}
              <strong className="font-mono text-white">
                {formatPercent(data?.accrual.operating_margin_pct)}
              </strong>
            </span>
            <span className="text-zinc-400">
              Ponto de Equilíbrio Est.:{" "}
              <strong className="font-mono text-amber-300">
                {formatCurrency(data?.accrual.estimated_break_even ?? 0, currency)}
              </strong>
            </span>
          </div>
        </div>

        {/* Regime de Caixa & Posição Aberta */}
        <div className="nexus-card space-y-4 p-6">
          <div className="flex items-center justify-between border-b border-nexus-border pb-3">
            <div>
              <h2 className="text-base font-semibold text-white">Regime de Caixa & Títulos em Aberto</h2>
              <p className="text-xs text-zinc-400">Liquidação efetiva e obrigações pendentes</p>
            </div>
            <span className="rounded border border-sky-500/30 bg-sky-500/10 px-2.5 py-0.5 font-mono text-[11px] text-sky-300">
              CASH BASIS
            </span>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="rounded-lg border border-nexus-border bg-nexus-graphite/60 p-3.5">
              <p className="text-xs text-zinc-400">Entradas Recebidas</p>
              <p className="mt-1 font-mono text-lg font-bold text-nexus-emeraldBright">
                {formatCurrency(data?.cash.cash_inflows ?? 0, currency)}
              </p>
            </div>
            <div className="rounded-lg border border-nexus-border bg-nexus-graphite/60 p-3.5">
              <p className="text-xs text-zinc-400">Saídas Pagas</p>
              <p className="mt-1 font-mono text-lg font-bold text-rose-400">
                {formatCurrency(data?.cash.cash_outflows ?? 0, currency)}
              </p>
            </div>
            <div className="rounded-lg border border-nexus-border bg-nexus-graphite/60 p-3.5">
              <p className="text-xs text-zinc-400">Contas a Receber</p>
              <p className="mt-1 font-mono text-lg font-bold text-sky-300">
                {formatCurrency(data?.cash.accounts_receivable ?? 0, currency)}
              </p>
              <p className="font-mono text-[11px] text-amber-300">
                Vencido: {formatCurrency(data?.cash.accounts_receivable_overdue ?? 0, currency)}
              </p>
            </div>
            <div className="rounded-lg border border-nexus-border bg-nexus-graphite/60 p-3.5">
              <p className="text-xs text-zinc-400">Contas a Pagar</p>
              <p className="mt-1 font-mono text-lg font-bold text-amber-300">
                {formatCurrency(data?.cash.accounts_payable ?? 0, currency)}
              </p>
              <p className="font-mono text-[11px] text-rose-400">
                Vencido: {formatCurrency(data?.cash.accounts_payable_overdue ?? 0, currency)}
              </p>
            </div>
          </div>

          <div className="flex items-center justify-between rounded-lg border border-nexus-border bg-nexus-obsidian px-4 py-2.5 text-xs">
            <span className="text-zinc-400">Saldo Líquido de Caixa no Período:</span>
            <strong className="font-mono text-sm text-white">
              {formatCurrency(data?.cash.net_cash_flow ?? 0, currency)}
            </strong>
          </div>
        </div>
      </div>

      {/* Gráficos */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="nexus-card p-6">
          <h3 className="mb-1 text-base font-semibold text-white">
            Resultado Econômico vs. Fluxo de Caixa
          </h3>
          <p className="mb-4 text-xs text-zinc-400">
            Divergências indicam descasamento de prazos entre faturamento e recebimento.
          </p>
          <NexusChart option={comparisonChartOption} height={300} />
        </div>

        <div className="nexus-card p-6">
          <h3 className="mb-1 text-base font-semibold text-white">
            Distribuição de Despesas por Categoria
          </h3>
          <p className="mb-4 text-xs text-zinc-400">
            Principais centros de custo no período selecionado.
          </p>
          {(data?.cost_distribution.length ?? 0) > 0 ? (
            <NexusChart option={costBarOption} height={300} />
          ) : (
            <div className="flex h-[300px] items-center justify-center text-xs text-zinc-500">
              Nenhuma despesa categorizada no período.
            </div>
          )}
        </div>
      </div>

      {/* Simulador de Cenários */}
      <div className="nexus-card space-y-5 p-6">
        <div className="flex items-center gap-2.5 border-b border-nexus-border pb-4">
          <Calculator className="h-5 w-5 text-nexus-emerald" />
          <div>
            <h3 className="text-base font-semibold text-white">
              Simulador de Cenários Operacionais
            </h3>
            <p className="text-xs text-zinc-400">
              Projete o impacto de variações percentuais na receita líquida e nas despesas sobre a
              base real do período.
            </p>
          </div>
        </div>

        <div className="grid gap-6 md:grid-cols-3">
          <div>
            <div className="flex justify-between text-xs">
              <span className="text-zinc-300">Variação na Receita Líquida</span>
              <span className="font-mono font-semibold text-nexus-emeraldBright">
                {revenueDelta > 0 ? `+${revenueDelta}%` : `${revenueDelta}%`}
              </span>
            </div>
            <input
              type="range"
              min={-50}
              max={100}
              step={1}
              value={revenueDelta}
              onChange={(e) => setRevenueDelta(Number(e.target.value))}
              className="mt-2 w-full accent-nexus-emerald"
            />
          </div>

          <div>
            <div className="flex justify-between text-xs">
              <span className="text-zinc-300">Variação nas Despesas</span>
              <span className="font-mono font-semibold text-amber-300">
                {expenseDelta > 0 ? `+${expenseDelta}%` : `${expenseDelta}%`}
              </span>
            </div>
            <input
              type="range"
              min={-50}
              max={100}
              step={1}
              value={expenseDelta}
              onChange={(e) => setExpenseDelta(Number(e.target.value))}
              className="mt-2 w-full accent-nexus-emerald"
            />
          </div>

          <div className="flex items-end">
            <button
              type="button"
              disabled={simulateMutation.isPending}
              onClick={() => simulateMutation.mutate()}
              className="nexus-btn-primary w-full"
            >
              {simulateMutation.isPending ? "Simulando..." : "Calcular Cenário"}
            </button>
          </div>
        </div>

        {simulateMutation.data && (
          <div className="grid gap-4 rounded-xl border border-nexus-emerald/30 bg-nexus-emerald/5 p-4 sm:grid-cols-3">
            <div>
              <p className="text-xs text-zinc-400">Receita Líquida Projetada</p>
              <p className="mt-1 font-mono text-lg font-bold text-white">
                {formatCurrency(simulateMutation.data.projected.net_revenue, currency)}
              </p>
            </div>
            <div>
              <p className="text-xs text-zinc-400">Despesas Projetadas</p>
              <p className="mt-1 font-mono text-lg font-bold text-rose-300">
                {formatCurrency(simulateMutation.data.projected.expenses, currency)}
              </p>
            </div>
            <div>
              <p className="text-xs text-zinc-400">Resultado Operacional Projetado</p>
              <p className="mt-1 font-mono text-lg font-bold text-nexus-emeraldBright">
                {formatCurrency(simulateMutation.data.projected.operating_result, currency)} (
                {formatPercent(simulateMutation.data.projected.operating_margin_pct)})
              </p>
            </div>
          </div>
        )}

        {data?.methodology && (
          <div className="flex items-start gap-2 text-[11px] text-zinc-500">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-zinc-400" />
            <span>
              {data.methodology.accrual_rule} {data.methodology.cash_rule}
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
