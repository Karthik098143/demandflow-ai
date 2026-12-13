export interface TablePayload {
  title: string;
  columns: string[];
  rows: Array<Array<string | number>>;
}

export interface ChartDataset {
  label: string;
  data: number[];
  borderColor?: string;
  backgroundColor?: string | string[];
  tension?: number;
  fill?: boolean;
}

export interface ChartPayload {
  title: string;
  chart_type: "line" | "bar" | "doughnut";
  labels: string[];
  datasets: ChartDataset[];
}

export interface CitationItem {
  title: string;
  source_name: string;
  url: string;
  findings: string;
  published_at?: string | null;
  retrieved_at: string;
  geographic_coverage?: string | null;
  data_period?: string | null;
}

export interface ProductOpportunityCard {
  name: string;
  category: string;
  opportunity_score: number;
  confidence: "High" | "Medium" | "Low";
  estimated_demand: string;
  competition: string;
  wholesale_price_range: string;
  selling_price_range: string;
  margin_potential: string;
  investment_required: string;
  sourcing_difficulty: string;
  risk_level: string;
  market_evidence: string;
  score_breakdown: Record<string, number>;
  target_customers?: string | null;
  advantages?: string[];
  disadvantages?: string[];
  trend_signal?: string | null;
  image_url?: string | null;
}

export interface CompetitorCardItem {
  competitor_name: string;
  product: string;
  listed_price: string;
  price_value?: number | null;
  features: string[];
  listing_url: string;
  image_url?: string | null;
  customer_feedback?: string | null;
  advantages: string[];
  weaknesses: string[];
  source_name: string;
}

export interface SupplierCardItem {
  supplier_name: string;
  product: string;
  location: string;
  listed_price: string;
  price_numeric?: number | null;
  moq: string;
  website?: string | null;
  contact_info?: string | null;
  source_url?: string | null;
  source_name: string;
  verification_status: string;
  availability?: string | null;
  shipping_info?: string | null;
  reputation_indicators?: string | null;
}

export interface FinancialKpiItem {
  label: string;
  value: string;
  tone?: string;
}

export interface ImageAttachmentPayload {
  data_base64: string;
  mime_type: "image/png" | "image/jpeg" | "image/webp" | "image/gif";
  filename?: string;
  preview_url?: string;
}

export interface StoredImageAttachment {
  data_url: string;
  filename?: string;
}

export interface GeneratedImageItem {
  data_url: string;
  caption?: string;
  model?: string;
}

export interface ActionLinkItem {
  label: string;
  url: string;
  description?: string | null;
  external?: boolean;
}

export interface StructuredAssistantData {
  tables: TablePayload[];
  charts: ChartPayload[];
  citations?: CitationItem[];
  product_cards?: ProductOpportunityCard[];
  competitor_cards?: CompetitorCardItem[];
  supplier_cards?: SupplierCardItem[];
  action_links?: ActionLinkItem[];
  redirect_to?: string | null;
  kpis?: FinancialKpiItem[];
  attachments?: StoredImageAttachment[];
  generated_images?: GeneratedImageItem[];
  sources: string[];
  follow_ups?: string[];
  mode: string;
  model_used?: string | null;
  latency_ms?: number | null;
  warning?: string | null;
}

export interface AssistantStatus {
  gemini_configured: boolean;
  gemini_model: string;
  tools_count: number;
  tools: string[];
  user_role: string;
}

export interface ChatMessageItem {
  id: number;
  conversation_id: number;
  role: "user" | "assistant";
  message: string;
  structured_data?: StructuredAssistantData | null;
  intent?: string | null;
  tokens_used?: number | null;
  created_at: string;
}

export interface ConversationSummary {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  last_message_preview?: string | null;
}

export interface ConversationDetail {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
  messages: ChatMessageItem[];
}

export interface ChatResponsePayload {
  conversation_id: number;
  conversation_title: string;
  user_message: ChatMessageItem;
  assistant_message: ChatMessageItem;
}

export interface SavedProductItem {
  id: number;
  conversation_id?: number | null;
  name: string;
  category: string;
  opportunity_score: number;
  confidence: string;
  wholesale_price_range?: string | null;
  selling_price_range?: string | null;
  margin_potential?: string | null;
  investment_required?: string | null;
  estimated_demand?: string | null;
  risk_level?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface SavedSupplierItem {
  id: number;
  conversation_id?: number | null;
  supplier_name: string;
  product: string;
  location?: string | null;
  listed_price?: string | null;
  moq?: string | null;
  website?: string | null;
  contact_info?: string | null;
  source_url?: string | null;
  source_name: string;
  verification_status?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface ResearchSourceItem {
  id: number;
  title: string;
  source_name: string;
  url: string;
  findings?: string | null;
  published_at?: string | null;
  retrieved_at: string;
}

export interface ResearchReportItem {
  id: number;
  conversation_id?: number | null;
  title: string;
  summary: string;
  report_markdown: string;
  structured_data?: StructuredAssistantData | null;
  sources: ResearchSourceItem[];
  created_at: string;
}
