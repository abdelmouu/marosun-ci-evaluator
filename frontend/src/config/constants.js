/**
 * MaroSun C&I Evaluator - Frontend Global Constants
 * Centralized repository for engineering baselines and Moroccan regulatory tariffs.
 */

// Standard Peak Sun Hours (PSH) baseline for Morocco (fallback)
export const DEFAULT_PSH = 1820;

// Standard Performance Ratio (PR) baseline for PV systems
export const DEFAULT_PR = 0.78;

// ANRE Self-consumption tariff (MAD/kWh)
export const TARIFF_SELF_CONSUMPTION = 1.10;

// ANRE Average injection credit (MAD/kWh)
export const TARIFF_INJECTION = 0.195;

// Law 82-21 maximum grid injection surplus cap (20% of annual production)
export const LAW_82_21_SURPLUS_CAP = 0.20;

// ONEE / IEA Moroccan grid emission factor (kg CO2 per kWh utilized)
export const MOROCCAN_GRID_CO2_FACTOR = 0.604;

// IEC 61215 simplified NOCT thermal parameters (mirrors backend solar_engine.py)
export const NOCT_DEFAULT = 45.0;
export const THERMAL_GAMMA = -0.004;

// API resilience timings (accommodates Hugging Face cold starts + backend 8s NASA timeout)
export const API_TIMEOUT_MS = 20000;
export const SLIDER_DEBOUNCE_MS = 250;

// Verified local monthly climatology for the 6 Moroccan industrial hubs (NASA POWER / PVGIS)
// Monthly order: [Jan, Feb, Mar, Apr, May, Jun, Jul, Aug, Sep, Oct, Nov, Dec]
export const HUB_CLIMATOLOGY = {
  casablanca: {
    ghi: [3.09, 3.98, 5.10, 6.18, 6.96, 7.51, 7.41, 6.79, 5.66, 4.29, 3.24, 2.83],
    dni: [4.94, 5.33, 5.69, 6.07, 6.46, 7.20, 6.61, 6.38, 5.94, 5.11, 4.79, 4.77],
    t2m: [12.94, 13.44, 15.23, 16.80, 19.31, 22.06, 23.77, 24.61, 22.98, 20.95, 16.76, 14.21],
  },
  rabat: {
    ghi: [2.98, 3.85, 4.98, 6.02, 6.82, 7.36, 7.28, 6.65, 5.52, 4.18, 3.12, 2.74],
    dni: [4.75, 5.12, 5.50, 5.88, 6.30, 7.00, 6.50, 6.22, 5.75, 4.95, 4.62, 4.58],
    t2m: [12.40, 13.00, 14.80, 16.40, 18.90, 21.60, 23.30, 24.10, 22.50, 20.30, 16.20, 13.60],
  },
  tangier: {
    ghi: [2.62, 3.45, 4.65, 5.75, 6.68, 7.32, 7.35, 6.60, 5.38, 3.92, 2.85, 2.38],
    dni: [4.10, 4.55, 5.05, 5.55, 6.15, 6.95, 6.85, 6.35, 5.55, 4.55, 4.15, 3.95],
    t2m: [12.10, 12.60, 14.20, 15.80, 18.40, 21.50, 23.80, 24.30, 22.40, 19.60, 15.60, 13.20],
  },
  agadir: {
    ghi: [3.65, 4.52, 5.62, 6.55, 7.12, 7.42, 7.25, 6.72, 5.88, 4.82, 3.92, 3.48],
    dni: [5.60, 5.85, 6.15, 6.45, 6.65, 6.95, 6.55, 6.30, 6.05, 5.55, 5.40, 5.35],
    t2m: [14.50, 15.20, 16.80, 18.10, 19.80, 21.90, 23.60, 24.20, 23.10, 21.40, 18.40, 15.80],
  },
  marrakech: {
    ghi: [3.45, 4.35, 5.48, 6.45, 7.18, 7.68, 7.55, 6.92, 5.82, 4.65, 3.68, 3.18],
    dni: [5.55, 5.80, 6.10, 6.40, 6.75, 7.35, 6.95, 6.60, 6.15, 5.50, 5.25, 5.15],
    t2m: [11.80, 13.40, 16.20, 18.40, 21.90, 25.80, 29.20, 29.10, 25.40, 21.60, 16.50, 13.00],
  },
  fes: {
    ghi: [2.95, 3.88, 5.08, 6.15, 7.05, 7.72, 7.70, 6.95, 5.68, 4.32, 3.22, 2.72],
    dni: [4.85, 5.20, 5.65, 6.05, 6.60, 7.45, 7.30, 6.80, 5.95, 5.05, 4.70, 4.60],
    t2m: [9.80, 11.20, 13.80, 16.10, 19.60, 24.00, 27.60, 27.50, 23.60, 19.20, 14.00, 10.80],
  },
};

export const DEFAULT_MOROCCO_CLIMATOLOGY = {
  ghi: [3.20, 4.10, 5.30, 6.20, 7.00, 7.55, 7.45, 6.80, 5.70, 4.40, 3.40, 2.90],
  dni: [5.00, 5.35, 5.75, 6.10, 6.50, 7.15, 6.75, 6.45, 5.95, 5.15, 4.85, 4.80],
  t2m: [12.00, 13.50, 15.00, 17.50, 20.00, 23.50, 26.00, 26.50, 24.00, 21.00, 16.50, 13.00],
};

