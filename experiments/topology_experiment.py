from qiskit.transpiler import CouplingMap
from grover import build_grover_circuit
import time
from qiskit import transpile
import csv
from pathlib import Path
import statistics
import matplotlib.pyplot as plt
def build_topologies(num_qubits):
    """Construct all-to-all, star and linear coupling maps."""

    if num_qubits < 2:
        raise ValueError("At least 2 qubits are required.")

    # Linear: each qubit connects to its immediate neighbour.
    linear_edges = []
    for i in range(num_qubits - 1):
        linear_edges.extend([[i, i + 1], [i + 1, i]])

    # Star: qubit 0 is the central node.
    star_edges = []
    for i in range(1, num_qubits):
        star_edges.extend([[0, i], [i, 0]])

    # All-to-all: every qubit connects to every other qubit.
    all_to_all_edges = [
        [i, j]
        for i in range(num_qubits)
        for j in range(num_qubits)
        if i != j
    ]

    return {
        "linear": CouplingMap(linear_edges),
        "star": CouplingMap(star_edges),
        "all_to_all": CouplingMap(all_to_all_edges),
    }
def get_logical_metrics(num_qubits, marked_state, iterations):
    """Build a logical Grover circuit and collect baseline metrics."""

    circuit = build_grover_circuit(
        num_qubits,
        marked_state,
        iterations,
    )

    metrics = {
        "logical_depth": circuit.depth(),
        "logical_gate_count": circuit.size(),
        "logical_gate_breakdown": circuit.count_ops(),
    }

    return circuit, metrics
def transpile_and_measure(circuit, coupling_map, seed):
    """Transpile a circuit and collect compilation metrics."""

    start_time = time.perf_counter()

    compiled = transpile(
        circuit,
        coupling_map=coupling_map,
        basis_gates=["rz", "sx", "x", "cx"],
        optimization_level=1,
        seed_transpiler=seed,
    )

    compilation_time = time.perf_counter() - start_time
    gate_breakdown = compiled.count_ops()

    metrics = {
        "transpiled_depth": compiled.depth(),
        "transpiled_gate_count": compiled.size(),
        "two_qubit_gate_count": gate_breakdown.get("cx", 0),
        "gate_breakdown": gate_breakdown,
        "seed_transpiler": seed,
        "compilation_time_seconds": compilation_time,
    }

    return compiled, metrics
def compare_topologies(num_qubits, marked_state, iterations, seed):
    """Compare Grover compilation across all topologies."""

    circuit, logical_metrics = get_logical_metrics(
        num_qubits,
        marked_state,
        iterations,
    )

    topologies = build_topologies(num_qubits)
    results = []

    for topology_name, coupling_map in topologies.items():
        compiled, transpiled_metrics = transpile_and_measure(
            circuit,
            coupling_map,
            seed,
        )

        record = {
            "num_qubits": num_qubits,
            "marked_state": marked_state,
            "iterations": iterations,
            "topology": topology_name,
            "seed_transpiler": seed,
            "logical_depth": logical_metrics["logical_depth"],
            "logical_gate_count": logical_metrics["logical_gate_count"],
            "transpiled_depth": transpiled_metrics["transpiled_depth"],
            "transpiled_gate_count": transpiled_metrics["transpiled_gate_count"],
            "two_qubit_gate_count": transpiled_metrics["two_qubit_gate_count"],
            "compilation_time_seconds": transpiled_metrics["compilation_time_seconds"],
        }

        results.append(record)

    return results
def run_batch_experiments():
    """Run topology comparisons across qubit sizes and seeds."""

    configurations = [
        (3, "111", 2),
        (4, "0110", 3),
    ]

    seeds = [42, 123, 456, 789, 1000]

    all_results = []

    for num_qubits, marked_state, iterations in configurations:
        for seed in seeds:
            results = compare_topologies(
                num_qubits,
                marked_state,
                iterations,
                seed,
            )

            all_results.extend(results)

    return all_results
def save_results(results):
    """Save experiment records to a CSV file."""

    output_path = Path("results/raw/topology_experiment.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not results:
        return

    fieldnames = list(results[0].keys())

    with output_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    print(f"Saved {len(results)} experiments to {output_path}")
def summarize_results(results):
    """Aggregate experiment results across seeds."""

    grouped = {}

    for record in results:
        key = (
            record["num_qubits"],
            record["marked_state"],
            record["iterations"],
            record["topology"],
        )

        grouped.setdefault(key, []).append(record)

    summaries = []

    metrics = [
        "transpiled_depth",
        "transpiled_gate_count",
        "two_qubit_gate_count",
        "compilation_time_seconds",
    ]

    for key, records in grouped.items():
        num_qubits, marked_state, iterations, topology = key

        summary = {
            "num_qubits": num_qubits,
            "marked_state": marked_state,
            "iterations": iterations,
            "topology": topology,
            "num_runs": len(records),
        }

        for metric in metrics:
            values = [record[metric] for record in records]

            summary[f"{metric}_mean"] = statistics.mean(values)
            summary[f"{metric}_min"] = min(values)
            summary[f"{metric}_max"] = max(values)

        summaries.append(summary)

    output_path = Path("results/processed/topology_summary.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = list(summaries[0].keys())

    with output_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(summaries)

    print(f"Saved {len(summaries)} summaries to {output_path}")

    return summaries
def plot_summary():
    """Plot topology comparison metrics from the summary CSV."""

    input_path = Path("results/processed/topology_summary.csv")

    with input_path.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        summaries = list(reader)

    configurations = [
        ("3", "111", "3-Qubit Grover"),
        ("4", "0110", "4-Qubit Grover"),
    ]

    topologies = ["linear", "star", "all_to_all"]

    metrics = [
        ("transpiled_depth_mean", "Transpiled Depth"),
        ("transpiled_gate_count_mean", "Total Gate Count"),
        ("two_qubit_gate_count_mean", "Two-Qubit Gate Count (CX)"),
    ]

    for metric, title in metrics:
        fig, ax = plt.subplots()

        for num_qubits, marked_state, label in configurations:
            values = []

            for topology in topologies:
                matching = [
                    row for row in summaries
                    if row["num_qubits"] == num_qubits
                    and row["marked_state"] == marked_state
                    and row["topology"] == topology
                ]

                values.append(float(matching[0][metric]))

            ax.plot(
                topologies,
                values,
                marker="o",
                label=label,
            )

        ax.set_title(title)
        ax.set_ylabel(title)
        ax.set_xlabel("Connectivity Topology")
        ax.legend()
        ax.grid(True, axis="y")

        output_path = Path("results/figures") / f"{metric}.png"
        output_path.parent.mkdir(parents=True, exist_ok=True)

        fig.savefig(output_path, dpi=300, bbox_inches="tight")
        plt.show()

        print(f"Saved figure to {output_path}")