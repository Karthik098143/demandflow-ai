from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Tuple
import numpy as np
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.business import DemandForecast, Product, Sale, SaleItem

try:
    import xgboost as xgb
    HAS_XGB_CORE = True
except Exception:
    HAS_XGB_CORE = False

try:
    from sklearn.ensemble import GradientBoostingRegressor
    HAS_SKLEARN = True
except Exception:
    HAS_SKLEARN = False


MIN_HISTORY_DAYS = 14
WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


class XGBoostCoreForecaster:
    """Direct xgboost.train wrapper avoiding sklearn DLL dependencies when blocked."""

    def __init__(self, num_boost_round: int = 90) -> None:
        self.num_boost_round = num_boost_round
        self.booster = None

    def fit(self, X: np.ndarray, y: np.ndarray) -> "XGBoostCoreForecaster":
        dtrain = xgb.DMatrix(X, label=y)
        params = {
            "objective": "reg:squarederror",
            "max_depth": 3,
            "learning_rate": 0.08,
            "subsample": 0.9,
            "seed": 42,
        }
        self.booster = xgb.train(params, dtrain, num_boost_round=self.num_boost_round)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        dtest = xgb.DMatrix(X)
        return self.booster.predict(dtest)


class NumpyRidgeForecaster:
    """Pure-NumPy L2-regularized linear forecaster fallback when compiled tree DLLs are unavailable."""

    def __init__(self, alpha: float = 1.0) -> None:
        self.alpha = alpha
        self.weights: np.ndarray | None = None

    def fit(self, X: np.ndarray, y: np.ndarray) -> "NumpyRidgeForecaster":
        Xb = np.hstack([np.ones((X.shape[0], 1)), X])
        reg = np.eye(Xb.shape[1]) * self.alpha
        reg[0, 0] = 0.0
        self.weights = np.linalg.solve(Xb.T @ Xb + reg, Xb.T @ y)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        Xb = np.hstack([np.ones((X.shape[0], 1)), X])
        return Xb @ self.weights


def _build_regressor():
    """Return XGBoost (native or sklearn wrapper), GradientBoostingRegressor, or NumpyRidgeForecaster."""
    if HAS_XGB_CORE:
        try:
            model = xgb.XGBRegressor(
                n_estimators=90,
                max_depth=3,
                learning_rate=0.08,
                subsample=0.9,
                random_state=42,
                objective="reg:squarederror",
            )
            return model, "XGBoostRegressor"
        except Exception:
            return XGBoostCoreForecaster(num_boost_round=90), "XGBoostRegressor"
    if HAS_SKLEARN:
        return (
            GradientBoostingRegressor(
                n_estimators=90,
                max_depth=3,
                learning_rate=0.08,
                random_state=42,
            ),
            "GradientBoostingRegressor",
        )
    return NumpyRidgeForecaster(alpha=1.5), "NumpyRidgeRegressor"


def _fetch_daily_sales_series(db: Session, product_id: int) -> Tuple[List[date], List[float]]:
    """Query daily aggregated wholesale units sold for a product and fill zero-sale dates."""
    rows = (
        db.query(
            Sale.sale_date.label("sale_date"),
            func.sum(SaleItem.quantity).label("qty"),
        )
        .join(SaleItem, SaleItem.sale_id == Sale.id)
        .filter(SaleItem.product_id == product_id)
        .group_by(Sale.sale_date)
        .order_by(Sale.sale_date.asc())
        .all()
    )
    if not rows:
        return [], []

    qty_by_date: Dict[date, float] = {r.sale_date: float(r.qty) for r in rows}
    start_d = min(qty_by_date.keys())
    end_d = max(qty_by_date.keys())
    span_days = (end_d - start_d).days + 1

    dates: List[date] = []
    quantities: List[float] = []
    for offset in range(span_days):
        cur = start_d + timedelta(days=offset)
        dates.append(cur)
        quantities.append(qty_by_date.get(cur, 0.0))
    return dates, quantities


def _make_feature_row(history: List[float], target_date: date, day_idx: int) -> List[float]:
    lag_1 = history[-1] if len(history) >= 1 else 0.0
    lag_7 = history[-7] if len(history) >= 7 else float(np.mean(history))
    rolling_7 = float(np.mean(history[-7:])) if history else 0.0
    rolling_14 = float(np.mean(history[-14:])) if history else 0.0
    dow = float(target_date.weekday())
    is_weekend = 1.0 if target_date.weekday() >= 5 else 0.0
    month = float(target_date.month)
    return [float(day_idx), dow, is_weekend, month, lag_1, lag_7, rolling_7, rolling_14]


