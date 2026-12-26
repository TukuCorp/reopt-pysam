"""A finance run must take less than half the time of the same run with SAM's generation model."""
import time

import PySAM.CustomGeneration as cg
from reopt_pysam_vn.pysam import single_owner

PROFILE = [2000.0 if 7 <= hour % 24 < 17 else 0.0 for hour in range(8760)]
inputs = single_owner.build_single_owner_inputs(
    system_capacity_kw=4800.0,
    generation_profile_kw=PROFILE,
    installed_cost_usd=2_000_000.0,
    ppa_price_input_usd_per_kwh=0.07,
)


def generation_step():
    system = cg.default("CustomGenerationProfileNone")
    system.Plant.system_capacity = 4800.0
    system.Plant.energy_output_array = PROFILE
    system.Plant.spec_mode = 1
    system.execute()


def best(step):
    times = []
    for _ in range(5):
        start = time.perf_counter()
        step()
        times.append(time.perf_counter() - start)
    return min(times)


now = best(lambda: single_owner.run_single_owner_model(inputs))
skipped = best(generation_step)
print(f"now {now * 1000:.0f} ms, with the generation step {(now + skipped) * 1000:.0f} ms")
assert now < 0.5 * (now + skipped), "the run is not at least twice as fast"
print("faster: yes")
