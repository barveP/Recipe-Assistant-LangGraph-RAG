import os
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["NUTRIGRAPH_VERBOSE"] = "0"

import cache  # noqa: E402
from graph import build_graph, initial_state  # noqa: E402

if __name__ == "__main__":
    graph = build_graph()
    cold_times, warm_times = [], []
    run_id = time.time_ns()

    for index in range(5):
        query = f"Create a 3-day meal plan under $18 benchmark {run_id}-{index}"

        started = time.perf_counter()
        graph.invoke(initial_state(query))
        cold_times.append(time.perf_counter() - started)

        started = time.perf_counter()
        graph.invoke(initial_state(query))
        warm_times.append(time.perf_counter() - started)

    cold = statistics.mean(cold_times)
    warm = statistics.mean(warm_times)
    print(f"Cache backend: {cache.backend()}")
    print(f"Cold average: {cold * 1000:.2f} ms")
    print(f"Warm average: {warm * 1000:.2f} ms")
    print(f"Speedup: {cold / warm:.2f}x")
