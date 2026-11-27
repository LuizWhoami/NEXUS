import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Database,
  DollarSign,
  ShoppingBag,
  TrendingUp,
  Users,
} from "lucide-react";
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
import type { ExecutiveOverviewResponse } from "@/shared/types/analytics";
import { NexusChart } from "@/shared/components/charts/NexusChart";
import { AnalyticsFilterBar } from "@/shared/components/filters/AnalyticsFilterBar";

export function OverviewPage() {
  const { activeOrgId, memberships } = useAuthStore();
  const activeMembership = memberships.find((m) => m.organization.id === activeOrgId);

  const initialRange = useMemo(() => getDefaultDateRange(90), []);
  const [startDate, setStartDate] = useState(initialRange.startDate);
  const [endDate, setEndDate] = useState(initialRange.endDate);
  const [categoryId, setCategoryId] = useState("");

  const overviewQuery = useQuery({
    queryKey: ["executive-overview", activeOrgId, startDate, endDate, categoryId],
    queryFn: () => {
      const params = new URLSearchParams({
        start_date: startDate,
        end_date: endDate,
      });
      if (categoryId) params.set("category_id", categoryId);
      return apiRequest<ExecutiveOverviewResponse>(`/analytics/overview/?${params.toString()}`);
    },
    enabled: Boolean(activeOrgId),
  });

  const data = overviewQuery.data;
  const currency = data?.currency || activeMembership?.organization.currency || "BRL";

  const accrualVsCashOption: EChartsOption = useMemo(() => {
    const series = data?.financial.monthly_series ?? [];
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
          name: "Receita (Competência)",
          type: "bar",
          data: series.map((s) => s.accrual_revenue),
          itemStyle: { color: "#10B981", borderRadius: [4, 4, 0, 0] },
        },
        {
          name: "Despesas (Competência)",
          type: "bar",
          data: series.map((s) => s.accrual_expenses),
          itemStyle: { color: "#F43F5E", borderRadius: [4, 4, 0, 0] },
        },
        {
          name: "Fluxo Líquido (Caixa)",
          type: "line",
          smooth: true,
          data: series.map((s) => s.net_cash_flow),
          itemStyle: { color: "#38BDF8" },
          lineStyle: { width: 2.5 },
        },
      ],
    };
  }, [data]);

  const categoryDonutOption: EChartsOption = useMemo(() => {
    const cats = data?.commercial.revenue_by_category ?? [];
    return {
      backgroundColor: "transparent",
      tooltip: {
        trigger: "item",
        backgroundColor: "#111317",
        borderColor: "#232830",
        textStyle: { color: "#F4F4F5", fontSize: 12 },
      },
      legend: {
        bottom: 0,
        textStyle: { color: "#A1A1AA", fontSize: 11 },
      },
      series: [
        {
          name: "Receita por Categoria",
          type: "pie",
          radius: ["48%", "72%"],
          center: ["50%", "44%"],
          label: { show: false },
          data: cats.map((c) => ({ name: c.category_name, value: c.revenue })),
        },
      ],
    };
  }, [data]);

  const handleExport = () => {
    if (!data) return;
    downloadCsvFile(
      `nexus_overview_${startDate}_${endDate}.csv`,
      ["Indicador", "Valor"],
      [
        ["Receita Bruta (Competência)", data.financial.accrual.gross_revenue],
        ["Receita Líquida (Competência)", data.financial.accrual.net_revenue],
        ["Despesas Totais (Competência)", data.financial.accrual.expenses],
        ["Resultado Operacional", data.financial.accrual.operating_result],
        ["Fluxo de Caixa Líquido", data.financial.cash.net_cash_flow],
        ["Vendas Líquidas", data.commercial.kpis.total_sales_amount],
        ["Ticket Médio", data.commercial.kpis.average_ticket],
        ["Clientes Ativos", data.customers.kpis.active_customers],
      ]
    );
  };

  const hasAnyData =
    (data?.financial.accrual.gross_revenue ?? 0) > 0 ||
    (data?.financial.accrual.expenses ?? 0) > 0 ||
    (data?.commercial.kpis.sales_volume ?? 0) > 0;

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <p className="font-mono text-xs uppercase tracking-wider text-nexus-emerald">
            Executive Overview
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-white">
            {activeMembership?.organization.name ?? "Visão Executiva"}
          </h1>
          <p className="mt-1 text-sm text-zinc-400">
            Consolidação financeira, comercial e de clientes auditada pelo Analytics Engine.
          </p>
        </div>

        <Link to="/app/data-hub" className="nexus-btn-primary">
          <Database className="h-4 w-4" />
          Importar Dados
        </Link>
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
        categories={data?.available_categories}
        selectedCategoryId={categoryId}
        onCategoryChange={setCategoryId}
        onExportCsv={data ? handleExport : undefined}
      />

      {!overviewQuery.isLoading && !hasAnyData && (
        <div className="nexus-card border-nexus-emerald/30 bg-nexus-emerald/5 p-6">
          <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
            <div>
              <h2 className="text-base font-semibold text-white">
                Nenhum registro encontrado no período selecionado
              </h2>
              <p className="mt-1 text-xs text-zinc-400">
                Envie uma planilha CSV/XLSX no Data Hub ou amplie o intervalo de datas acima para
                visualizar os indicadores reais da operação.
              </p>
            </div>
            <Link to="/app/data-hub" className="nexus-btn-primary shrink-0">
              Abrir Data Hub
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      )}

      {/* KPIs Executivos */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="nexus-card p-5">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-xs font-medium">Receita Líquida (Competência)</span>
            <DollarSign className="h-4 w-4 text-nexus-emerald" />
          </div>
          <p className="mt-3 font-mono text-2xl font-bold text-white">
            {formatCurrency(data?.financial.accrual.net_revenue ?? 0, currency)}
          </p>
          <p className="mt-1 font-mono text-xs text-zinc-400">
            {formatSignedPercent(data?.financial.accrual.revenue_variation_pct)} vs. janela anterior
          </p>
        </div>

        <div className="nexus-card p-5">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-xs font-medium">Resultado Operacional</span>
            <TrendingUp className="h-4 w-4 text-nexus-emerald" />
          </div>
          <p className="mt-3 font-mono text-2xl font-bold text-white">
            {formatCurrency(data?.financial.accrual.operating_result ?? 0, currency)}
          </p>
          <p className="mt-1 font-mono text-xs text-zinc-400">
            Margem Operacional: {formatPercent(data?.financial.accrual.operating_margin_pct)}
          </p>
        </div>

        <div className="nexus-card p-5">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-xs font-medium">Fluxo de Caixa Líquido</span>
            <ShoppingBag className="h-4 w-4 text-sky-400" />
          </div>
          <p className="mt-3 font-mono text-2xl font-bold text-white">
            {formatCurrency(data?.financial.cash.net_cash_flow ?? 0, currency)}
          </p>
          <p className="mt-1 font-mono text-xs text-zinc-400">
            Ticket Médio: {formatCurrency(data?.commercial.kpis.average_ticket, currency)}
          </p>
        </div>

        <div className="nexus-card p-5">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-xs font-medium">Clientes Ativos no Período</span>
            <Users className="h-4 w-4 text-nexus-emerald" />
          </div>
          <p className="mt-3 font-mono text-2xl font-bold text-white">
            {formatNumber(data?.customers.kpis.active_customers ?? 0)}
          </p>
          <p className="mt-1 font-mono text-xs text-zinc-400">
            {formatNumber(data?.customers.kpis.new_customers ?? 0)} novos ·{" "}
            {formatNumber(data?.customers.kpis.recurring_customers ?? 0)} recorrentes
          </p>
        </div>
      </div>

      {/* Gráficos Principais */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="nexus-card p-6 lg:col-span-2">
          <div className="mb-4">
            <h2 className="text-base font-semibold text-white">
              Evolução Financeira: Competência vs. Caixa
            </h2>
            <p className="text-xs text-zinc-400">
              Comparação mensal entre receitas/despesas reconhecidas e fluxo líquido liquidado.
            </p>
          </div>
          <NexusChart option={accrualVsCashOption} height={310} />
        </div>

        <div className="nexus-card p-6">
          <div className="mb-4">
            <h2 className="text-base font-semibold text-white">Receita por Categoria</h2>
            <p className="text-xs text-zinc-400">
              Participação comercial por linha de produto/serviço.
            </p>
          </div>
          {(data?.commercial.revenue_by_category.length ?? 0) > 0 ? (
            <NexusChart option={categoryDonutOption} height={310} />
          ) : (
            <div className="flex h-[310px] items-center justify-center text-center text-xs text-zinc-500">
              Importe vendas categorizadas para visualizar a distribuição por categoria.
            </div>
          )}
        </div>
      </div>

      {/* Atalhos para Deep-Dive */}
      <div className="grid gap-4 md:grid-cols-3">
        <Link
          to="/app/financial"
          className="nexus-card group p-5 transition hover:border-nexus-emerald/50"
        >
          <p className="text-xs font-semibold uppercase tracking-wider text-nexus-emerald">
            Financial Intelligence
          </p>
          <p className="mt-2 text-sm font-medium text-white">
            Contas a Receber ({formatCurrency(data?.financial.cash.accounts_receivable ?? 0, currency)}) e Simulador de Cenários
          </p>
          <span className="mt-3 inline-flex items-center gap-1 text-xs text-zinc-400 group-hover:text-nexus-emeraldBright">
            Explorar painel financeiro <ArrowRight className="h-3.5 w-3.5" />
          </span>
        </Link>

        <Link
          to="/app/customers"
          className="nexus-card group p-5 transition hover:border-nexus-emerald/50"
        >
          <p className="text-xs font-semibold uppercase tracking-wider text-nexus-emerald">
            Customer Intelligence
          </p>
          <p className="mt-2 text-sm font-medium text-white">
            Segmentação RFM, Retenção ({formatPercent(data?.customers.kpis.retention_rate_pct)}) e Ciclo Comercial
          </p>
          <span className="mt-3 inline-flex items-center gap-1 text-xs text-zinc-400 group-hover:text-nexus-emeraldBright">
            Explorar inteligência de clientes <ArrowRight className="h-3.5 w-3.5" />
          </span>
        </Link>

        <Link
          to="/app/performance"
          className="nexus-card group p-5 transition hover:border-nexus-emerald/50"
        >
          <p className="text-xs font-semibold uppercase tracking-wider text-nexus-emerald">
            Performance Intelligence
          </p>
          <p className="mt-2 text-sm font-medium text-white">
            Ranking de Produtos/Serviços, Vendedores e Acompanhamento de Metas
          </p>
          <span className="mt-3 inline-flex items-center gap-1 text-xs text-zinc-400 group-hover:text-nexus-emeraldBright">
            Explorar desempenho comercial <ArrowRight className="h-3.5 w-3.5" />
          </span>
        </Link>
      </div>
    </div>
  );
}
