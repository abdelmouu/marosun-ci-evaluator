import asyncio
import logging
import time
from typing import Dict, List, Optional, Tuple

from fastapi import FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
import httpx
from pydantic import BaseModel, Field

from app.constants import (
    DEFAULT_MOROCCO_CLIMATOLOGY,
    MOROCCAN_HUB_CLIMATOLOGY,
    MOROCCAN_INDUSTRIAL_CITIES,
)
from app.solar_engine import calculate_solar_metrics

logger = logging.getLogger("marosun.api")

NASA_CLIMATOLOGY_URL = "https://power.larc.nasa.gov/api/temporal/climatology/point"
NASA_MONTH_KEYS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
NASA_HTTP_TIMEOUT = httpx.Timeout(8.0, connect=4.0)

# Standard non-leap 365-day reference calendar for invariant annual climatology totals
CLIMATOLOGY_REFERENCE_YEAR = 2025
STANDARD_MONTH_DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)

LIVE_CACHE_TTL_SECONDS = 86400.0
SIMULATED_CACHE_TTL_SECONDS = 300.0

# In-memory per-location climatology cache:
# key -> {"ghi": List[float], "dni": List[float], "t2m": List[float], "data_source": str, "fetched_at": float}
_climatology_cache: Dict[str, Dict[str, object]] = {}
_cache_locks: Dict[str, asyncio.Lock] = {}

_CANONICAL_HUB_MAP = {name.lower(): name for name in MOROCCAN_HUB_CLIMATOLOGY}

app = FastAPI(title="MaroSun C&I Evaluator API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Climatology-Cache", "X-Data-Source"],
)


class SolarDataRequest(BaseModel):
    city: str = Field(..., example="Casablanca")
    lat: float = Field(..., ge=-90, le=90, example=33.57)
    lon: float = Field(..., ge=-180, le=180, example=-7.59)
    system_size_kwp: float = Field(100.0, gt=0, description="Target C&I plant capacity in kWp")
    self_consumption_ratio: float = Field(0.75, ge=0.60, le=0.95, description="Expected operational alpha factor")
    use_dynamic_pr: bool = Field(False, description="Enable NOCT dynamic thermal modeling")


class MetadataModel(BaseModel):
    city: str
    latitude: float
    longitude: float


class SummaryModel(BaseModel):
    system_size_kwp: float
    self_consumption_ratio_alpha: float
    annual_psh_hours: float
    total_generated_kwh: float
    effectively_utilized_kwh: float


class SplitsModel(BaseModel):
    self_consumed_kwh: float
    surplus_generated_kwh: float
    surplus_allowed_grid_kwh: float
    surplus_lost_curtailed_kwh: float


class FinancialsModel(BaseModel):
    self_consumption_savings_mad: float
    surplus_injection_revenue_mad: float
    total_annual_benefit_mad: float


class EnvironmentalModel(BaseModel):
    avoided_co2_tons_per_year: float


class ThermalModelModel(BaseModel):
    pr_used_avg: float
    avg_cell_temp_c: float


class MetricsModel(BaseModel):
    summary: SummaryModel
    splits: SplitsModel
    financials: FinancialsModel
    environmental: EnvironmentalModel
    thermal_model: Optional[ThermalModelModel] = None


class RawDataModel(BaseModel):
    unit: str
    ghi_daily: Dict[str, float]
    dni_daily: Dict[str, float]
    t2m_daily: Dict[str, float]
    pr_daily: Dict[str, float]


class SolarDataResponse(BaseModel):
    metadata: MetadataModel
    data_source: str
    metrics: MetricsModel
    raw_data_hourly_or_daily: RawDataModel


def _resolve_hub_name(city: str, lat: float, lon: float) -> Optional[str]:
    normalized = city.strip().lower()
    canonical = _CANONICAL_HUB_MAP.get(normalized)
    if canonical:
        hub_coords = MOROCCAN_INDUSTRIAL_CITIES.get(canonical)
        if not hub_coords or (
            abs(lat - hub_coords["latitude"]) <= 0.25
            and abs(lon - hub_coords["longitude"]) <= 0.25
        ):
            return canonical
    return None