def generate_product_forecast(
    db: Session,
    product_id: int,
    horizon_days: int = 30,
    persist: bool = True,
    workspace_id: int | None = None,
) -> Dict[str, Any]:
    """Train ML forecaster on real historical sales and predict demand, honoring data-sufficiency gates for 3/6/12-month horizons."""
    requested_horizon = max(1, min(int(horizon_days), 365))
    query = db.query(Product).filter(Product.id == product_id)
    if workspace_id is not None:
        query = query.filter(Product.workspace_id == workspace_id)
    product = query.first()
    if not product:
        return {"found": False, "error": f"Product ID {product_id} not found."}

    dates, quantities = _fetch_daily_sales_series(db, product_id)
    non_zero_days = sum(1 for q in quantities if q > 0)

    if not dates or len(dates) < MIN_HISTORY_DAYS or non_zero_days < 7:
        return {
            "found": True,
            "product_id": product.id,
            "product_name": product.name,
            "sku": product.sku,
            "unit": product.unit,
            "horizon_days": requested_horizon,
            "requested_horizon_days": requested_horizon,
            "sufficient_data": False,
            "sufficient_for_requested_horizon": False,
            "horizon_limitation": f"Minimum {MIN_HISTORY_DAYS} days of history required.",
            "history_days": len(dates),
            "model_name": "InsufficientHistory",
            "trend_direction": "unknown",
            "trend_change_pct": 0.0,
            "total_predicted_demand": 0.0,
            "avg_daily_predicted": 0.0,
            "recent_avg_daily_actual": round(float(np.mean(quantities)), 2) if quantities else 0.0,
            "mae": None,
            "message": (
                f"Insufficient historical sales data for {product.name} "
                f"({len(dates)} total days, {non_zero_days} active sale days; minimum {MIN_HISTORY_DAYS} days required)."
            ),
            "forecast_series": [],
            "actual_vs_predicted": [],
        }

    # Gate 6-month (180d) and 12-month (365d) horizons by available historical depth
    horizon_limitation = None
    sufficient_for_requested = True
    if requested_horizon > 180 and len(dates) < 300:
        sufficient_for_requested = False
        horizon_days = 90
        horizon_limitation = (
            f"Current historical sales span {len(dates)} days ({dates[0].isoformat()} to {dates[-1].isoformat()}), "
            f"which supports up to a 3-month (90-day) ML forecast reliably. A {requested_horizon}-day (12-month) forecast "
            f"requires >= 300 days of multi-season history; showing the validated 90-day forecast instead."
        )
    elif requested_horizon > 90 and len(dates) < 180:
        sufficient_for_requested = False
        horizon_days = 90
        horizon_limitation = (
            f"Current historical sales span {len(dates)} days ({dates[0].isoformat()} to {dates[-1].isoformat()}), "
            f"which supports up to a 3-month (90-day) ML forecast reliably. A {requested_horizon}-day (6-month) forecast "
            f"requires >= 180 days of history; showing the validated 90-day forecast instead."
        )
    else:
        horizon_days = requested_horizon

    X, y = [], []
    start_idx = 7
    for i in range(start_idx, len(quantities)):
        X.append(_make_feature_row(quantities[:i], dates[i], i))
        y.append(quantities[i])

    X_arr = np.array(X, dtype=float)
    y_arr = np.array(y, dtype=float)

    model, model_name = _build_regressor()
    model.fit(X_arr, y_arr)

    in_sample_preds = np.clip(model.predict(X_arr), 0.0, None)
    residuals = y_arr - in_sample_preds
    mae = float(np.mean(np.abs(residuals)))
    std_err = float(np.std(residuals)) if len(residuals) > 2 else max(mae, 1.0)
    margin_base = max(1.645 * std_err, 1.5)

    backtest_count = min(14, len(y_arr))
    actual_vs_predicted = []
    for idx in range(len(y_arr) - backtest_count, len(y_arr)):
        orig_idx = idx + start_idx
        actual_vs_predicted.append({
            "date": dates[orig_idx].isoformat(),
            "actual_quantity": round(float(y_arr[idx]), 2),
            "predicted_quantity": round(float(in_sample_preds[idx]), 2),
        })

    rolling_history = list(quantities)
    last_date = dates[-1]
    forecast_series = []

    for step in range(1, horizon_days + 1):
        next_date = last_date + timedelta(days=step)
        day_idx = len(quantities) + step - 1
        feat = np.array([_make_feature_row(rolling_history, next_date, day_idx)], dtype=float)
        pred = max(0.0, float(model.predict(feat)[0]))
        uncertainty = margin_base * (1.0 + 0.015 * step)
        lower = max(0.0, pred - uncertainty)
        upper = pred + uncertainty
        rolling_history.append(pred)
        forecast_series.append({
            "date": next_date.isoformat(),
            "predicted_quantity": round(pred, 2),
            "confidence_lower": round(lower, 2),
            "confidence_upper": round(upper, 2),
        })

    total_predicted = round(sum(p["predicted_quantity"] for p in forecast_series), 2)
    avg_daily_pred = round(total_predicted / horizon_days, 2)

    recent_window = quantities[-14:]
    prior_window = quantities[-28:-14] if len(quantities) >= 28 else quantities[: max(1, len(quantities) - 14)]
    recent_avg = float(np.mean(recent_window))
    prior_avg = float(np.mean(prior_window)) if prior_window else recent_avg

    trend_change_pct = (
        round(((avg_daily_pred - recent_avg) / max(recent_avg, 0.1)) * 100.0, 1)
        if prior_avg > 0
        else 0.0
    )
    hist_growth_pct = ((recent_avg - prior_avg) / max(prior_avg, 0.1)) * 100.0 if prior_avg > 0 else 0.0
    combined_signal = (hist_growth_pct * 0.6) + (trend_change_pct * 0.4)

    if combined_signal >= 5.0:
        trend_direction = "increasing"
    elif combined_signal <= -5.0:
        trend_direction = "declining"
    else:
        trend_direction = "stable"

    if persist:
        db.query(DemandForecast).filter(
            DemandForecast.product_id == product_id,
            DemandForecast.horizon_days == horizon_days,
        ).delete()
        now = datetime.now(timezone.utc)
        for pt in forecast_series:
            db.add(
                DemandForecast(
                    product_id=product_id,
                    forecast_date=date.fromisoformat(pt["date"]),
                    horizon_days=horizon_days,
                    predicted_quantity=pt["predicted_quantity"],
                    confidence_lower=pt["confidence_lower"],
                    confidence_upper=pt["confidence_upper"],
                    model_name=model_name,
                    trend_direction=trend_direction,
                    generated_at=now,
                )
            )
        db.commit()

    dow_buckets: Dict[str, List[float]] = defaultdict(list)
    for d, q in zip(dates, quantities):
        dow_buckets[WEEKDAY_NAMES[d.weekday()]].append(q)
    dow_means = {day: round(float(np.mean(vals)), 2) for day, vals in dow_buckets.items()}
    peak_day = max(dow_means.items(), key=lambda kv: kv[1])[0] if dow_means else "N/A"
    low_day = min(dow_means.items(), key=lambda kv: kv[1])[0] if dow_means else "N/A"

    avg_ci_margin = round(
        float(np.mean([(p["confidence_upper"] - p["confidence_lower"]) / 2.0 for p in forecast_series])), 2
    ) if forecast_series else 0.0

    return {
        "found": True,
        "product_id": product.id,
        "product_name": product.name,
        "sku": product.sku,
        "unit": product.unit,
        "horizon_days": horizon_days,
        "requested_horizon_days": requested_horizon,
        "sufficient_data": True,
        "sufficient_for_requested_horizon": sufficient_for_requested,
        "horizon_limitation": horizon_limitation,
        "history_days": len(dates),
        "history_start_date": dates[0].isoformat(),
        "history_end_date": dates[-1].isoformat(),
        "model_name": model_name,
        "trend_direction": trend_direction,
        "trend_change_pct": round(combined_signal, 1),
        "total_predicted_demand": total_predicted,
        "avg_daily_predicted": avg_daily_pred,
        "recent_avg_daily_actual": round(recent_avg, 2),
        "prior_avg_daily_actual": round(prior_avg, 2),
        "mae": round(mae, 2),
        "avg_confidence_margin": avg_ci_margin,
        "peak_weekday": peak_day,
        "lowest_weekday": low_day,
        "weekday_averages": dow_means,
        "forecast_series": forecast_series,
        "actual_vs_predicted": actual_vs_predicted,
    }
