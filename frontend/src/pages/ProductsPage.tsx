import React, { useCallback, useEffect, useMemo, useState } from "react";
import "chart.js/auto";
import { Bar } from "react-chartjs-2";
import {
  Activity,
  AlertTriangle,
  Archive,
  Boxes,
  CheckCircle2,
  Edit3,
  ImagePlus,
  PackagePlus,
  Plus,
  Search,
  ShoppingCart,
  SlidersHorizontal,
  TrendingUp,
  Truck,
  X,
} from "lucide-react";
import { productService } from "../services/productService";
import type {
  ProductCreateInput,
  ProductTrackingDetail,
  ProductTrackingSummary,
  QuickSaleInput,
  StockAdjustmentInput,
  SupplierOption,
} from "../types/business";

const STATUS_BADGES: Record<string, string> = {
  out_of_stock: "border-rose-500/35 bg-rose-500/15 text-rose-300",
  low_stock: "border-amber-500/35 bg-amber-500/15 text-amber-300",
  overstocked: "border-violet-500/35 bg-violet-500/15 text-violet-300",
  healthy: "border-emerald-500/35 bg-emerald-500/15 text-emerald-300",
};

const BAR_COLORS: Record<string, string> = {
  out_of_stock: "bg-rose-500",
  low_stock: "bg-amber-400",
  overstocked: "bg-violet-500",
  healthy: "bg-emerald-400",
};

const DEFAULT_PRODUCT_CATEGORIES = [
  "Grains",
  "Pulses",
  "Edible Oil",
  "Sweeteners",
  "Beverages",
  "Condiments",
  "Spices & Herbs",
  "Organic Foods",
  "Hydration & Kitchenware",
  "Apparel & Textiles",
  "Electronics Accessories",
  "Beauty & Skincare",
  "Home & Living",
  "Festive & Gifting",
  "Packaging & Supplies",
  "Other",
];

