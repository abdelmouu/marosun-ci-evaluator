"""
MaroSun C&I Evaluator - Global Constants
This module contains verified Moroccan solar regulatory tariffs, environmental 
factors, engineering baselines, and industrial geographic data.
"""

# =====================================================================
# 1. REGULATORY & TARIFF CONSTANTS (ANRE & Law 82-21)
# =====================================================================

# Self-consumption baseline tariff for Commercial & Industrial (C&I) clients
# Source: ANRE (Agence Nationale de Régulation de l'Électricité) updates on grid parity
ANRE_SELF_CONSUMPTION_TARIFF_MAD_KWH = 1.10

# Average net-metering injection credit for surplus fed back into the grid
# Source: ANRE reference tariffs for medium/high voltage injection
ANRE_INJECTION_CREDIT_AVG_MAD_KWH = 0.195
ANRE_INJECTION_CREDIT_PEAK_MAD_KWH = 0.21
ANRE_INJECTION_CREDIT_OFF_PEAK_MAD_KWH = 0.18

# Maximum allowable surplus energy that can be injected into the grid 
# Source: Law 82-21 (Loi n° 82-21 relative à l'autoproduction d'énergie électrique), Article 17
# Autoproducers can feed up to 20% of their annual production into the national grid.
LAW_82_21_SURPLUS_INJECTION_CAP = 0.20


# =====================================================================
# 2. TECHNICAL & ENVIRONMENTAL PERFORMANCE FACTORS
# =====================================================================

# Standard Performance Ratio (PR) baseline for commercial-scale grid-tied PV systems
# Accounts for inverter losses, temperature degradation, wiring, and soiling
PV_SYSTEM_DEFAULT_PR = 0.78

# Grid Emission Factor for Morocco (kg CO2 per kWh generated)
# Source: ONEE / International Energy Agency (IEA) Moroccan Grid Mix Report
# Used for calculating environmental offsets and carbon footprint reductions
MOROCCAN_GRID_CO2_FACTOR_KG_KWH = 0.604


# =====================================================================
# 3. GEOGRAPHIC INDUSTRIAL HUBS (Approximate Coordinates)
# =====================================================================

# Approximate latitude and longitude coordinates for major industrial zones
# Used as fallback coordinates for solar radiation data fetching (e.g., PVGIS API)
MOROCCAN_INDUSTRIAL_CITIES = {
    "Casablanca": {
        "latitude": 33.5731,
        "longitude": -7.5898,
        "description": "Ain Sebaa, Bouskoura, and Tit Mellil industrial zones"
    },
    "Rabat": {
        "latitude": 34.0209,
        "longitude": -6.8416,
        "description": "Rabat-Salé-Kénitra industrial axis / Atlantic Free Zone"
    },
    "Tangier": {
        "latitude": 35.7595,
        "longitude": -5.8340,
        "description": "Tangier Automotive City and Tanger Med Zones"
    },
    "Agadir": {
        "latitude": 30.4278,
        "longitude": -9.5981,
        "description": "Haliopolis and Anza industrial areas"
    },
    "Marrakech": {
        "latitude": 31.6295,
        "longitude": -7.9811,
        "description": "Sidi Ghanem industrial quarter"
    },
    "Fes": {
        "latitude": 34.0331,
        "longitude": -5.0003,
        "description": "Binsouda and Fes Shore industrial zones"
    }
}


# =====================================================================
# 4. VERIFIED LOCAL MONTHLY CLIMATOLOGY FALLBACK (NASA POWER / PVGIS)
# =====================================================================
# Monthly averages [Jan, Feb, Mar, Apr, May, Jun, Jul, Aug, Sep, Oct, Nov, Dec]
# - ghi: Global Horizontal Irradiance (kWh/m²/day)
# - dni: Direct Normal Irradiance (kWh/m²/day)
# - t2m: Ambient temperature at 2 meters (°C)

MOROCCAN_HUB_CLIMATOLOGY = {
    "Casablanca": {
        "ghi": [3.09, 3.98, 5.10, 6.18, 6.96, 7.51, 7.41, 6.79, 5.66, 4.29, 3.24, 2.83],
        "dni": [4.94, 5.33, 5.69, 6.07, 6.46, 7.20, 6.61, 6.38, 5.94, 5.11, 4.79, 4.77],
        "t2m": [12.94, 13.44, 15.23, 16.80, 19.31, 22.06, 23.77, 24.61, 22.98, 20.95, 16.76, 14.21],
    },
    "Rabat": {
        "ghi": [2.98, 3.85, 4.98, 6.02, 6.82, 7.36, 7.28, 6.65, 5.52, 4.18, 3.12, 2.74],
        "dni": [4.75, 5.12, 5.50, 5.88, 6.30, 7.00, 6.50, 6.22, 5.75, 4.95, 4.62, 4.58],
        "t2m": [12.40, 13.00, 14.80, 16.40, 18.90, 21.60, 23.30, 24.10, 22.50, 20.30, 16.20, 13.60],
    },
    "Tangier": {
        "ghi": [2.62, 3.45, 4.65, 5.75, 6.68, 7.32, 7.35, 6.60, 5.38, 3.92, 2.85, 2.38],
        "dni": [4.10, 4.55, 5.05, 5.55, 6.15, 6.95, 6.85, 6.35, 5.55, 4.55, 4.15, 3.95],
        "t2m": [12.10, 12.60, 14.20, 15.80, 18.40, 21.50, 23.80, 24.30, 22.40, 19.60, 15.60, 13.20],
    },
    "Agadir": {
        "ghi": [3.65, 4.52, 5.62, 6.55, 7.12, 7.42, 7.25, 6.72, 5.88, 4.82, 3.92, 3.48],
        "dni": [5.60, 5.85, 6.15, 6.45, 6.65, 6.95, 6.55, 6.30, 6.05, 5.55, 5.40, 5.35],
        "t2m": [14.50, 15.20, 16.80, 18.10, 19.80, 21.90, 23.60, 24.20, 23.10, 21.40, 18.40, 15.80],
    },
    "Marrakech": {
        "ghi": [3.45, 4.35, 5.48, 6.45, 7.18, 7.68, 7.55, 6.92, 5.82, 4.65, 3.68, 3.18],
        "dni": [5.55, 5.80, 6.10, 6.40, 6.75, 7.35, 6.95, 6.60, 6.15, 5.50, 5.25, 5.15],
        "t2m": [11.80, 13.40, 16.20, 18.40, 21.90, 25.80, 29.20, 29.10, 25.40, 21.60, 16.50, 13.00],
    },
    "Fes": {
        "ghi": [2.95, 3.88, 5.08, 6.15, 7.05, 7.72, 7.70, 6.95, 5.68, 4.32, 3.22, 2.72],
        "dni": [4.85, 5.20, 5.65, 6.05, 6.60, 7.45, 7.30, 6.80, 5.95, 5.05, 4.70, 4.60],
        "t2m": [9.80, 11.20, 13.80, 16.10, 19.60, 24.00, 27.60, 27.50, 23.60, 19.20, 14.00, 10.80],
    },
}

DEFAULT_MOROCCO_CLIMATOLOGY = {
    "ghi": [3.20, 4.10, 5.30, 6.20, 7.00, 7.55, 7.45, 6.80, 5.70, 4.40, 3.40, 2.90],
    "dni": [5.00, 5.35, 5.75, 6.10, 6.50, 7.15, 6.75, 6.45, 5.95, 5.15, 4.85, 4.80],
    "t2m": [12.00, 13.50, 15.00, 17.50, 20.00, 23.50, 26.00, 26.50, 24.00, 21.00, 16.50, 13.00],
}
