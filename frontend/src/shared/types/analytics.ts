export interface CategoryOption {
  id: string;
  name: string;
  category_type: string;
}

export interface FinancialAccrualMetrics {
  gross_revenue: number;
  discounts: number;
  net_revenue: number;
  expenses: number;
  operating_result: number;
  operating_margin_pct: number | null;
  net_margin_pct: number | null;
  estimated_break_even: number;
  revenue_variation_pct: number | null;
  expenses_variation_pct: number | null;
  result_variation_pct: number | null;
  revenue_source: string;
}

export interface FinancialCashMetrics {
  cash_inflows: number;
  cash_outflows: number;
  net_cash_flow: number;
  accounts_receivable: number;
  accounts_receivable_overdue: number;
  accounts_payable: number;
  accounts_payable_overdue: number;
}

export interface FinancialMonthlyPoint {
  month: string;
  accrual_revenue: number;
  accrual_expenses: number;
  operating_result: number;
  cash_inflows: number;
  cash_outflows: number;
  net_cash_flow: number;
}

export interface CostDistributionItem {
  category: string;
  amount: number;
  share_pct: number;
}

export interface FinancialIntelligenceResponse {
  period: {
    start_date: string;
    end_date: string;
    previous_start_date: string;
    previous_end_date: string;
  };
  accrual: FinancialAccrualMetrics;
  cash: FinancialCashMetrics;
  monthly_series: FinancialMonthlyPoint[];
  cost_distribution: CostDistributionItem[];
  methodology: {
    accrual_rule: string;
    cash_rule: string;
    break_even_note: string;
  };
  currency?: string;
}

export interface ScenarioSimulationResponse {
  baseline: {
    net_revenue: number;
    expenses: number;
    operating_result: number;
  };
  assumptions: {
    revenue_delta_pct: number;
    expense_delta_pct: number;
  };
  projected: {
    net_revenue: number;
    expenses: number;
    operating_result: number;
    operating_margin_pct: number | null;
  };
  period: {
    start_date: string;
    end_date: string;
  };
}

export interface RfmSegmentBucket {
  code: string;
  label: string;
  count: number;
  revenue: number;
  share_pct: number;
}

export interface CustomerProfileItem {
  customer_id: string;
  name: string;
  email: string;
  segment_code: string;
  segment_label: string;
  recency_days: number;
  frequency: number;
  monetary_total: number;
  last_purchase_at: string;
}

export interface CustomerCycleConfigItem {
  id: string;
  segment_name: string;
  expected_repurchase_days: number;
  at_risk_days: number;
  inactive_days: number;
  min_history_days_for_ltv: number;
}

export interface CustomerIntelligenceResponse {
  period: {
    start_date: string;
    end_date: string;
  };
  cycle_config: CustomerCycleConfigItem;
  kpis: {
    total_identified_customers: number;
    active_customers: number;
    new_customers: number;
    recurring_customers: number;
    purchase_frequency: number;
    average_recency_days: number | null;
    retention_rate_pct: number | null;
    estimated_churn_rate_pct: number | null;
    estimated_ltv: number | null;
    ltv_is_reliable: boolean;
    ltv_note: string;
    history_span_days: number;
  };
  rfm_segments: RfmSegmentBucket[];
  top_customers: CustomerProfileItem[];
  currency?: string;
}

export interface PerformanceGoalProgress {
  id: string;
  name: string;
  metric_code: string;
  category_name: string | null;
  period_start: string;
  period_end: string;
  target_value: number;
  actual_value: number;
  attainment_pct: number;
  status: "ACHIEVED" | "IN_PROGRESS";
}

export interface CommercialIntelligenceResponse {
  period: {
    start_date: string;
    end_date: string;
  };
  kpis: {
    gross_sales_amount: number;
    total_sales_amount: number;
    sales_volume: number;
    average_ticket: number | null;
    commercial_growth_pct: number | null;
    conversion_rate_pct: number | null;
    conversion_note: string;
  };
  revenue_by_category: {
    category_id: string | null;
    category_name: string;
    revenue: number;
    volume: number;
    share_pct: number;
  }[];
  revenue_by_period: {
    period: string;
    revenue: number;
    volume: number;
  }[];
  top_products: {
    name: string;
    item_type: string;
    revenue: number;
    quantity: number;
    orders: number;
  }[];
  top_services: {
    name: string;
    item_type: string;
    revenue: number;
    quantity: number;
    orders: number;
  }[];
  by_salesperson: {
    salesperson: string;
    revenue: number;
    volume: number;
    average_ticket: number;
  }[];
  goals?: PerformanceGoalProgress[];
  currency?: string;
}

export interface ExecutiveOverviewResponse {
  period: {
    start_date: string;
    end_date: string;
  };
  financial: FinancialIntelligenceResponse;
  commercial: CommercialIntelligenceResponse;
  customers: CustomerIntelligenceResponse;
  available_categories: CategoryOption[];
  currency: string;
}