export const ProductsPage: React.FC = () => {
  const [products, setProducts] = useState<ProductTrackingSummary[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [bannerError, setBannerError] = useState<string | null>(null);
  const [bannerSuccess, setBannerSuccess] = useState<string | null>(null);

  // Add / Edit Product Modal
  const [productModalOpen, setProductModalOpen] = useState(false);
  const [editingProduct, setEditingProduct] = useState<ProductTrackingSummary | null>(null);
  const [formState, setFormState] = useState<ProductCreateInput>({
    sku: "",
    name: "",
    category: "Grains",
    unit: "bag",
    unit_cost: 20,
    selling_price: 28,
    supplier_id: 1,
    initial_stock: 100,
    reorder_threshold: 30,
    max_stock: 500,
    warehouse_location: "Zone A",
  });
  const [submittingProduct, setSubmittingProduct] = useState(false);

  // Quick Add Supplier inside Product Modal
  const [showNewSupplier, setShowNewSupplier] = useState(false);
  const [newSupName, setNewSupName] = useState("");
  const [newSupLocation, setNewSupLocation] = useState("Bengaluru, India");
  const [newSupLeadDays, setNewSupLeadDays] = useState(5);

  // Stock Adjustment Modal
  const [stockTarget, setStockTarget] = useState<ProductTrackingSummary | null>(null);
  const [stockAdjType, setStockAdjType] = useState<StockAdjustmentInput["adjustment_type"]>("restock");
  const [stockQty, setStockQty] = useState(50);
  const [submittingStock, setSubmittingStock] = useState(false);

  // Record Sale Modal
  const [saleModalOpen, setSaleModalOpen] = useState(false);
  const [saleForm, setSaleForm] = useState<QuickSaleInput>({
    customer_name: "",
    customer_segment: "Wholesale Retailer",
    product_id: 0,
    quantity: 10,
    payment_status: "paid",
  });
  const [submittingSale, setSubmittingSale] = useState(false);

  // Live Tracking Detail Drawer
  const [trackingDetail, setTrackingDetail] = useState<ProductTrackingDetail | null>(null);
  const [loadingTracking, setLoadingTracking] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [tracked, sups] = await Promise.all([
        productService.listTrackedProducts(),
        productService.listSuppliers(),
      ]);
      setProducts(tracked);
      setSuppliers(sups);
      if (sups.length > 0) {
        setFormState((prev) => ({
          ...prev,
          supplier_id: prev.supplier_id || sups[0].id,
        }));
      }
      if (tracked.length > 0) {
        setSaleForm((prev) => ({
          ...prev,
          product_id: prev.product_id || tracked[0].id,
        }));
      }
    } catch {
      setBannerError("Failed to load tracked products or suppliers.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const categories = useMemo(() => {
    const unique = Array.from(new Set(products.map((p) => p.category))).sort();
    return ["all", ...unique];
  }, [products]);

  const selectableCategories = useMemo(() => {
    const merged = new Set<string>(DEFAULT_PRODUCT_CATEGORIES);
    products.forEach((p) => {
      if (p.category?.trim()) merged.add(p.category.trim());
    });
    if (formState.category?.trim()) {
      merged.add(formState.category.trim());
    }
    return Array.from(merged);
  }, [products, formState.category]);

  const filteredProducts = useMemo(() => {
    const q = search.trim().toLowerCase();
    return products.filter((p) => {
      if (statusFilter !== "all" && p.stock_status !== statusFilter) return false;
      if (categoryFilter !== "all" && p.category !== categoryFilter) return false;
      if (
        q &&
        !p.name.toLowerCase().includes(q) &&
        !p.sku.toLowerCase().includes(q) &&
        !p.category.toLowerCase().includes(q) &&
        !p.supplier_name.toLowerCase().includes(q) &&
        !p.warehouse_location.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [products, search, statusFilter, categoryFilter]);

  const kpis = useMemo(() => {
    const total = products.length;
    const healthy = products.filter((p) => p.stock_status === "healthy").length;
    const alerts = products.filter(
      (p) => p.stock_status === "low_stock" || p.stock_status === "out_of_stock"
    ).length;
    const totalInvValue = products.reduce((acc, p) => acc + p.inventory_value, 0);
    const units30d = products.reduce((acc, p) => acc + p.total_units_sold_30d, 0);
    return { total, healthy, alerts, totalInvValue, units30d };
  }, [products]);

  const flashSuccess = (msg: string) => {
    setBannerError(null);
    setBannerSuccess(msg);
    setTimeout(() => setBannerSuccess(null), 4500);
  };

  const openAddProduct = () => {
    setEditingProduct(null);
    setShowNewSupplier(false);
    setBannerError(null);
    setFormState({
      sku: "",
      name: "",
      category: categories[1] || "Grains",
      unit: "bag",
      unit_cost: 20,
      selling_price: 28,
      supplier_id: suppliers[0]?.id || 0,
      initial_stock: 100,
      reorder_threshold: 30,
      max_stock: 500,
      warehouse_location: "Zone A",
      image_url: "",
    });
    if (suppliers.length === 0) {
      setShowNewSupplier(true);
    }
    setProductModalOpen(true);
  };

  const openEditProduct = (item: ProductTrackingSummary) => {
    setEditingProduct(item);
    setShowNewSupplier(false);
    setBannerError(null);
    setFormState({
      sku: item.sku,
      name: item.name,
      category: item.category,
      unit: item.unit,
      unit_cost: item.unit_cost,
      selling_price: item.selling_price,
      supplier_id: item.supplier_id,
      initial_stock: item.current_stock,
      reorder_threshold: item.reorder_threshold,
      max_stock: item.max_stock,
      warehouse_location: item.warehouse_location,
      image_url: item.image_url || "",
    });
    setProductModalOpen(true);
  };

  const handleCreateQuickSupplier = async () => {
    if (newSupName.trim().length < 2) {
      setBannerError("Supplier name must be at least 2 characters.");
      return;
    }
    try {
      const created = await productService.createSupplier({
        name: newSupName.trim(),
        contact_name: "Wholesale Desk",
        email: "orders@supplier.local",
        phone: "+91-9800000000",
        lead_time_days: Number(newSupLeadDays) || 5,
        location: newSupLocation.trim() || "India",
      });
      setSuppliers((prev) => [...prev, created].sort((a, b) => a.name.localeCompare(b.name)));
      setFormState((prev) => ({ ...prev, supplier_id: created.id }));
      setNewSupName("");
      setShowNewSupplier(false);
    } catch (err: any) {
      setBannerError(err?.response?.data?.detail || "Could not create supplier.");
    }
  };

  const handleSaveProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    setBannerError(null);
    if (!Number(formState.supplier_id)) {
      setBannerError("Please create and select a supplier first using Quick Add Supplier.");
      setShowNewSupplier(true);
      return;
    }
    setSubmittingProduct(true);
    try {
      if (editingProduct) {
        const updated = await productService.updateProduct(editingProduct.id, {
          name: formState.name,
          category: formState.category,
          unit: formState.unit,
          unit_cost: Number(formState.unit_cost),
          selling_price: Number(formState.selling_price),
          supplier_id: Number(formState.supplier_id),
          reorder_threshold: Number(formState.reorder_threshold),
          max_stock: Number(formState.max_stock),
          warehouse_location: formState.warehouse_location,
          image_url: formState.image_url?.trim() || null,
        });
        setProducts((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
        flashSuccess(`Updated product "${updated.name}".`);
      } else {
        const created = await productService.createProduct({
          ...formState,
          sku: formState.sku.trim().toUpperCase(),
          unit_cost: Number(formState.unit_cost),
          selling_price: Number(formState.selling_price),
          supplier_id: Number(formState.supplier_id),
          initial_stock: Number(formState.initial_stock),
          reorder_threshold: Number(formState.reorder_threshold),
          max_stock: Number(formState.max_stock),
          image_url: formState.image_url?.trim() || null,
        });
        setProducts((prev) => [created, ...prev]);
        flashSuccess(`Added new tracked product "${created.name}" (${created.sku}).`);
      }
      setProductModalOpen(false);
    } catch (err: any) {
      setBannerError(err?.response?.data?.detail || "Failed to save product.");
    } finally {
      setSubmittingProduct(false);
    }
  };

  const handleAdjustStock = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!stockTarget) return;
    setSubmittingStock(true);
    setBannerError(null);
    try {
      const updated = await productService.adjustStock(stockTarget.id, {
        adjustment_type: stockAdjType,
        quantity: Number(stockQty),
      });
      setProducts((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      if (trackingDetail?.id === updated.id) {
        const detail = await productService.getTrackingDetail(updated.id);
        setTrackingDetail(detail);
      }
      flashSuccess(`Stock updated for "${updated.name}": ${updated.current_stock} ${updated.unit}s.`);
      setStockTarget(null);
    } catch (err: any) {
      setBannerError(err?.response?.data?.detail || "Stock adjustment failed.");
    } finally {
      setSubmittingStock(false);
    }
  };

  const handleRecordSale = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmittingSale(true);
    setBannerError(null);
    try {
      const sale = await productService.recordSale({
        ...saleForm,
        product_id: Number(saleForm.product_id),
        quantity: Number(saleForm.quantity),
      });
      await loadData();
      if (trackingDetail?.id === saleForm.product_id) {
        const detail = await productService.getTrackingDetail(saleForm.product_id);
        setTrackingDetail(detail);
      }
      flashSuccess(`Recorded sale ${sale.invoice_number} (₹${sale.total_amount.toLocaleString()}) and updated stock.`);
      setSaleModalOpen(false);
      setSaleForm((prev) => ({ ...prev, customer_name: "", quantity: 10 }));
    } catch (err: any) {
      setBannerError(err?.response?.data?.detail || "Could not record sale.");
    } finally {
      setSubmittingSale(false);
    }
  };

  const handleArchiveProduct = async (item: ProductTrackingSummary) => {
    if (!window.confirm(`Archive "${item.name}" (${item.sku}) from active catalog tracking?`)) return;
    try {
      await productService.archiveProduct(item.id);
      setProducts((prev) => prev.filter((p) => p.id !== item.id));
      if (trackingDetail?.id === item.id) setTrackingDetail(null);
      flashSuccess(`Archived "${item.name}". Historical invoices remain preserved.`);
    } catch (err: any) {
      setBannerError(err?.response?.data?.detail || "Could not archive product.");
    }
  };

  const openTrackingDrawer = async (productId: number) => {
    setLoadingTracking(true);
    setBannerError(null);
    try {
      const detail = await productService.getTrackingDetail(productId);
      setTrackingDetail(detail);
    } catch {
      setBannerError("Failed to load live product tracking details.");
    } finally {
      setLoadingTracking(false);
    }
  };

  const liveFormMargin = useMemo(() => {
    const sell = Number(formState.selling_price);
    const cost = Number(formState.unit_cost);
    if (!sell || sell <= 0) return 0;
    return (((sell - cost) / sell) * 100).toFixed(1);
  }, [formState.unit_cost, formState.selling_price]);

  return (
    <div className="space-y-6">
      {/* Header & Seller Action Buttons */}
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-lg font-bold text-white">Seller Product Catalog &amp; Live Tracking</h2>
          <p className="text-xs text-slate-400">
            Add new wholesale SKUs, monitor live stock levels, days-of-cover, velocity, and record orders.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => {
              setBannerError(null);
              if (products.length > 0 && !saleForm.product_id) {
                setSaleForm((prev) => ({ ...prev, product_id: products[0].id }));
              }
              setSaleModalOpen(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-navy-900 px-3.5 py-2 text-xs font-semibold text-slate-200 transition hover:border-blue-500/60 hover:text-white"
          >
            <ShoppingCart className="h-4 w-4 text-emerald-400" />
            Record Sale
          </button>
          <button
            type="button"
            onClick={openAddProduct}
            className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-blue-600/20 transition hover:brightness-110"
          >
            <PackagePlus className="h-4 w-4" />
            Add Product
          </button>
        </div>
      </div>

      {bannerSuccess && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-200">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
          <span>{bannerSuccess}</span>
        </div>
      )}

      {bannerError && !productModalOpen && !stockTarget && !saleModalOpen && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-500/35 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
          <AlertTriangle className="h-4 w-4 shrink-0 text-rose-400" />
          <span>{bannerError}</span>
        </div>
      )}

      {/* KPI Strip */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        {[
          { label: "Tracked Active SKUs", value: kpis.total.toString(), icon: Boxes, tone: "text-blue-400" },
          { label: "Healthy Stock", value: kpis.healthy.toString(), icon: CheckCircle2, tone: "text-emerald-400" },
          { label: "Low / Out Alerts", value: kpis.alerts.toString(), icon: AlertTriangle, tone: "text-amber-400" },
          {
            label: "Warehouse Cost Value",
            value: `₹${kpis.totalInvValue.toLocaleString(undefined, { maximumFractionDigits: 0 })}`,
            icon: SlidersHorizontal,
            tone: "text-violet-400",
          },
          { label: "30d Units Moved", value: kpis.units30d.toLocaleString(), icon: TrendingUp, tone: "text-cyan-400" },
        ].map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="rounded-2xl border border-slate-800/90 bg-navy-900/80 p-4">
              <div className="flex items-center justify-between text-[11px] text-slate-400">
                <span>{card.label}</span>
                <Icon className={`h-4 w-4 ${card.tone}`} />
              </div>
              <div className="mt-2 text-xl font-bold text-white">{card.value}</div>
            </div>
          );
        })}
      </div>

      {/* Filters */}
      <div className="flex flex-col gap-3 rounded-2xl border border-slate-800 bg-navy-900/75 p-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-1 flex-wrap items-center gap-2">
          <div className="relative min-w-[210px] flex-1">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search SKU, product name, supplier, warehouse..."
              className="w-full rounded-xl border border-slate-800 bg-navy-950 py-2 pl-9 pr-3 text-xs text-slate-100 placeholder-slate-500 focus:border-blue-500 focus:outline-none"
            />
          </div>
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-xs text-slate-200 focus:border-blue-500 focus:outline-none"
          >
            {categories.map((cat) => (
              <option key={cat} value={cat}>
                {cat === "all" ? "All Categories" : cat}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {["all", "out_of_stock", "low_stock", "healthy", "overstocked"].map((st) => (
            <button
              key={st}
              type="button"
              onClick={() => setStatusFilter(st)}
              className={`rounded-lg border px-2.5 py-1.5 text-[11px] font-medium capitalize transition ${
                statusFilter === st
                  ? "border-blue-500 bg-blue-500/20 text-white"
                  : "border-slate-800 bg-navy-950 text-slate-400 hover:text-white"
              }`}
            >
              {st.replace("_", " ")}
            </button>
          ))}
        </div>
      </div>

      {/* Product Tracking Table */}
      <div className="overflow-hidden rounded-2xl border border-slate-800 bg-navy-900/80">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 bg-navy-950/70 text-slate-400">
                <th className="px-4 py-3">SKU &amp; Product</th>
                <th className="px-4 py-3">Pricing / Margin</th>
                <th className="px-4 py-3">Stock Level &amp; Gauge</th>
                <th className="px-4 py-3">30d Velocity</th>
                <th className="px-4 py-3">Days Cover</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-slate-400">
                    Loading live product tracking data...
                  </td>
                </tr>
              ) : filteredProducts.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-slate-400">
                    No matching products found. Click &ldquo;Add Product&rdquo; to create a new tracked SKU.
                  </td>
                </tr>
              ) : (
                filteredProducts.map((p) => {
                  const pct = Math.min(100, Math.round((p.current_stock / Math.max(1, p.max_stock)) * 100));
                  const leadRisk =
                    p.estimated_days_of_cover !== null &&
                    p.estimated_days_of_cover <= p.supplier_lead_time_days;
                  return (
                    <tr key={p.id} className="hover:bg-slate-800/30">
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-3">
                          {p.image_url ? (
                            <img
                              src={p.image_url}
                              alt={p.name}
                              className="h-10 w-10 shrink-0 rounded-lg border border-slate-700 object-cover"
                            />
                          ) : (
                            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-slate-800 bg-navy-950 text-xs font-bold text-blue-300">
                              {p.name.slice(0, 2).toUpperCase()}
                            </div>
                          )}
                          <div className="min-w-0">
                            <div className="font-semibold text-white">{p.name}</div>
                            <div className="mt-0.5 text-[11px] text-slate-400">
                              <span className="font-mono text-blue-300">{p.sku}</span> • {p.category} •{" "}
                              {p.warehouse_location}
                            </div>
                            <div className="text-[10px] text-slate-500">
                              Supplier: {p.supplier_name} ({p.supplier_lead_time_days}d lead)
                            </div>
                          </div>
                        </div>
                      </td>

                      <td className="px-4 py-3">
                        <div className="text-slate-100">
                          Sell <strong>₹{p.selling_price.toFixed(2)}</strong> / {p.unit}
                        </div>
                        <div className="text-[11px] text-slate-400">
                          Cost ₹{p.unit_cost.toFixed(2)} •{" "}
                          <span className="text-emerald-300">{p.margin_pct}% margin</span>
                        </div>
                      </td>

                      <td className="min-w-[165px] px-4 py-3">
                        <div className="flex items-center justify-between text-[11px]">
                          <span className="font-semibold text-slate-100">
                            {p.current_stock} {p.unit}s
                          </span>
                          <span className="text-slate-500">
                            min {p.reorder_threshold} / max {p.max_stock}
                          </span>
                        </div>
                        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                          <div
                            className={`h-full rounded-full ${BAR_COLORS[p.stock_status] || "bg-blue-500"}`}
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </td>

                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-200">{p.total_units_sold_30d} sold</div>
                        <div className="text-[11px] text-slate-400">
                          {p.avg_daily_units_30d}/day • ₹{p.total_revenue_30d.toLocaleString()}
                        </div>
                      </td>

                      <td className="px-4 py-3">
                        {p.estimated_days_of_cover === null ? (
                          <span className="text-slate-500">No 30d sales</span>
                        ) : (
                          <span
                            className={`font-semibold ${
                              leadRisk ? "text-rose-300" : "text-slate-200"
                            }`}
                          >
                            {p.estimated_days_of_cover}d {leadRisk ? "(Below Lead)" : ""}
                          </span>
                        )}
                      </td>

                      <td className="px-4 py-3 capitalize">
                        <span
                          className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                            STATUS_BADGES[p.stock_status] || ""
                          }`}
                        >
                          {p.stock_status.replace("_", " ")}
                        </span>
                      </td>

                      <td className="px-4 py-3">
                        <div className="flex items-center justify-end gap-1.5">
                          <button
                            type="button"
                            onClick={() => openTrackingDrawer(p.id)}
                            className="inline-flex items-center gap-1 rounded-lg border border-blue-500/40 bg-blue-500/15 px-2.5 py-1 text-[11px] font-medium text-blue-200 hover:bg-blue-500/25"
                            title="Inspect product sales velocity and stock history"
                          >
                            <Activity className="h-3 w-3" />
                            Track
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setStockTarget(p);
                              setStockAdjType("restock");
                              setStockQty(50);
                              setBannerError(null);
                            }}
                            className="rounded-lg border border-emerald-500/35 bg-emerald-500/10 px-2.5 py-1 text-[11px] font-medium text-emerald-300 hover:bg-emerald-500/20"
                            title="Restock or adjust stock"
                          >
                            Restock
                          </button>
                          <button
                            type="button"
                            onClick={() => openEditProduct(p)}
                            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
                            title="Edit product"
                          >
                            <Edit3 className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleArchiveProduct(p)}
                            className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-500/20 hover:text-rose-300"
                            title="Archive product"
                          >
                            <Archive className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add / Edit Product Modal */}
      {productModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-2xl border border-slate-800 bg-navy-900 p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-slate-800 pb-3">
              <h3 className="text-base font-bold text-white">
                {editingProduct ? `Edit Product — ${editingProduct.sku}` : "Add New Wholesale Product"}
              </h3>
              <button
                type="button"
                onClick={() => setProductModalOpen(false)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {bannerError && (
              <div className="mb-4 rounded-xl border border-rose-500/35 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
                {bannerError}
              </div>
            )}

            <form onSubmit={handleSaveProduct} className="space-y-4 text-xs">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block font-medium text-slate-300">SKU *</label>
                  <input
                    type="text"
                    required
                    disabled={Boolean(editingProduct)}
                    placeholder="e.g., BOT-SS-1L"
                    value={formState.sku}
                    onChange={(e) => setFormState((prev) => ({ ...prev, sku: e.target.value }))}
                    className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white disabled:opacity-60"
                  />
                </div>
                <div>
                  <label className="mb-1 block font-medium text-slate-300">Product Name *</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g., Insulated Steel Bottle 1L"
                    value={formState.name}
                    onChange={(e) => setFormState((prev) => ({ ...prev, name: e.target.value }))}
                    className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                  />
                </div>
                <div>
                  <label className="mb-1 block font-medium text-slate-300">Category *</label>
                  <select
                    required
                    value={formState.category}
                    onChange={(e) => setFormState((prev) => ({ ...prev, category: e.target.value }))}
                    className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                  >
                    {selectableCategories.map((cat) => (
                      <option key={cat} value={cat}>
                        {cat}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-medium text-slate-300">Unit *</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g., piece, bag, box, kg"
                    value={formState.unit}
                    onChange={(e) => setFormState((prev) => ({ ...prev, unit: e.target.value }))}
                    className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                  />
                </div>
                <div>
                  <label className="mb-1 block font-medium text-slate-300">Unit Cost (₹)*</label>
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    required
                    value={formState.unit_cost}
                    onChange={(e) =>
                      setFormState((prev) => ({ ...prev, unit_cost: Number(e.target.value) }))
                    }
                    className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                  />
                </div>
                <div>
                  <label className="mb-1 flex items-center justify-between font-medium text-slate-300">
                    <span>Selling Price (₹)*</span>
                    <span className="text-[11px] text-emerald-400">Est. Margin: {liveFormMargin}%</span>
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    required
                    value={formState.selling_price}
                    onChange={(e) =>
                      setFormState((prev) => ({ ...prev, selling_price: Number(e.target.value) }))
                    }
                    className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                  />
                </div>
              </div>

              <div>
                <div className="mb-1 flex items-center justify-between">
                  <label className="font-medium text-slate-300">Supplier *</label>
                  <button
                    type="button"
                    onClick={() => setShowNewSupplier((v) => !v)}
                    className="inline-flex items-center gap-1 text-[11px] font-medium text-blue-400 hover:text-blue-300"
                  >
                    <Plus className="h-3 w-3" />
                    {showNewSupplier ? "Cancel New Supplier" : "Quick Add Supplier"}
                  </button>
                </div>
                <select
                  value={formState.supplier_id}
                  onChange={(e) =>
                    setFormState((prev) => ({ ...prev, supplier_id: Number(e.target.value) }))
                  }
                  className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                >
                  {suppliers.length === 0 ? (
                    <option value={0}>No suppliers yet — add one below first</option>
                  ) : (
                    suppliers.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name} ({s.location} • {s.lead_time_days}d lead)
                      </option>
                    ))
                  )}
                </select>

                {showNewSupplier && (
                  <div className="mt-2 rounded-xl border border-blue-500/30 bg-navy-950/80 p-3">
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                      <input
                        type="text"
                        placeholder="Supplier company name"
                        value={newSupName}
                        onChange={(e) => setNewSupName(e.target.value)}
                        className="rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-1.5 text-white"
                      />
                      <input
                        type="text"
                        placeholder="Location"
                        value={newSupLocation}
                        onChange={(e) => setNewSupLocation(e.target.value)}
                        className="rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-1.5 text-white"
                      />
                      <input
                        type="number"
                        min={1}
                        max={60}
                        placeholder="Lead days"
                        value={newSupLeadDays}
                        onChange={(e) => setNewSupLeadDays(Number(e.target.value))}
                        className="rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-1.5 text-white"
                      />
                    </div>
                    <button
                      type="button"
                      onClick={handleCreateQuickSupplier}
                      className="mt-2 rounded-lg bg-blue-600 px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-blue-500"
                    >
                      Save Supplier &amp; Select
                    </button>
                  </div>
                )}
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {!editingProduct && (
                  <div>
                    <label className="mb-1 block font-medium text-slate-300">Initial Stock</label>
                    <input
                      type="number"
                      min={0}
                      required
                      value={formState.initial_stock}
                      onChange={(e) =>
                        setFormState((prev) => ({ ...prev, initial_stock: Number(e.target.value) }))
                      }
                      className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                    />
                  </div>
                )}
                <div>
                  <label className="mb-1 block font-medium text-slate-300">Reorder Threshold</label>
                  <input
                    type="number"
                    min={0}
                    required
                    value={formState.reorder_threshold}
                    onChange={(e) =>
                      setFormState((prev) => ({
                        ...prev,
                        reorder_threshold: Number(e.target.value),
                      }))
                    }
                    className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                  />
                </div>
                <div>
                  <label className="mb-1 block font-medium text-slate-300">Max Capacity</label>
                  <input
                    type="number"
                    min={1}
                    required
                    value={formState.max_stock}
                    onChange={(e) =>
                      setFormState((prev) => ({ ...prev, max_stock: Number(e.target.value) }))
                    }
                    className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                  />
                </div>
                <div className={editingProduct ? "col-span-2" : ""}>
                  <label className="mb-1 block font-medium text-slate-300">Warehouse Zone</label>
                  <input
                    type="text"
                    required
                    value={formState.warehouse_location}
                    onChange={(e) =>
                      setFormState((prev) => ({ ...prev, warehouse_location: e.target.value }))
                    }
                    className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block font-medium text-slate-300">
                  Product Photo (Upload or Image URL)
                </label>
                <div className="flex flex-wrap items-center gap-2">
                  {formState.image_url && (
                    <img
                      src={formState.image_url}
                      alt="Product preview"
                      className="h-11 w-11 rounded-lg border border-slate-700 object-cover"
                    />
                  )}
                  <input
                    type="text"
                    placeholder="Paste https://... image URL or upload file ->"
                    value={formState.image_url || ""}
                    onChange={(e) =>
                      setFormState((prev) => ({ ...prev, image_url: e.target.value }))
                    }
                    className="min-w-[180px] flex-1 rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                  />
                  <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-slate-700 bg-navy-950 px-3 py-2 font-medium text-slate-200 hover:border-blue-500/60">
                    <ImagePlus className="h-4 w-4 text-blue-400" />
                    Upload
                    <input
                      type="file"
                      accept="image/png,image/jpeg,image/webp"
                      className="hidden"
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        if (!file) return;
                        const reader = new FileReader();
                        reader.onload = () => {
                          const img = new Image();
                          img.onload = () => {
                            const scale = Math.min(1, 512 / Math.max(img.width, img.height));
                            const canvas = document.createElement("canvas");
                            canvas.width = Math.max(1, Math.round(img.width * scale));
                            canvas.height = Math.max(1, Math.round(img.height * scale));
                            const ctx = canvas.getContext("2d");
                            if (ctx) {
                              ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
                              setFormState((prev) => ({
                                ...prev,
                                image_url: canvas.toDataURL("image/jpeg", 0.85),
                              }));
                            }
                          };
                          img.src = String(reader.result || "");
                        };
                        reader.readAsDataURL(file);
                      }}
                    />
                  </label>
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setProductModalOpen(false)}
                  className="rounded-xl border border-slate-700 px-4 py-2 text-slate-300 hover:bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submittingProduct}
                  className="rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-5 py-2 font-semibold text-white hover:brightness-110 disabled:opacity-50"
                >
                  {submittingProduct
                    ? "Saving..."
                    : editingProduct
                    ? "Update Product"
                    : "Save & Track Product"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Stock Adjustment Modal */}
      {stockTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-navy-900 p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-slate-800 pb-3">
              <h3 className="text-sm font-bold text-white">Adjust Stock — {stockTarget.name}</h3>
              <button
                type="button"
                onClick={() => setStockTarget(null)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {bannerError && (
              <div className="mb-3 rounded-xl border border-rose-500/35 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
                {bannerError}
              </div>
            )}
            <form onSubmit={handleAdjustStock} className="space-y-4 text-xs">
              <div className="rounded-xl border border-slate-800 bg-navy-950/70 px-3 py-2 text-slate-300">
                Current Stock: <strong>{stockTarget.current_stock} {stockTarget.unit}s</strong>
              </div>
              <div className="grid grid-cols-3 gap-2">
                {(["restock", "deduct", "set"] as const).map((t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => setStockAdjType(t)}
                    className={`rounded-xl border py-2 font-semibold capitalize ${
                      stockAdjType === t
                        ? "border-blue-500 bg-blue-500/20 text-white"
                        : "border-slate-800 bg-navy-950 text-slate-400"
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-300">Quantity</label>
                <input
                  type="number"
                  min={stockAdjType === "set" ? 0 : 1}
                  required
                  value={stockQty}
                  onChange={(e) => setStockQty(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setStockTarget(null)}
                  className="rounded-xl border border-slate-700 px-4 py-2 text-slate-300"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submittingStock}
                  className="rounded-xl bg-blue-600 px-4 py-2 font-semibold text-white hover:bg-blue-500 disabled:opacity-50"
                >
                  {submittingStock ? "Updating..." : "Apply Stock Update"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Record Sale Modal */}
      {saleModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-navy-900 p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-slate-800 pb-3">
              <h3 className="text-sm font-bold text-white">Record Wholesale Sale Order</h3>
              <button
                type="button"
                onClick={() => setSaleModalOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {bannerError && (
              <div className="mb-3 rounded-xl border border-rose-500/35 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
                {bannerError}
              </div>
            )}
            <form onSubmit={handleRecordSale} className="space-y-3 text-xs">
              <div>
                <label className="mb-1 block font-medium text-slate-300">Product *</label>
                <select
                  value={saleForm.product_id}
                  onChange={(e) =>
                    setSaleForm((prev) => ({ ...prev, product_id: Number(e.target.value) }))
                  }
                  className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                >
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} — {p.current_stock} {p.unit}s avail (₹{p.selling_price.toFixed(2)})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block font-medium text-slate-300">Buyer / Customer Name *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g., Metro Fresh Distributors"
                  value={saleForm.customer_name}
                  onChange={(e) =>
                    setSaleForm((prev) => ({ ...prev, customer_name: e.target.value }))
                  }
                  className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block font-medium text-slate-300">Quantity *</label>
                  <input
                    type="number"
                    min={1}
                    required
                    value={saleForm.quantity}
                    onChange={(e) =>
                      setSaleForm((prev) => ({ ...prev, quantity: Number(e.target.value) }))
                    }
                    className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                  />
                </div>
                <div>
                  <label className="mb-1 block font-medium text-slate-300">Payment Status</label>
                  <select
                    value={saleForm.payment_status}
                    onChange={(e) =>
                      setSaleForm((prev) => ({
                        ...prev,
                        payment_status: e.target.value as "paid" | "pending",
                      }))
                    }
                    className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-white"
                  >
                    <option value="paid">Paid</option>
                    <option value="pending">Pending</option>
                  </select>
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setSaleModalOpen(false)}
                  className="rounded-xl border border-slate-700 px-4 py-2 text-slate-300"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submittingSale}
                  className="rounded-xl bg-emerald-600 px-4 py-2 font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
                >
                  {submittingSale ? "Recording..." : "Submit Sale & Deduct Stock"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Product Tracking Detail Modal */}
      {(trackingDetail || loadingTracking) && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-800 bg-navy-900 p-6 shadow-2xl">
            {loadingTracking || !trackingDetail ? (
              <div className="py-10 text-center text-sm text-slate-400">Loading product tracker...</div>
            ) : (
              <>
                <div className="mb-4 flex items-start justify-between border-b border-slate-800 pb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h3 className="text-base font-bold text-white">{trackingDetail.name}</h3>
                      <span className="rounded-md bg-slate-800 px-2 py-0.5 font-mono text-[11px] text-blue-300">
                        {trackingDetail.sku}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-400">
                      {trackingDetail.category} • {trackingDetail.warehouse_location} • Supplier:{" "}
                      {trackingDetail.supplier_name} ({trackingDetail.supplier_reliability_score}% reliability)
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setTrackingDetail(null)}
                    className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  <div className="rounded-xl border border-slate-800 bg-navy-950/70 p-3 text-xs">
                    <div className="text-slate-400">Live Stock</div>
                    <div className="mt-1 text-base font-bold text-white">
                      {trackingDetail.current_stock} {trackingDetail.unit}s
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-navy-950/70 p-3 text-xs">
                    <div className="text-slate-400">30d Units Sold</div>
                    <div className="mt-1 text-base font-bold text-blue-300">
                      {trackingDetail.total_units_sold_30d} ({trackingDetail.avg_daily_units_30d}/d)
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-navy-950/70 p-3 text-xs">
                    <div className="text-slate-400">30d Gross Profit</div>
                    <div className="mt-1 text-base font-bold text-emerald-300">
                      ₹{trackingDetail.total_profit_30d.toLocaleString()}
                    </div>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-navy-950/70 p-3 text-xs">
                    <div className="text-slate-400">Est. Cover</div>
                    <div className="mt-1 flex items-center gap-1 text-base font-bold text-amber-300">
                      <Truck className="h-4 w-4" />
                      {trackingDetail.estimated_days_of_cover !== null
                        ? `${trackingDetail.estimated_days_of_cover}d`
                        : "N/A"}
                    </div>
                  </div>
                </div>

                {/* 14-day Sales Chart */}
                <div className="mt-5 rounded-xl border border-slate-800 bg-navy-950/60 p-4">
                  <div className="mb-2 text-xs font-semibold text-slate-300">
                    Last 14 Days Sales Velocity ({trackingDetail.unit}s)
                  </div>
                  <div className="h-44">
                    <Bar
                      data={{
                        labels: trackingDetail.daily_sales_series.map((d) => d.date.slice(5)),
                        datasets: [
                          {
                            label: "Units Sold",
                            data: trackingDetail.daily_sales_series.map((d) => d.units),
                            backgroundColor: "#3b82f6",
                            borderRadius: 4,
                          },
                        ],
                      }}
                      options={{
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: { legend: { display: false } },
                        scales: {
                          x: { ticks: { color: "#94a3b8", font: { size: 10 } }, grid: { display: false } },
                          y: { ticks: { color: "#94a3b8", precision: 0 }, grid: { color: "rgba(51,65,85,0.3)" } },
                        },
                      }}
                    />
                  </div>
                </div>

                {/* Recent Invoices */}
                <div className="mt-5">
                  <div className="mb-2 text-xs font-semibold text-slate-300">
                    Recent Stock Movements &amp; Invoices
                  </div>
                  {trackingDetail.recent_sales.length === 0 ? (
                    <div className="rounded-xl border border-slate-800 bg-navy-950/60 px-4 py-4 text-center text-xs text-slate-500">
                      No recorded sales invoices for this product yet. Use &ldquo;Record Sale&rdquo; to track orders.
                    </div>
                  ) : (
                    <div className="overflow-x-auto rounded-xl border border-slate-800">
                      <table className="w-full text-left text-xs">
                        <thead>
                          <tr className="border-b border-slate-800 bg-navy-950 text-slate-400">
                            <th className="px-3 py-2">Invoice</th>
                            <th className="px-3 py-2">Date</th>
                            <th className="px-3 py-2">Buyer</th>
                            <th className="px-3 py-2">Qty</th>
                            <th className="px-3 py-2">Total</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-800/70">
                          {trackingDetail.recent_sales.map((s) => (
                            <tr key={s.invoice_number}>
                              <td className="px-3 py-2 font-mono text-blue-300">{s.invoice_number}</td>
                              <td className="px-3 py-2 text-slate-300">{s.sale_date}</td>
                              <td className="px-3 py-2 text-white">{s.customer_name}</td>
                              <td className="px-3 py-2 text-slate-200">{s.quantity}</td>
                              <td className="px-3 py-2 text-emerald-300">₹{s.line_total.toLocaleString()}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
