import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircle, Settings2, Users } from "lucide-react";
import type { EChartsOption } from "echarts";
import { apiRequest } from "@/shared/lib/api";
import {
  downloadCsvFile,
  formatCurrency,
  formatNumber,
  formatPercent,
  getDefaultDateRange,
} from "@/shared/lib/formatters";
import { useAuthStore } from "@/shared/stores/authStore";
import type { CustomerIntelligenceResponse } from "@/shared/types/analytics";
import { NexusChart } from "@/shared/components/charts/NexusChart";
import { AnalyticsFilterBar } from "@/shared/components/filters/AnalyticsFilterBar";

export function CustomersPage() {
  const queryClient = useQueryClient();
  const activeOrgId = useAuthStore((s) => s.activeOrgId);
  const initialRange = useMemo(() => getDefaultDateRange(90), []);

  const [startDate, setStartDate] = useState(initialRange.startDate);
  const [endDate, setEndDate] = useState(initialRange.endDate);
  const [showCycleEditor, setShowCycleEditor] = useState(false);

  const [expectedDays, setExpectedDays] = useState(30);
  const [atRiskDays, setAtRiskDays] = useState(60);
  const [inactiveDays, setInactiveDays] = useState(120);
  const [minHistoryLtv, setMinHistoryLtv] = useState(90);

  const custQuery = useQuery({
    queryKey: ["customers-summary", activeOrgId, startDate, endDate],
    queryFn: () =>
      apiRequest<CustomerIntelligenceResponse>(
        `/customers/summary/?start_date=${startDate}&end_date=${endDate}`
      ),
    enabled: Boolean(activeOrgId),
  });

  const data = custQuery.data;
  const currency = data?.currency || "BRL";

  useEffect(() => {
    if (data?.cycle_config) {
      setExpectedDays(data.cycle_config.expected_repurchase_days);
      setAtRiskDays(data.cycle_config.at_risk_days);
      setInactiveDays(data.cycle_config.inactive_days);
      setMinHistoryLtv(data.cycle_config.min_history_days_for_ltv);
    }
  }, [data?.cycle_config]);

  const saveCycleMutation = useMutation({
    mutationFn: () => {
      if (!data?.cycle_config.id) throw new Error("Configuração não carregada.");
      return apiRequest(`/customers/cycle-configs/${data.cycle_config.id}/`, {
        method: "PATCH",
        body: JSON.stringify({
          expected_repurchase_days: expectedDays,
          at_risk_days: atRiskDays,
          inactive_days: inactiveDays,
          min_history_days_for_ltv: minHistoryLtv,
        }),
      });
    },
    onSuccess: () => {
      setShowCycleEditor(false);
      queryClient.invalidateQueries({ queryKey: ["customers-summary"] });
    },
  });

  const rfmChartOption: EChartsOption = useMemo(() => {
    const segments = data?.rfm_segments ?? [];
    return {
      backgroundColor: "transparent",
      tooltip: {
        trigger: "axis",
        backgroundColor: "#111317",
        borderColor: "#232830",
        textStyle: { color: "#F4F4F5", fontSize: 12 },
      },
      grid: { left: 16, right: 16, top: 24, bottom: 16, containLabel: true },
      xAxis: {
        type: "category",
        data: segments.map((s) => s.label),
        axisLine: { lineStyle: { color: "#232830" } },
        axisLabel: { color: "#A1A1AA", fontSize: 11, interval: 0, rotate: 12 },
      },
      yAxis: {
        type: "value",
        splitLine: { lineStyle: { color: "#1B1E24" } },
        axisLabel: { color: "#A1A1AA", fontSize: 11 },
      },
      series: [
        {
          name: "Clientes no Segmento",
          type: "bar",
          data: segments.map((s) => s.count),
          itemStyle: { color: "#10B981", borderRadius: [4, 4, 0, 0] },
        },
      ],
    };
  }, [data]);

  const handleExport = () => {
    if (!data) return;
    downloadCsvFile(
      `nexus_customers_rfm_${startDate}_${endDate}.csv`,
      ["Cliente", "E-mail", "Segmento RFM", "Recência (dias)", "Frequência", "Receita Total"],
      data.top_customers.map((c) => [
        c.name,
        c.email,
        c.segment_label,
        c.recency_days,
        c.frequency,
        c.monetary_total,
      ])
    );
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <p className="font-mono text-xs uppercase tracking-wider text-nexus-emerald">
            Customer Intelligence
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-white">
            Segmentação RFM, Retenção e Ciclo Comercial
          </h1>
          <p className="mt-1 text-sm text-zinc-400">
            Comportamento de compra ancorado no ciclo real do negócio, sem classificações
            arbitrárias.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowCycleEditor((v) => !v)}
          className="nexus-btn-secondary"
        >
          <Settings2 className="h-4 w-4 text-nexus-emerald" />
          Configurar Ciclo Comercial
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

      {/* Editor de Ciclo Comercial */}
      {showCycleEditor && (
        <div className="nexus-card space-y-4 border-nexus-emerald/40 p-6">
          <div>
            <h2 className="text-base font-semibold text-white">
              Janelas de Ciclo Comercial ({data?.cycle_config.segment_name})
            </h2>
            <p className="text-xs text-zinc-400">
              Ajuste os prazos em dias para evitar marcar clientes de ciclo longo como inativos
              prematuramente.
            </p>
          </div>
          <div className="grid gap-4 sm:grid-cols-4">
            <div>
              <label className="mb-1 block text-xs text-zinc-300">Recompra Esperada (dias)</label>
              <input
                type="number"
                min={1}
                value={expectedDays}
                onChange={(e) => setExpectedDays(Number(e.target.value))}
                className="nexus-input font-mono"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-zinc-300">Em Risco após (dias)</label>
              <input
                type="number"
                min={1}
                value={atRiskDays}
                onChange={(e) => setAtRiskDays(Number(e.target.value))}
                className="nexus-input font-mono"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-zinc-300">Inativo após (dias)</label>
              <input
                type="number"
                min={1}
                value={inactiveDays}
                onChange={(e) => setInactiveDays(Number(e.target.value))}
                className="nexus-input font-mono"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-zinc-300">Histórico Mín. LTV (dias)</label>
              <input
                type="number"
                min={30}
                value={minHistoryLtv}
                onChange={(e) => setMinHistoryLtv(Number(e.target.value))}
                className="nexus-input font-mono"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCycleEditor(false)}
              className="nexus-btn-secondary"
            >
              Cancelar
            </button>
            <button
              type="button"
              disabled={saveCycleMutation.isPending}
              onClick={() => saveCycleMutation.mutate()}
              className="nexus-btn-primary"
            >
              {saveCycleMutation.isPending ? "Aplicando..." : "Salvar Regras RFM"}
            </button>
          </div>
        </div>
      )}

      {/* KPIs de Clientes */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="nexus-card p-5">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-xs font-medium">Clientes Ativos</span>
            <Users className="h-4 w-4 text-nexus-emerald" />
          </div>
          <p className="mt-3 font-mono text-2xl font-bold text-white">
            {formatNumber(data?.kpis.active_customers ?? 0)}
          </p>
          <p className="mt-1 font-mono text-xs text-zinc-400">
            Novos: {formatNumber(data?.kpis.new_customers ?? 0)} · Recorrentes:{" "}
            {formatNumber(data?.kpis.recurring_customers ?? 0)}
          </p>
        </div>

        <div className="nexus-card p-5">
          <p className="text-xs font-medium text-zinc-400">Frequência & Recência Média</p>
          <p className="mt-3 font-mono text-2xl font-bold text-white">
            {formatNumber(data?.kpis.purchase_frequency ?? 0, 2)}x
          </p>
          <p className="mt-1 font-mono text-xs text-zinc-400">
            Recência média:{" "}
            {data?.kpis.average_recency_days !== null && data?.kpis.average_recency_days !== undefined
              ? `${data.kpis.average_recency_days} dias`
              : "—"}
          </p>
        </div>

        <div className="nexus-card p-5">
          <p className="text-xs font-medium text-zinc-400">Retenção & Churn Estimado</p>
          <p className="mt-3 font-mono text-2xl font-bold text-nexus-emeraldBright">
            {formatPercent(data?.kpis.retention_rate_pct)}
          </p>
          <p className="mt-1 font-mono text-xs text-zinc-400">
            Churn estimado: {formatPercent(data?.kpis.estimated_churn_rate_pct)}
          </p>
        </div>

        <div className="nexus-card p-5">
          <p className="text-xs font-medium text-zinc-400">LTV Estimado</p>
          <p className="mt-3 font-mono text-2xl font-bold text-white">
            {formatCurrency(data?.kpis.estimated_ltv, currency)}
          </p>
          <p className="mt-1 font-mono text-[11px] text-zinc-400">
            Janela observada: {data?.kpis.history_span_days ?? 0} dias
          </p>
        </div>
      </div>

      {/* Guarda metodológica de LTV */}
      {data && !data.kpis.ltv_is_reliable && data.kpis.total_identified_customers > 0 && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-xs text-amber-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
          <span>{data.kpis.ltv_note}</span>
        </div>
      )}

      {/* Gráfico de Segmentação RFM */}
      <div className="nexus-card p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-white">Distribuição por Segmento RFM</h2>
            <p className="text-xs text-zinc-400">
              Regra ativa: Recompra até {expectedDays}d · Risco após {atRiskDays}d · Inativo após{" "}
              {inactiveDays}d.
            </p>
          </div>
        </div>
        <NexusChart option={rfmChartOption} height={280} />
      </div>

      {/* Tabela de Clientes */}
      <div className="nexus-card overflow-x-auto p-6">
        <h3 className="mb-4 text-base font-semibold text-white">
          Principais Clientes por Receita Acumulada
        </h3>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-nexus-border uppercase text-zinc-500">
              <th className="pb-3">Cliente</th>
              <th className="pb-3">Segmento RFM</th>
              <th className="pb-3">Recência</th>
              <th className="pb-3">Frequência</th>
              <th className="pb-3 text-right">Valor Monetário</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-nexus-border">
            {(data?.top_customers ?? []).map((cust) => (
              <tr key={cust.customer_id} className="hover:bg-nexus-graphite/40">
                <td className="py-3">
                  <p className="font-medium text-zinc-200">{cust.name}</p>
                  {cust.email && <p className="font-mono text-[11px] text-zinc-500">{cust.email}</p>}
                </td>
                <td className="py-3">
                  <span className="rounded border border-nexus-border bg-nexus-graphite px-2 py-0.5 font-mono text-[11px] text-zinc-300">
                    {cust.segment_label}
                  </span>
                </td>
                <td className="py-3 font-mono text-zinc-400">{cust.recency_days} dias</td>
                <td className="py-3 font-mono text-zinc-300">{cust.frequency} pedidos</td>
                <td className="py-3 text-right font-mono font-semibold text-nexus-emeraldBright">
                  {formatCurrency(cust.monetary_total, currency)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {(data?.top_customers.length ?? 0) === 0 && (
          <p className="py-8 text-center text-sm text-zinc-500">
            Nenhum cliente identificado no período selecionado.
          </p>
        )}
      </div>
    </div>
  );
}
