export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface DashboardKPIs {
  total_revenue: number;
  gross_profit: number;
  this_month_revenue: number;
  prev_month_revenue: number;
  month_growth_pct: number;
  total_orders: number;
  inventory_value: number;
  total_products: number;
  low_stock_count: number;
  out_of_stock_count: number;
  overstock_count: number;
}

export interface DashboardOverview {
  kpis: DashboardKPIs;
  revenue_trend: Array<{ date: string; revenue: number }>;
  top_products: Array<{
    id: number;
    name: string;
    category: string;
    units_sold: number;
    revenue: number;
  }>;
}

export interface ProductInventoryItem {
  id: number;
  sku: string;
  name: string;
  category: string;
  unit: string;
  unit_cost: number;
  selling_price: number;
  supplier_id: number;
  supplier_name: string;
  current_stock: number;
  reorder_threshold: number;
  max_stock: number;
  stock_status: "healthy" | "low_stock" | "out_of_stock" | "overstocked";
  inventory_value: number;
  warehouse_location: string;
  image_url?: string | null;
}

export interface SaleRecord {
  id: number;
  invoice_number: string;
  customer_name: string;
  customer_segment: string;
  sale_date: string;
  total_amount: number;
  total_cost: number;
  gross_profit: number;
  payment_status: string;
  item_count: number;
}

export interface ProductOption {
  id: number;
  sku: string;
  name: string;
  category: string;
  unit: string;
  selling_price: number;
}

export interface ProductForecastResponse {
  product_id: number;
  product_name: string;
  sku: string;
  unit: string;
  horizon_days: number;
  sufficient_data: boolean;
  history_days: number;
  model_name: string;
  trend_direction: string;
  trend_change_pct: number;
  total_predicted_demand: number;
  avg_daily_predicted: number;
  recent_avg_daily_actual: number;
  mae: number | null;
  message?: string;
  forecast_series: Array<{
    date: string;
    predicted_quantity: number;
    confidence_lower: number;
    confidence_upper: number;
  }>;
  actual_vs_predicted: Array<{
    date: string;
    actual_quantity: number;
    predicted_quantity: number;
  }>;
}

export interface RestockRecommendation {
  product_id: number;
  product_name: string;
  sku: string;
  category: string;
  unit: string;
  current_stock: number;
  reorder_threshold: number;
  predicted_demand_30d: number;
  recommended_qty: number;
  unit_cost: number;
  estimated_cost: number;
  priority: "critical" | "high" | "medium" | "low";
  supplier_name: string;
  supplier_lead_time_days: number;
  reason: string;
}

export interface SupplierOption {
  id: number;
  name: string;
  contact_name: string;
  location: string;
  lead_time_days: number;
  reliability_score: number;
}

export interface SupplierCreateInput {
  name: string;
  contact_name: string;
  email: string;
  phone: string;
  lead_time_days: number;
  location: string;
}

export interface ProductTrackingSummary {
  id: number;
  sku: string;
  name: string;
  category: string;
  unit: string;
  unit_cost: number;
  selling_price: number;
  margin_pct: number;
  supplier_id: number;
  supplier_name: string;
  supplier_lead_time_days: number;
  current_stock: number;
  reorder_threshold: number;
  max_stock: number;
  stock_status: "healthy" | "low_stock" | "out_of_stock" | "overstocked";
  inventory_value: number;
  warehouse_location: string;
  image_url?: string | null;
  total_units_sold_30d: number;
  total_revenue_30d: number;
  avg_daily_units_30d: number;
  estimated_days_of_cover: number | null;
  last_restocked_at: string | null;
  updated_at: string | null;
}

export interface ProductTrackingDetail extends ProductTrackingSummary {
  total_profit_30d: number;
  supplier_reliability_score: number;
  recent_sales: Array<{
    invoice_number: string;
    sale_date: string;
    customer_name: string;
    quantity: number;
    line_total: number;
    payment_status: string;
  }>;
  daily_sales_series: Array<{
    date: string;
    units: number;
    revenue: number;
  }>;
}

export interface ProductCreateInput {
  sku: string;
  name: string;
  category: string;
  unit: string;
  unit_cost: number;
  selling_price: number;
  supplier_id: number;
  initial_stock: number;
  reorder_threshold: number;
  max_stock: number;
  warehouse_location: string;
  image_url?: string | null;
}

export interface ProductUpdateInput {
  name?: string;
  category?: string;
  unit?: string;
  unit_cost?: number;
  selling_price?: number;
  supplier_id?: number;
  reorder_threshold?: number;
  max_stock?: number;
  warehouse_location?: string;
  image_url?: string | null;
}

export interface StockAdjustmentInput {
  adjustment_type: "restock" | "deduct" | "set";
  quantity: number;
  note?: string;
}

export interface QuickSaleInput {
  customer_name: string;
  customer_segment: string;
  product_id: number;
  quantity: number;
  payment_status: "paid" | "pending";
}
