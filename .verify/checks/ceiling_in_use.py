"""The export rules in use: Decision 2946 ceiling for southern ground solar with a battery, surplus price unchanged."""
import sys

sys.path.insert(0, "src/python")

from reopt_pysam_vn.reopt.preprocess import load_vietnam_data  # noqa: E402

rules = load_vietnam_data().export_rules
rules = rules.get("data", rules)
ceiling = rules["dppa_ceiling_tariffs_vnd_per_kwh"]["solar_ground_with_bess"]["south"]
surplus = rules["rooftop_solar"]["surplus_purchase_rate_vnd_per_kwh"]
print(f"ceiling is {ceiling}, surplus is {surplus}")
sys.exit(0 if (ceiling, surplus) == (1254.97, 671) else 1)
