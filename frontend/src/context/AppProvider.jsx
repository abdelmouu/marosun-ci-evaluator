import { useState, useCallback, useMemo, useRef, useEffect } from 'react';
import { AppContext } from './AppContext';
import { useTranslation } from 'react-i18next';
import {
  API_TIMEOUT_MS,
  DEFAULT_PR,
  SLIDER_DEBOUNCE_MS,
  TARIFF_INJECTION,
  TARIFF_SELF_CONSUMPTION,
} from '../config/constants';
import { buildFallbackSolarData } from '../utils/fallbackSolar';

const INITIAL_CITY = { name: 'Casablanca', lat: 33.5731, lon: -7.5898 };
const INITIAL_PARAMS = {
  pKwp: 100,
  alphaSelf: 75,
  useDynamicThermal: false,
  showRegulatoryGauge: false,
  activeProfile: '',
};

function buildParamsKey(city, pKwp, alphaSelf, useDynamicThermal) {
  const lat = Number.isFinite(city?.lat) ? city.lat.toFixed(4) : '0.0000';
  const lon = Number.isFinite(city?.lon) ? city.lon.toFixed(4) : '0.0000';
  return `${lat}|${lon}|${Number(pKwp) || 0}|${Number(alphaSelf) || 0}|${Boolean(useDynamicThermal)}`;
}

