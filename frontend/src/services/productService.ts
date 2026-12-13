import { apiClient } from "./api";
import type {
  ProductCreateInput,
  ProductTrackingDetail,
  ProductTrackingSummary,
  ProductUpdateInput,
  QuickSaleInput,
  SaleRecord,
  StockAdjustmentInput,
  SupplierCreateInput,
  SupplierOption,
} from "../types/business";

export const productService = {
  async listSuppliers(): Promise<SupplierOption[]> {
    const res = await apiClient.get<SupplierOption[]>("/suppliers");
    return res.data;
  },

  async createSupplier(payload: SupplierCreateInput): Promise<SupplierOption> {
    const res = await apiClient.post<SupplierOption>("/suppliers", payload);
    return res.data;
  },

  async listTrackedProducts(params?: {
    search?: string;
    category?: string;
    status_filter?: string;
  }): Promise<ProductTrackingSummary[]> {
    const res = await apiClient.get<ProductTrackingSummary[]>("/products/tracking", { params });
    return res.data;
  },

  async getTrackingDetail(productId: number): Promise<ProductTrackingDetail> {
    const res = await apiClient.get<ProductTrackingDetail>(`/products/${productId}/tracking`);
    return res.data;
  },

  async createProduct(payload: ProductCreateInput): Promise<ProductTrackingSummary> {
    const res = await apiClient.post<ProductTrackingSummary>("/products", payload);
    return res.data;
  },

  async updateProduct(productId: number, payload: ProductUpdateInput): Promise<ProductTrackingSummary> {
    const res = await apiClient.patch<ProductTrackingSummary>(`/products/${productId}`, payload);
    return res.data;
  },

  async adjustStock(productId: number, payload: StockAdjustmentInput): Promise<ProductTrackingSummary> {
    const res = await apiClient.post<ProductTrackingSummary>(`/products/${productId}/stock`, payload);
    return res.data;
  },

  async archiveProduct(productId: number): Promise<void> {
    await apiClient.delete(`/products/${productId}`);
  },

  async recordSale(payload: QuickSaleInput): Promise<SaleRecord> {
    const res = await apiClient.post<SaleRecord>("/sales", payload);
    return res.data;
  },
};