def _build_cache_key(city: str, lat: float, lon: float) -> str:
    hub_name = _resolve_hub_name(city, lat, lon)
    if hub_name:
        return f"hub:{hub_name.lower()}"
    return f"coord:{lat:.2f}:{lon:.2f}"


def _get_local_climatology(city: str, lat: float, lon: float) -> Dict[str, List[float]]:
    hub_name = _resolve_hub_name(city, lat, lon)
    if hub_name and hub_name in MOROCCAN_HUB_CLIMATOLOGY:
        return MOROCCAN_HUB_CLIMATOLOGY[hub_name]
    normalized = city.strip().lower()
    canonical = _CANONICAL_HUB_MAP.get(normalized)
    if canonical:
        return MOROCCAN_HUB_CLIMATOLOGY[canonical]
    return DEFAULT_MOROCCO_CLIMATOLOGY


def _is_cache_entry_valid(entry: Dict[str, object]) -> bool:
    ttl = LIVE_CACHE_TTL_SECONDS if entry.get("data_source") == "live" else SIMULATED_CACHE_TTL_SECONDS
    return (time.monotonic() - float(entry.get("fetched_at", 0.0))) < ttl


def _extract_monthly_series(
    parameter_block: Dict[str, Dict[str, float]],
    key: str,
    min_valid: float,
) -> Optional[List[float]]:
    monthly_map = parameter_block.get(key)
    if not isinstance(monthly_map, dict):
        return None
    values: List[float] = []
    for month_key in NASA_MONTH_KEYS:
        val = monthly_map.get(month_key)
        if val is None or not isinstance(val, (int, float)) or val < min_valid:
            return None
        values.append(round(float(val), 4))
    return values


async def fetch_nasa_monthly_climatology(lat: float, lon: float) -> Optional[Dict[str, List[float]]]:
    query_params = {
        "parameters": "ALLSKY_SFC_SW_DWN,ALLSKY_SFC_SW_DNI,T2M",
        "community": "RE",
        "longitude": lon,
        "latitude": lat,
        "format": "JSON",
    }
    try:
        async with httpx.AsyncClient(timeout=NASA_HTTP_TIMEOUT) as client:
            response = await client.get(NASA_CLIMATOLOGY_URL, params=query_params)
            response.raise_for_status()
            payload = response.json()
    except (httpx.RequestError, httpx.HTTPStatusError, ValueError) as exc:
        logger.warning(
            "NASA POWER climatology request failed (lat=%.4f, lon=%.4f): %s (%s)",
            lat,
            lon,
            type(exc).__name__,
            exc,
        )
        return None

    parameter_block = payload.get("properties", {}).get("parameter", {})
    if not isinstance(parameter_block, dict):
        return None

    monthly_ghi = _extract_monthly_series(parameter_block, "ALLSKY_SFC_SW_DWN", min_valid=0.0)
    monthly_t2m = _extract_monthly_series(parameter_block, "T2M", min_valid=-50.0)
    if not monthly_ghi or not monthly_t2m:
        logger.warning("NASA POWER climatology returned incomplete GHI/T2M series (lat=%.4f, lon=%.4f)", lat, lon)
        return None

    monthly_dni = _extract_monthly_series(parameter_block, "ALLSKY_SFC_SW_DNI", min_valid=0.0)
    if not monthly_dni:
        monthly_dni = [round(v * 0.8, 4) for v in monthly_ghi]

    return {
        "ghi": monthly_ghi,
        "dni": monthly_dni,
        "t2m": monthly_t2m,
    }


