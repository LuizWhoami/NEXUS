import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Target, Trash2 } from "lucide-react";
import type { EChartsOption } from "echarts";
import { apiRequest } from "@/shared/lib/api";
import {
  downloadCsvFile,
  formatCurrency,
  formatNumber,
  formatPercent,
  formatSignedPercent,
  getDefaultDateRange,
} from "@/shared/lib/formatters";
import { useAuthStore } from "@/shared/stores/authStore";
import type { CommercialIntelligenceResponse } from "@/shared/types/analytics";
import { NexusChart } from "@/shared/components/charts/NexusChart";
import { AnalyticsFilterBar } from "@/shared/components/filters/AnalyticsFilterBar";

export function PerformancePage() {
  const queryClient = useQueryClient();
  const activeOrgId = useAuthStore((s) => s.activeOrgId);
  const initialRange = useMemo(() => getDefaultDateRange(90), []);

  const [startDate, setStartDate] = useState(initialRange.startDate);
  const [endDate, setEndDate] = useState(initialRange.endDate);
  const [showGoalForm, setShowGoalForm] = useState(false);

  const [goalName, setGoalName] = useState("");
  const [goalMetric, setGoalMetric] = useState("net_revenue");
  const [goalTarget, setGoalTarget] = useState("");

  const perfQuery = useQuery({
    queryKey: ["performance-summary", activeOrgId, startDate, endDate],
    queryFn: () =>
      apiRequest<CommercialIntelligenceResponse>(
        `/performance/summary/?start_date=${startDate}&end_date=${endDate}`
      ),
    enabled: Boolean(activeOrgId),
  });

  const createGoalMutation = useMutation({
    mutationFn: () =>
      apiRequest("/performance/goals/", {
        method: "POST",
        body: JSON.stringify({
          name: goalName,
          metric_code: goalMetric,
          period_start: startDate,
          period_end: endDate,
          target_value: goalTarget,
        }),
      }),
    onSuccess: () => {
      setGoalName("");
      setGoalTarget("");
      setShowGoalForm(false);
      queryClient.invalidateQueries({ queryKey: ["performance-summary"] });
    },
  });

  const deleteGoalMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/performance/goals/${id}/`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["performance-summary"] });
    },
  });

  const data = perfQuery.data;
  const currency = data?.currency || "BRL";

  const salesTrendOption: EChartsOption = useMemo(() => {
    const periods = data?.revenue_by_period ?? [];
    return {
      backgroundColor: "transparent",
      tooltip: {
        trigger: "axis",
        backgroundColor: "#111317",
        borderColor: "#232830",
        textStyle: { color: "#F4F4F5", fontSize: 12 },
      },
      legend: { top: 0, textStyle: { color: "#A1A1AA", fontSize: 11 } },
      grid: { left: 16, right: 16, top: 38, bottom: 16, containLabel: true },
      xAxis: {
        type: "category",
        data: periods.map((p) => p.period),
        axisLine: { lineStyle: { color: "#232830" } },
        axisLabel: { color: "#A1A1AA", fontSize: 11 },
      },
      yAxis: [
        {
          type: "value",
          name: "Receita",
          splitLine: { lineStyle: { color: "#1B1E24" } },
          axisLabel: { color: "#A1A1AA", fontSize: 11 },
        },
        {
          type: "value",
          name: "Pedidos",
          splitLine: { show: false },
          axisLabel: { color: "#A1A1AA", fontSize: 11 },
        },
      ],
      series: [
        {
          name: "Faturamento Líquido",
          type: "bar",
          data: periods.map((p) => p.revenue),
          itemStyle: { color: "#10B981", borderRadius: [4, 4, 0, 0] },
        },
        {
          name: "Volume de Pedidos",
          type: "line",
          yAxisIndex: 1,
          smooth: true,
          data: periods.map((p) => p.volume),
          itemStyle: { color: "#38BDF8" },
        },
      ],
    };
  }, [data]);

  const handleExport = () => {
    if (!data) return;
    downloadCsvFile(
      `nexus_performance_${startDate}_${endDate}.csv`,
      ["Categoria", "Receita", "Volume", "Participação (%)"],
      data.revenue_by_category.map((c) => [
        c.category_name,
        c.revenue,
        c.volume,
        c.share_pct,
      ])
    );
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <p className="font-mono text-xs uppercase tracking-wider text-nexus-emerald">
            Performance Intelligence
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-white">
            Desempenho Comercial, Produtos e Metas
          </h1>
          <p className="mt-1 text-sm text-zinc-400">
            Evolução de vendas, ranking de produtos/serviços, equipe comercial e metas.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowGoalForm((v) => !v)}
          className="nexus-btn-primary"
        >
          <Plus className="h-4 w-4" />
          Nova Meta
        </button>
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

      {showGoalForm && (
        <div className="nexus-card border-nexus-emerald/40 p-6">
          <h2 className="text-base font-semibold text-white">Cadastrar Meta para o Período</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createGoalMutation.mutate();
            }}
            className="mt-4 grid gap-4 sm:grid-cols-3"
          >
            <div>
              <label className="mb-1 block text-xs text-zinc-300">Nome da Meta</label>
              <input
                type="text"
                required
                placeholder="Ex.: Meta Receita Trimestral"
                value={goalName}
                onChange={(e) => setGoalName(e.target.value)}
                className="nexus-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-zinc-300">Indicador Alvo</label>
              <select
                value={goalMetric}
                onChange={(e) => setGoalMetric(e.target.value)}
                className="nexus-input"
              >
                <option value="net_revenue">Receita Líquida</option>
                <option value="gross_revenue">Receita Bruta</option>
                <option value="operating_result">Resultado Operacional</option>
                <option value="sales_volume">Volume de Vendas</option>
                <option value="average_ticket">Ticket Médio</option>
                <option value="active_customers">Clientes Ativos</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-zinc-300">Valor Alvo</label>
              <input
                type="number"
                step="0.01"
                required
                placeholder="50000.00"
                value={goalTarget}
                onChange={(e) => setGoalTarget(e.target.value)}
                className="nexus-input font-mono"
              />
            </div>
            <div className="flex justify-end gap-2 sm:col-span-3">
              <button
                type="button"
                onClick={() => setShowGoalForm(false)}
                className="nexus-btn-secondary"
              >
                Cancelar
              </button>
              <button
                type="submit"
                disabled={createGoalMutation.isPending}
                className="nexus-btn-primary"
              >
                {createGoalMutation.isPending ? "Salvando..." : "Salvar Meta"}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* KPIs Comerciais */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="nexus-card p-5">
          <p className="text-xs font-medium text-zinc-400">Vendas Líquidas Realizadas</p>
          <p className="mt-3 font-mono text-2xl font-bold text-white">
            {formatCurrency(data?.kpis.total_sales_amount ?? 0, currency)}
          </p>
          <p className="mt-1 font-mono text-xs text-zinc-400">
            Crescimento: {formatSignedPercent(data?.kpis.commercial_growth_pct)}
          </p>
        </div>

        <div className="nexus-card p-5">
          <p className="text-xs font-medium text-zinc-400">Volume de Pedidos</p>
          <p className="mt-3 font-mono text-2xl font-bold text-white">
            {formatNumber(data?.kpis.sales_volume ?? 0)}
          </p>
          <p className="mt-1 font-mono text-xs text-zinc-400">Pedidos concluídos no período</p>
        </div>

        <div className="nexus-card p-5">
          <p className="text-xs font-medium text-zinc-400">Ticket Médio</p>
          <p className="mt-3 font-mono text-2xl font-bold text-nexus-emeraldBright">
            {formatCurrency(data?.kpis.average_ticket, currency)}
          </p>
          <p className="mt-1 font-mono text-xs text-zinc-400">Receita líquida / pedidos</p>
        </div>

        <div className="nexus-card p-5">
          <p className="text-xs font-medium text-zinc-400">Taxa de Conversão</p>
          <p className="mt-3 font-mono text-2xl font-bold text-white">
            {formatPercent(data?.kpis.conversion_rate_pct)}
          </p>
          <p className="mt-1 text-[11px] text-zinc-500">{data?.kpis.conversion_note}</p>
        </div>
      </div>

      {/* Evolução Comercial */}
      <div className="nexus-card p-6">
        <h2 className="mb-1 text-base font-semibold text-white">
          Evolução de Vendas e Volume de Pedidos
        </h2>
        <p className="mb-4 text-xs text-zinc-400">Série mensal consolidada das vendas concluídas.</p>
        <NexusChart option={salesTrendOption} height={290} />
      </div>

      {/* Metas Acompanhadas */}
      {(data?.goals?.length ?? 0) > 0 && (
        <div className="nexus-card space-y-4 p-6">
          <div className="flex items-center gap-2">
            <Target className="h-5 w-5 text-nexus-emerald" />
            <h3 className="text-base font-semibold text-white">Acompanhamento de Metas</h3>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            {data?.goals?.map((goal) => (
              <div
                key={goal.id}
                className="rounded-xl border border-nexus-border bg-nexus-graphite/60 p-4"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-semibold text-white">{goal.name}</p>
                    <p className="font-mono text-[11px] text-zinc-500">
                      {goal.metric_code} · {goal.period_start} até {goal.period_end}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => deleteGoalMutation.mutate(goal.id)}
                    className="text-zinc-500 hover:text-rose-400"
                    title="Remover meta"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>

                <div className="mt-3 flex items-center justify-between font-mono text-xs">
                  <span className="text-zinc-300">
                    Realizado: <strong>{formatNumber(goal.actual_value, 2)}</strong> / Alvo:{" "}
                    {formatNumber(goal.target_value, 2)}
                  </span>
                  <span className="font-bold text-nexus-emeraldBright">
                    {goal.attainment_pct.toFixed(1)}%
                  </span>
                </div>

                <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-nexus-obsidian">
                  <div
                    className="h-full rounded-full bg-nexus-emerald transition-all"
                    style={{ width: `${Math.min(100, goal.attainment_pct)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Top Produtos / Serviços e Vendedores */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="nexus-card p-6">
          <h3 className="mb-4 text-base font-semibold text-white">
            Top Produtos & Serviços por Receita
          </h3>
          <div className="space-y-2.5">
            {[...(data?.top_products ?? []), ...(data?.top_services ?? [])]
              .sort((a, b) => b.revenue - a.revenue)
              .slice(0, 8)
              .map((item) => (
                <div
                  key={`${item.item_type}-${item.name}`}
                  className="flex items-center justify-between rounded-lg border border-nexus-border bg-nexus-graphite/50 px-3.5 py-2.5 text-xs"
                >
                  <div>
                    <p className="font-medium text-zinc-200">{item.name}</p>
                    <p className="font-mono text-[11px] text-zinc-500">
                      {item.item_type} · {item.orders} pedidos
                    </p>
                  </div>
                  <span className="font-mono font-semibold text-nexus-emeraldBright">
                    {formatCurrency(item.revenue, currency)}
                  </span>
                </div>
              ))}
            {(data?.top_products.length ?? 0) + (data?.top_services.length ?? 0) === 0 && (
              <p className="py-6 text-center text-xs text-zinc-500">
                Nenhum item de venda detalhado encontrado no período.
              </p>
            )}
          </div>
        </div>

        <div className="nexus-card p-6">
          <h3 className="mb-4 text-base font-semibold text-white">Desempenho por Responsável</h3>
          <div className="space-y-2.5">
            {(data?.by_salesperson ?? []).map((sp) => (
              <div
                key={sp.salesperson}
                className="flex items-center justify-between rounded-lg border border-nexus-border bg-nexus-graphite/50 px-3.5 py-2.5 text-xs"
              >
                <div>
                  <p className="font-medium text-zinc-200">{sp.salesperson}</p>
                  <p className="font-mono text-[11px] text-zinc-500">
                    {sp.volume} vendas · Ticket médio {formatCurrency(sp.average_ticket, currency)}
                  </p>
                </div>
                <span className="font-mono font-semibold text-white">
                  {formatCurrency(sp.revenue, currency)}
                </span>
              </div>
            ))}
            {(data?.by_salesperson.length ?? 0) === 0 && (
              <p className="py-6 text-center text-xs text-zinc-500">
                Coluna de vendedor/responsável não preenchida nas vendas importadas.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