export function AppProvider({ children }) {
  const { t, i18n } = useTranslation();
  const [appPhase, setAppPhase] = useState('onboarding');

  const [onboardingData, setOnboardingData] = useState({
    city: INITIAL_CITY,
    profile: '',
    monthlyBillMAD: 0,
    estimatedKwp: 100,
  });

  const [dashboardParams, setDashboardParams] = useState(INITIAL_PARAMS);

  const [apiData, setApiData] = useState(null);
  const [apiDataKey, setApiDataKey] = useState(null);
  const [apiError, setApiError] = useState(null);
  const [isRefetching, setIsRefetching] = useState(false);

  const cityRef = useRef(INITIAL_CITY);
  const paramsRef = useRef(INITIAL_PARAMS);
  const activeControllerRef = useRef(null);
  const latestRequestIdRef = useRef(0);
  const debounceTimerRef = useRef(null);

  useEffect(() => {
    return () => {
      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current);
      }
      if (activeControllerRef.current) {
        activeControllerRef.current.abort();
      }
    };
  }, []);

  const fetchSolarData = useCallback(
    async (
      city,
      pKwp,
      alphaSelf,
      useDynamicThermal = false,
      timeout = API_TIMEOUT_MS,
      { trackRefetch = false } = {}
    ) => {
      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current);
        debounceTimerRef.current = null;
      }

      if (activeControllerRef.current) {
        activeControllerRef.current.abort();
      }

      const requestId = latestRequestIdRef.current + 1;
      latestRequestIdRef.current = requestId;
      const requestKey = buildParamsKey(city, pKwp, alphaSelf, useDynamicThermal);

      const controller = new AbortController();
      activeControllerRef.current = controller;

      let didTimeout = false;
      const timeoutId = setTimeout(() => {
        didTimeout = true;
        controller.abort();
      }, timeout);

      if (trackRefetch) {
        setIsRefetching(true);
      }

      try {
        const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';
        const response = await fetch(`${API_BASE}/api/solar-data`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            city: city.name,
            lat: city.lat,
            lon: city.lon,
            system_size_kwp: pKwp,
            self_consumption_ratio: alphaSelf / 100,
            use_dynamic_pr: useDynamicThermal,
          }),
          signal: controller.signal,
        });

        clearTimeout(timeoutId);
        if (requestId !== latestRequestIdRef.current) return;

        if (!response.ok) {
          throw new Error(t('api_errors.server_fault', { status: response.status }));
        }

        const responseData = await response.json();
        if (requestId !== latestRequestIdRef.current) return;

        setApiData(responseData);
        setApiDataKey(requestKey);
        setApiError(null);
      } catch (err) {
        clearTimeout(timeoutId);

        // Ignore cancellations caused by a newer request superseding this one
        if (requestId !== latestRequestIdRef.current) return;
        if (err.name === 'AbortError' && !didTimeout) return;

        setApiError(
          didTimeout
            ? t('api_errors.timeout')
            : err.message || t('api_errors.communication')
        );
      } finally {
        if (activeControllerRef.current === controller) {
          activeControllerRef.current = null;
        }
        if (trackRefetch && requestId === latestRequestIdRef.current) {
          setIsRefetching(false);
        }
      }
    },
    [t]
  );

  const scheduleFetch = useCallback(
    (city, params, { debounce = false } = {}) => {
      if (debounceTimerRef.current) {
        clearTimeout(debounceTimerRef.current);
        debounceTimerRef.current = null;
      }

      // Skip invalid transient values while the user is typing in number boxes
      if (
        !Number.isFinite(params.pKwp) ||
        params.pKwp <= 0 ||
        !Number.isFinite(params.alphaSelf) ||
        params.alphaSelf < 60 ||
        params.alphaSelf > 95
      ) {
        if (!activeControllerRef.current) {
          setIsRefetching(false);
        }
        return;
      }

      const execute = () => {
        fetchSolarData(
          city,
          params.pKwp,
          params.alphaSelf,
          params.useDynamicThermal,
          API_TIMEOUT_MS,
          { trackRefetch: true }
        );
      };

      if (debounce) {
        setIsRefetching(true);
        debounceTimerRef.current = setTimeout(execute, SLIDER_DEBOUNCE_MS);
      } else {
        execute();
      }
    },
    [fetchSolarData]
  );

  const completeOnboarding = useCallback(
    (data) => {
      cityRef.current = data.city;
      setOnboardingData(data);
      setAppPhase('loading');
      setApiData(null);
      setApiDataKey(null);
      setApiError(null);

      const alphaMap = {
        factory_24_7: 88,
        office_8_18: 65,
        hotel_seasonal: 72,
        weekend_closed: 60,
      };
      const alphaSelfVal = alphaMap[data.profile] || 75;
      const pKwpVal = data.estimatedKwp > 0 ? data.estimatedKwp : 100;

      const initialParams = {
        pKwp: pKwpVal,
        alphaSelf: alphaSelfVal,
        useDynamicThermal: false,
        showRegulatoryGauge: false,
        activeProfile: data.profile,
      };
      paramsRef.current = initialParams;
      setDashboardParams(initialParams);

      fetchSolarData(data.city, pKwpVal, alphaSelfVal, false, API_TIMEOUT_MS);
    },
    [fetchSolarData]
  );

  const updateDashboardParams = useCallback(
    (newParams, { debounce = false } = {}) => {
      const updatedParams = { ...paramsRef.current, ...newParams };
      paramsRef.current = updatedParams;
      setDashboardParams(updatedParams);
      scheduleFetch(cityRef.current, updatedParams, { debounce });
    },
    [scheduleFetch]
  );

  const updateCity = useCallback(
    (newCity) => {
      cityRef.current = newCity;
      setOnboardingData((prev) => ({ ...prev, city: newCity }));
      scheduleFetch(newCity, paramsRef.current, { debounce: false });
    },
    [scheduleFetch]
  );

  const fallbackData = useMemo(
    () =>
      buildFallbackSolarData({
        city: onboardingData.city,
        pKwp: dashboardParams.pKwp,
        alphaSelf: dashboardParams.alphaSelf,
        useDynamicThermal: dashboardParams.useDynamicThermal,
      }),
    [
      onboardingData.city,
      dashboardParams.pKwp,
      dashboardParams.alphaSelf,
      dashboardParams.useDynamicThermal,
    ]
  );

  const currentParamsKey = buildParamsKey(
    onboardingData.city,
    dashboardParams.pKwp,
    dashboardParams.alphaSelf,
    dashboardParams.useDynamicThermal
  );

  const isApiDataCurrent = Boolean(!apiError && apiData && apiDataKey === currentParamsKey);
  const effectiveData = isApiDataCurrent ? apiData : fallbackData;

  const monthlyCalculations = useMemo(() => {
    if (!effectiveData || !effectiveData.raw_data_hourly_or_daily) return [];

    const ghiDaily = effectiveData.raw_data_hourly_or_daily.ghi_daily || {};
    const keys = Object.keys(ghiDaily);
    const monthLabels = Array.from({ length: 12 }, (_, i) =>
      new Intl.DateTimeFormat(i18n.language, { month: 'short' }).format(new Date(2000, i, 1))
    );

    const baseGrid = Array.from({ length: 12 }, (_, i) => ({
      name: monthLabels[i],
      ghiSum: 0,
      prSum: 0,
      yieldSum: 0,
      dayCount: 0,
    }));

    const prDaily = effectiveData.raw_data_hourly_or_daily.pr_daily || {};
    const pKwp = Math.max(0, Number(dashboardParams.pKwp) || 0);
    const alphaSelf = Math.min(95, Math.max(60, Number(dashboardParams.alphaSelf) || 75));

    if (keys.length === 0) return [];

    keys.forEach((dateStr) => {
      const ghi = ghiDaily[dateStr];
      const pr = prDaily[dateStr] || DEFAULT_PR;
      if (ghi >= 0) {
        const monthIdx = parseInt(dateStr.substring(4, 6), 10) - 1;
        if (monthIdx >= 0 && monthIdx < 12) {
          baseGrid[monthIdx].ghiSum += ghi;
          baseGrid[monthIdx].prSum += pr;
          baseGrid[monthIdx].yieldSum += pKwp * ghi * pr;
          baseGrid[monthIdx].dayCount += 1;
        }
      }
    });

    let cumulativeFinancialRunningSum = 0;

    return baseGrid.map((m) => {
      const avgDailyGhi = m.dayCount > 0 ? m.ghiSum / m.dayCount : 0;
      const avgPr = m.dayCount > 0 ? m.prSum / m.dayCount : DEFAULT_PR;

      const selfConsumedKwh = m.yieldSum * (alphaSelf / 100);
      const surplusRawKwh = m.yieldSum * (1 - alphaSelf / 100);
      const allowedRatio =
        effectiveData?.metrics?.splits?.surplus_generated_kwh > 0
          ? effectiveData.metrics.splits.surplus_allowed_grid_kwh /
            effectiveData.metrics.splits.surplus_generated_kwh
          : 0;
      const surplusAllowedGridKwh = surplusRawKwh * allowedRatio;

      const monthlyFinancialBenefit =
        selfConsumedKwh * TARIFF_SELF_CONSUMPTION + surplusAllowedGridKwh * TARIFF_INJECTION;
      cumulativeFinancialRunningSum += monthlyFinancialBenefit;
      return {
        name: m.name,
        ghi: parseFloat(avgDailyGhi.toFixed(2)),
        pr: parseFloat(avgPr.toFixed(3)),
        benefit: parseFloat(cumulativeFinancialRunningSum.toFixed(0)),
      };
    });
  }, [effectiveData, dashboardParams.pKwp, dashboardParams.alphaSelf, i18n.language]);

  return (
    <AppContext.Provider
      value={{
        appPhase,
        setAppPhase,
        onboardingData,
        dashboardParams,
        apiData,
        effectiveData,
        apiError,
        isRefetching,
        completeOnboarding,
        updateDashboardParams,
        updateCity,
        monthlyCalculations,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}
