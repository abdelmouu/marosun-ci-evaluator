import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app import main as api_main
from app.constants import MOROCCAN_HUB_CLIMATOLOGY, MOROCCAN_INDUSTRIAL_CITIES


class TestSolarApiCacheAndFallback(unittest.TestCase):
    def setUp(self):
        api_main.clear_climatology_cache()
        self.client = TestClient(api_main.app)

    def tearDown(self):
        api_main.clear_climatology_cache()

    def test_noct_toggle_hits_cache_and_returns_all_kpis_for_rabat_and_casablanca(self):
        async def fake_nasa_fetch(lat: float, lon: float):
            if abs(lat - 34.0209) < 0.1:
                return MOROCCAN_HUB_CLIMATOLOGY["Rabat"]
            return MOROCCAN_HUB_CLIMATOLOGY["Casablanca"]

        with patch.object(
            api_main, "fetch_nasa_monthly_climatology", new=AsyncMock(side_effect=fake_nasa_fetch)
        ) as mock_nasa:
            for city_name in ("Rabat", "Casablanca"):
                coords = MOROCCAN_INDUSTRIAL_CITIES[city_name]
                base_payload = {
                    "city": city_name,
                    "lat": coords["latitude"],
                    "lon": coords["longitude"],
                    "system_size_kwp": 142.0,
                    "self_consumption_ratio": 0.72,
                    "use_dynamic_pr": False,
                }

                # First call (NOCT off) -> MISS
                r1 = self.client.post("/api/solar-data", json=base_payload)
                self.assertEqual(r1.status_code, 200)
                self.assertEqual(r1.headers.get("X-Climatology-Cache"), "MISS")
                d1 = r1.json()
                self.assertEqual(d1["data_source"], "live")
                self.assertEqual(len(d1["raw_data_hourly_or_daily"]["ghi_daily"]), 365)
                self.assertIsNone(d1["metrics"]["thermal_model"])
                self._assert_all_kpis_positive(d1["metrics"])

                # Second call (NOCT on) -> HIT (zero redundant NASA calls)
                noct_payload = {**base_payload, "use_dynamic_pr": True}
                r2 = self.client.post("/api/solar-data", json=noct_payload)
                self.assertEqual(r2.status_code, 200)
                self.assertEqual(r2.headers.get("X-Climatology-Cache"), "HIT")
                d2 = r2.json()
                self.assertEqual(d2["data_source"], "live")
                self.assertIsNotNone(d2["metrics"]["thermal_model"])
                self.assertGreater(d2["metrics"]["thermal_model"]["pr_used_avg"], 0)
                self.assertGreater(d2["metrics"]["thermal_model"]["avg_cell_temp_c"], 0)
                self._assert_all_kpis_positive(d2["metrics"])

            # Revisiting Rabat -> HIT
            rabat_coords = MOROCCAN_INDUSTRIAL_CITIES["Rabat"]
            r3 = self.client.post(
                "/api/solar-data",
                json={
                    "city": "Rabat",
                    "lat": rabat_coords["latitude"],
                    "lon": rabat_coords["longitude"],
                    "system_size_kwp": 200.0,
                    "self_consumption_ratio": 0.80,
                    "use_dynamic_pr": True,
                },
            )
            self.assertEqual(r3.status_code, 200)
            self.assertEqual(r3.headers.get("X-Climatology-Cache"), "HIT")

            # Only 2 NASA calls total (1 for Rabat, 1 for Casablanca) across 5 requests
            self.assertEqual(mock_nasa.await_count, 2)

    def test_nasa_failure_falls_back_to_verified_hub_climatology_and_caches(self):
        with patch.object(
            api_main, "fetch_nasa_monthly_climatology", new=AsyncMock(return_value=None)
        ) as mock_nasa:
            rabat = MOROCCAN_INDUSTRIAL_CITIES["Rabat"]
            r1 = self.client.post(
                "/api/solar-data",
                json={
                    "city": "Rabat",
                    "lat": rabat["latitude"],
                    "lon": rabat["longitude"],
                    "system_size_kwp": 100.0,
                    "self_consumption_ratio": 0.70,
                    "use_dynamic_pr": False,
                },
            )
            self.assertEqual(r1.status_code, 200)
            self.assertEqual(r1.headers.get("X-Climatology-Cache"), "MISS")
            d1 = r1.json()
            self.assertEqual(d1["data_source"], "simulated")
            self._assert_all_kpis_positive(d1["metrics"])
            self.assertGreater(d1["metrics"]["splits"]["surplus_lost_curtailed_kwh"], 0)

            # Toggling NOCT while NASA is down still hits simulated cache immediately
            r2 = self.client.post(
                "/api/solar-data",
                json={
                    "city": "Rabat",
                    "lat": rabat["latitude"],
                    "lon": rabat["longitude"],
                    "system_size_kwp": 100.0,
                    "self_consumption_ratio": 0.70,
                    "use_dynamic_pr": True,
                },
            )
            self.assertEqual(r2.status_code, 200)
            self.assertEqual(r2.headers.get("X-Climatology-Cache"), "HIT")
            d2 = r2.json()
            self.assertEqual(d2["data_source"], "simulated")
            self.assertIsNotNone(d2["metrics"]["thermal_model"])
            self._assert_all_kpis_positive(d2["metrics"])

            self.assertEqual(mock_nasa.await_count, 1)

    def _assert_all_kpis_positive(self, metrics):
        self.assertGreater(metrics["summary"]["total_generated_kwh"], 0)
        self.assertGreater(metrics["splits"]["self_consumed_kwh"], 0)
        self.assertGreater(metrics["splits"]["surplus_allowed_grid_kwh"], 0)
        self.assertGreater(metrics["financials"]["total_annual_benefit_mad"], 0)
        self.assertGreater(metrics["environmental"]["avoided_co2_tons_per_year"], 0)


if __name__ == "__main__":
    unittest.main()