async def get_cached_climatology(city: str, lat: float, lon: float) -> Tuple[Dict[str, object], bool]:
    cache_key = _build_cache_key(city, lat, lon)
    cached = _climatology_cache.get(cache_key)
    if cached and _is_cache_entry_valid(cached):
        return cached, True

    lock = _cache_locks.setdefault(cache_key, asyncio.Lock())
    async with lock:
        cached = _climatology_cache.get(cache_key)
        if cached and _is_cache_entry_valid(cached):
            return cached, True

        nasa_climatology = await fetch_nasa_monthly_climatology(lat, lon)
        if nasa_climatology is not None:
            entry: Dict[str, object] = {
                "ghi": nasa_climatology["ghi"],
                "dni": nasa_climatology["dni"],
                "t2m": nasa_climatology["t2m"],
                "data_source": "live",
                "fetched_at": time.monotonic(),
            }
        else:
            fallback = _get_local_climatology(city, lat, lon)
            entry = {
                "ghi": list(fallback["ghi"]),
                "dni": list(fallback["dni"]),
                "t2m": list(fallback["t2m"]),
                "data_source": "simulated",
                "fetched_at": time.monotonic(),
            }

        _climatology_cache[cache_key] = entry
        return entry, False


def _expand_monthly_to_daily(
    monthly_ghi: List[float],
    monthly_dni: List[float],
    monthly_t2m: List[float],
    year: int = CLIMATOLOGY_REFERENCE_YEAR,
) -> Tuple[Dict[str, float], Dict[str, float], Dict[str, float]]:
    ghi_daily: Dict[str, float] = {}
    dni_daily: Dict[str, float] = {}
    t2m_daily: Dict[str, float] = {}

    for month, days_in_month in enumerate(STANDARD_MONTH_DAYS, start=1):
        ghi_val = monthly_ghi[month - 1]
        dni_val = monthly_dni[month - 1]
        t2m_val = monthly_t2m[month - 1]
        for day in range(1, days_in_month + 1):
            date_str = f"{year}{month:02d}{day:02d}"
            ghi_daily[date_str] = ghi_val
            dni_daily[date_str] = dni_val
            t2m_daily[date_str] = t2m_val

    return ghi_daily, dni_daily, t2m_daily


def clear_climatology_cache() -> None:
    """Clear in-memory climatology cache (useful for testing)."""
    _climatology_cache.clear()
    _cache_locks.clear()


@app.get("/health", status_code=status.HTTP_200_OK)
async def health_check():
    return {
        "status": "healthy",
        "service": "marosun-backend",
        "cached_locations": len(_climatology_cache),
    }


@app.post("/api/solar-data", status_code=status.HTTP_200_OK, response_model=SolarDataResponse)
async def get_solar_data(payload: SolarDataRequest, response: Response):
    climatology, cache_hit = await get_cached_climatology(payload.city, payload.lat, payload.lon)
    data_source = str(climatology["data_source"])

    response.headers["X-Climatology-Cache"] = "HIT" if cache_hit else "MISS"
    response.headers["X-Data-Source"] = data_source

    ghi_daily, dni_daily, t2m_daily = _expand_monthly_to_daily(
        monthly_ghi=climatology["ghi"],
        monthly_dni=climatology["dni"],
        monthly_t2m=climatology["t2m"],
        year=CLIMATOLOGY_REFERENCE_YEAR,
    )

    try:
        calculated_results = calculate_solar_metrics(
            ghi_daily=ghi_daily,
            t2m_daily=t2m_daily,
            p_kwp=payload.system_size_kwp,
            alpha_self=payload.self_consumption_ratio,
            use_dynamic_pr=payload.use_dynamic_pr,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    pr_daily = calculated_results.pop("pr_daily", {})

    return {
        "metadata": {
            "city": payload.city,
            "latitude": payload.lat,
            "longitude": payload.lon,
        },
        "data_source": data_source,
        "metrics": calculated_results,
        "raw_data_hourly_or_daily": {
            "unit": "kWh/m²/day",
            "ghi_daily": ghi_daily,
            "dni_daily": dni_daily,
            "t2m_daily": t2m_daily,
            "pr_daily": pr_daily,
        },
    }
