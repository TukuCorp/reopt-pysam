# Solve REopt scenarios on this computer, without any web call or API key.
#
#   julia +lts --project=legacy/julia scripts/julia/solve_offline.jl <scenario.json> <results.json> [<scenario> <results> ...]
#
# Give all scenarios in one call: loading REopt takes minutes, each solve much less. A scenario
# must bring its own solar profile and grid emissions, or REopt would look them up online.

using JSON, JuMP, HiGHS, REopt

function load_scenario(path::String)
    d = JSON.parsefile(path)
    filter!(p -> !startswith(p.first, "_"), d)
    haskey(d["PV"], "production_factor_series") || error("$path: PV.production_factor_series is missing, REopt would call PVWatts")
    for key in ("CO2", "NOx", "SO2", "PM25")
        haskey(d["ElectricUtility"], "emissions_factor_series_lb_$(key)_per_kwh") || error("$path: $key emissions are missing, REopt would look them up")
    end
    haskey(d["ElectricUtility"], "renewable_energy_fraction_series") || error("$path: renewable_energy_fraction_series is missing, REopt would look it up")
    REoptInputs(Scenario(deepcopy(d)))  # fails here, before any solve, if REopt rejects an input
    return d
end

function solve(scenario_path::String, d::Dict, results_path::String)
    models = [Model(HiGHS.Optimizer) for _ in 1:2]
    foreach(m -> (set_silent(m); set_time_limit_sec(m, 600)), models)
    seconds = @elapsed results = run_reopt(models, d)
    get(results, "status", "") == "optimal" || error("no optimal solution for $scenario_path: $(get(results, "status", "?"))")

    mkpath(dirname(results_path))
    open(f -> JSON.print(f, results), results_path, "w")
    pv = results["PV"]
    battery = get(results, "ElectricStorage", Dict())
    println("$(basename(scenario_path)): solar $(pv["size_kw"]) kW, battery $(get(battery, "size_kw", 0)) kW / ",
        "$(get(battery, "size_kwh", 0)) kWh, NPV $(results["Financial"]["npv"]), $(round(seconds, digits=1)) s")
    flush(stdout)
end

(isempty(ARGS) || isodd(length(ARGS))) && error("give pairs of <scenario.json> <results.json>")
scenarios = [(ARGS[i], load_scenario(ARGS[i]), ARGS[i+1]) for i in 1:2:length(ARGS)]
println("$(length(scenarios)) scenarios accepted by REopt"); flush(stdout)
foreach(s -> solve(s...), scenarios)
