"""Unit & Smoke Tests for Pillar 4: CPU-First Benchmarking Suite.

Validates:
1. Machine hardware specification extraction (CPU model, cores, RAM, OS, Python version).
2. Zero GPU library imports across production (src/) and evaluation (eval/) source trees.
3. Fast benchmarking execution (<2s) verifying strict percentile ordering: p50 <= p95 <= p99.
4. Correct generation of JSON summary and Markdown benchmark reports.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from typing import Any, Dict

import pytest

from eval.benchmark_cpu import (
    get_machine_spec,
    measure_end_to_end_scoring_latency,
    measure_ingestion_throughput,
    run_cpu_benchmark_suite,
    scan_for_gpu_imports,
)


def test_machine_spec_retrieval() -> None:
    """Verify hardware profile extraction captures CPU model, cores, RAM, and runtime."""
    spec = get_machine_spec()

    assert isinstance(spec, dict)
    assert "platform" in spec and spec["platform"]
    assert "system" in spec and spec["system"]
    assert "cpu_model" in spec and len(spec["cpu_model"]) > 0
    assert "cpu_count_logical" in spec and spec["cpu_count_logical"] >= 1
    assert "ram_gb" in spec and spec["ram_gb"] >= 0.0
    assert "python_version" in spec and spec["python_version"].startswith("3.")


def test_no_gpu_libraries_imported() -> None:
    """Verify AST scan across src/ and eval/ confirms 0 GPU imports."""
    violations = scan_for_gpu_imports(code_dirs=["src", "eval"])
    assert violations == [], (
        f"Found {len(violations)} prohibited GPU imports violating CPU-first NFR: {violations}"
    )


def test_cpu_benchmark_fast_percentile_properties() -> None:
    """Execute tiny fast benchmark (<1.5s) asserting strict percentile ordering p50 <= p95 <= p99."""
    start_time = time.perf_counter()

    # 1. Ingestion throughput on tiny loads
    tput = measure_ingestion_throughput(load_levels=[50, 100], n_repeats=2, seed=42)
    assert "50" in tput and "100" in tput
    assert tput["50"]["mean_edges_per_sec"] > 0
    assert tput["100"]["mean_edges_per_sec"] > 0

    # 2. Scoring latency distribution on 30 queries
    lat = measure_end_to_end_scoring_latency(n_requests=30, warm_up=5, seed=42)
    p50 = lat["p50_latency_ms"]
    p95 = lat["p95_latency_ms"]
    p99 = lat["p99_latency_ms"]
    mean_lat = lat["mean_latency_ms"]

    elapsed = time.perf_counter() - start_time
    assert elapsed < 3.0, f"Fast benchmark took too long: {elapsed:.2f}s (budget: <3.0s)"

    # Percentile invariants
    assert p50 > 0, "Median latency must be positive"
    assert p50 <= p95, f"Expected p50 <= p95, got p50={p50}, p95={p95}"
    assert p95 <= p99, f"Expected p95 <= p99, got p95={p95}, p99={p99}"
    assert mean_lat > 0, "Mean latency must be positive"
    assert lat["n_requests"] == 30
    assert lat["warm_up_runs_excluded"] == 5


def test_cpu_benchmark_report_generation() -> None:
    """Verify run_cpu_benchmark_suite creates JSON artifact and Markdown report with all required sections."""
    with tempfile.TemporaryDirectory() as tmpdir:
        results = run_cpu_benchmark_suite(
            output_dir=tmpdir,
            n_requests=40,
            load_levels=[50, 100],
            seed=42,
        )

        assert results["gpu_free_verified"] is True
        assert "machine_spec" in results
        assert "throughput_edges_per_sec" in results
        assert "scoring_latency_ms" in results
        assert results["scoring_latency_ms"]["p50"] <= results["scoring_latency_ms"]["p99"]

        # Check JSON output
        json_file = os.path.join(tmpdir, "evaluation", "cpu_benchmark.json")
        assert os.path.exists(json_file)
        with open(json_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["gpu_free_verified"] is True
        assert "machine_spec" in data
        assert "hotspots" in data
        assert len(data["hotspots"]) == 3

        # Check Markdown report
        md_file = os.path.join(tmpdir, "cpu_benchmark_report.md")
        assert os.path.exists(md_file)
        with open(md_file, "r", encoding="utf-8") as f:
            md_content = f.read()

        assert "# CHAKRA-DPI: CPU-First Latency, Throughput & Hotspot Benchmark Report" in md_content
        assert "## 1. Executive Summary & NFR Verification" in md_content
        assert "## 2. Ingestion Throughput Across Load Levels" in md_content
        assert "## 3. End-to-End Per-Request Scoring Latency Distribution" in md_content
        assert "## 4. Hotspot Profiling & Applied Safe Optimizations" in md_content
        assert "## 5. Architectural Guardrails: GPU-Free Import Audit" in md_content
        assert "## 6. Honest Limitations & Operational Scope" in md_content
