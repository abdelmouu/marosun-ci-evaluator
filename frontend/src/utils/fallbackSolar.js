import {
  DEFAULT_MOROCCO_CLIMATOLOGY,
  DEFAULT_PR,
  HUB_CLIMATOLOGY,
  LAW_82_21_SURPLUS_CAP,
  MOROCCAN_GRID_CO2_FACTOR,
  NOCT_DEFAULT,
  TARIFF_INJECTION,
  TARIFF_SELF_CONSUMPTION,
  THERMAL_GAMMA,
} from '../config/constants.js';

function roundTo(val, decimals) {
  const factor = 10 ** decimals;
  return Math.round(val * factor) / factor;
}

function calculateDynamicPr(ghi, t2m) {
  if (ghi <= 0) {
    return { pr: DEFAULT_PR, tCell: t2m };
  }
  const avgIrradianceWm2 = (ghi * 1000) / 10.0;
  const tCell = t2m + (NOCT_DEFAULT - 20) * (avgIrradianceWm2 / 800.0);
  const tempLossFactor = 1 + THERMAL_GAMMA * (tCell - 25);
  return { pr: DEFAULT_PR * tempLossFactor, tCell };
}

// Standard non-leap 365-day reference calendar (mirrors backend/app/main.py)
const CLIMATOLOGY_REFERENCE_YEAR = 2025;
const STANDARD_MONTH_DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];

/**
 * Computes a complete SolarDataResponse-compatible object locally when the
 * backend API is unreachable, mirroring backend/app/solar_engine.py so all KPIs,
 * Law 82-21 splits, NOCT thermal metrics, and monthly charts remain accurate.
 */
export function buildFallbackSolarData({
  city,
  pKwp,
  alphaSelf,
  useDynamicThermal = false,
}) {
  const cityName = city?.name || 'Casablanca';
  const lat = Number.isFinite(city?.lat) ? city.lat : 33.5731;
  const lon = Number.isFinite(city?.lon) ? city.lon : -7.5898;

  const safePKwp = Math.max(0, Number(pKwp) || 0);
  const clampedAlphaPct = Math.min(95, Math.max(60, Number(alphaSelf) || 75));
  const alphaRatio = clampedAlphaPct / 100;

  const climatology =
    HUB_CLIMATOLOGY[cityName.trim().toLowerCase()] || DEFAULT_MOROCCO_CLIMATOLOGY;

  const ghiDaily = {};
  const dniDaily = {};
  const t2mDaily = {};
  const prDaily = {};

  let annualPsh = 0;
  let totalGeneratedKwh = 0;
  let totalTCell = 0;
  let totalPr = 0;
  let validDays = 0;

  for (let monthIdx = 0; monthIdx < 12; monthIdx += 1) {
    const daysInMonth = STANDARD_MONTH_DAYS[monthIdx];
    const ghi = climatology.ghi[monthIdx];
    const dni = climatology.dni[monthIdx];
    const t2m = climatology.t2m[monthIdx];
    const monthStr = String(monthIdx + 1).padStart(2, '0');

    const { pr, tCell } = useDynamicThermal
      ? calculateDynamicPr(ghi, t2m)
      : { pr: DEFAULT_PR, tCell: t2m };

    for (let day = 1; day <= daysInMonth; day += 1) {
      const dateStr = `${CLIMATOLOGY_REFERENCE_YEAR}${monthStr}${String(day).padStart(2, '0')}`;
      ghiDaily[dateStr] = ghi;
      dniDaily[dateStr] = dni;
      t2mDaily[dateStr] = t2m;
      prDaily[dateStr] = pr;

      annualPsh += ghi;
      totalGeneratedKwh += safePKwp * ghi * pr;
      totalTCell += tCell;
      totalPr += pr;
      validDays += 1;
    }
  }

  const avgPr = validDays > 0 ? totalPr / validDays : DEFAULT_PR;
  const avgCellTemp = validDays > 0 ? totalTCell / validDays : 20.0;

  const selfConsumedKwh = alphaRatio * totalGeneratedKwh;
  const surplusGeneratedKwh = (1 - alphaRatio) * totalGeneratedKwh;
  const surplusCapLimit = LAW_82_21_SURPLUS_CAP * totalGeneratedKwh;
  const surplusAllowedGridKwh = Math.min(surplusGeneratedKwh, surplusCapLimit);
  const surplusLostCurtailedKwh = surplusGeneratedKwh - surplusAllowedGridKwh;
  const effectivelyUtilizedKwh = selfConsumedKwh + surplusAllowedGridKwh;

  const selfConsumptionSavingsMad = selfConsumedKwh * TARIFF_SELF_CONSUMPTION;
  const surplusInjectionRevenueMad = surplusAllowedGridKwh * TARIFF_INJECTION;
  const totalAnnualBenefitMad = selfConsumptionSavingsMad + surplusInjectionRevenueMad;

  const avoidedCo2Tons = (effectivelyUtilizedKwh * MOROCCAN_GRID_CO2_FACTOR) / 1000.0;

  const metrics = {
    summary: {
      system_size_kwp: safePKwp,
      self_consumption_ratio_alpha: alphaRatio,
      annual_psh_hours: roundTo(annualPsh, 2),
      total_generated_kwh: roundTo(totalGeneratedKwh, 2),
      effectively_utilized_kwh: roundTo(effectivelyUtilizedKwh, 2),
    },
    splits: {
      self_consumed_kwh: roundTo(selfConsumedKwh, 2),
      surplus_generated_kwh: roundTo(surplusGeneratedKwh, 2),
      surplus_allowed_grid_kwh: roundTo(surplusAllowedGridKwh, 2),
      surplus_lost_curtailed_kwh: roundTo(surplusLostCurtailedKwh, 2),
    },
    financials: {
      self_consumption_savings_mad: roundTo(selfConsumptionSavingsMad, 2),
      surplus_injection_revenue_mad: roundTo(surplusInjectionRevenueMad, 2),
      total_annual_benefit_mad: roundTo(totalAnnualBenefitMad, 2),
    },
    environmental: {
      avoided_co2_tons_per_year: roundTo(avoidedCo2Tons, 3),
    },
    thermal_model: useDynamicThermal
      ? {
          pr_used_avg: roundTo(avgPr, 3),
          avg_cell_temp_c: roundTo(avgCellTemp, 1),
        }
      : null,
  };

  return {
    metadata: {
      city: cityName,
      latitude: lat,
      longitude: lon,
    },
    data_source: 'simulated',
    metrics,
    raw_data_hourly_or_daily: {
      unit: 'kWh/m²/day',
      ghi_daily: ghiDaily,
      dni_daily: dniDaily,
      t2m_daily: t2mDaily,
      pr_daily: prDaily,
    },
  };
}
