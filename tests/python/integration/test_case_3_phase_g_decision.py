"""The Case 3 combined decision must carry the numbers from its flat input artifacts."""

from __future__ import annotations

from scripts.python.integration import analyze_saigon18_dppa_case_3_phase_g as phase_g


def test_decision_carries_buyer_risk_and_capital_numbers(monkeypatch):
    artifacts = {
        phase_g.TOU_PHYSICAL_PATH: {
            "pv_size_kw": 10.0, "bess_power_kw": 2.0, "bess_energy_kwh": 4.0,
            "capital_usd": 9_000.0, "lcc_usd": 5e12, "storage_floor_respected": True,
        },
        phase_g.SETTLEMENT_PATH: {"total_buyer_payment_vnd": 110.0},
        phase_g.BENCHMARK_PATH: {"evn_total_cost_vnd": 100.0, "evn_blended_cost_vnd_per_kwh": 1_900.0},
        phase_g.RISK_PATH: {"matched_quantity_kwh": 30.0, "shortfall_quantity_kwh": 70.0},
        phase_g.DEVELOPER_SCREENING_PATH: {"decision": {"npv_usd": -1.0, "min_dscr": 0.5}},
        phase_g.KV22_SCREENING_PATH: {"decision": {"npv_usd": -1.0, "min_dscr": 0.5}},
    }
    written = []
    monkeypatch.setattr(phase_g, "_load", lambda path: artifacts.get(path, {}))
    monkeypatch.setattr(phase_g, "_write", lambda path, data: written.append(data))

    phase_g.main()

    decision = written[0]
    assert decision["buyer"]["evn_blended_vnd_per_kwh"] == 1_900.0
    assert decision["contract_risk"]["matched_kwh"] == 30.0
    assert decision["contract_risk"]["shortfall_kwh"] == 70.0
    assert decision["physical"]["capital_cost_usd"] == 9_000.0
    assert decision["physical"]["lcc_usd"] is None
