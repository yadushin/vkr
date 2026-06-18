#!/usr/bin/env python3

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Dict, List

from vkr_common import BASE_DIR, RESULTS_DIR, TEST_DATA_DIR, parse_generators, parse_sizes


def run_nist(
    generators: List[str],
    sizes: List[int],
    count: int,
    nist_path: Path,
    nist_work_dir: Path,
    nist_timeout: int,
    nist_num_bitstreams: int,
) -> Dict[str, Dict[str, int]]:
    print("=== Running NIST STS (best-effort wrapper) ===")
    if not nist_path.exists():
        raise FileNotFoundError(f"NIST assess binary not found: {nist_path}")
    if not nist_work_dir.exists():
        raise FileNotFoundError(f"NIST work dir not found: {nist_work_dir}")
    if nist_num_bitstreams < 1:
        raise ValueError("--nist-num-bitstreams must be >= 1")

    results: Dict[str, Dict[str, int]] = {}
    logs_dir = RESULTS_DIR / "nist_logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    def collect_nist_artifacts(work_dir: Path) -> tuple[str, bool]:
        report_parts: List[str] = []
        has_final_report = False
        candidates = [
            work_dir / "experiments" / "AlgorithmTesting" / "finalAnalysisReport.txt",
            work_dir / "experiments" / "AlgorithmTesting" / "result.txt",
            work_dir / "experiments" / "AlgorithmTesting" / "stats.txt",
        ]
        for path in candidates:
            if path.exists():
                content = path.read_text(encoding="utf-8", errors="ignore")
                report_parts.append(f"\n\n===== {path.name} =====\n{content}")
                if path.name == "finalAnalysisReport.txt":
                    has_final_report = bool(content.strip())
        return "".join(report_parts), has_final_report

    for gen in generators:
        for size in sizes:
            inconclusive_count = 0
            for i in range(count):
                src = TEST_DATA_DIR / gen / str(size) / f"file_{i:03d}.bin"
                file_bits = src.stat().st_size * 8
                if file_bits % nist_num_bitstreams != 0:
                    raise ValueError(
                        f"NIST: file {src} has {file_bits} bits, not divisible by "
                        f"--nist-num-bitstreams={nist_num_bitstreams}"
                    )
                bitstream_len = file_bits // nist_num_bitstreams
                input_path = str(src.resolve())
                log_file = logs_dir / gen / str(size) / f"file_{i:03d}.log"
                log_file.parent.mkdir(parents=True, exist_ok=True)

                stdin_script = f"0\n{input_path}\n1\n0\n{nist_num_bitstreams}\n1\n"
                completed = subprocess.run(
                    [str(nist_path), str(bitstream_len)],
                    input=stdin_script,
                    text=True,
                    capture_output=True,
                    timeout=nist_timeout,
                    check=False,
                    cwd=str(nist_work_dir),
                )
                output = (completed.stdout or "") + "\n" + (completed.stderr or "")
                artifact_text, has_final_report = collect_nist_artifacts(nist_work_dir)
                if artifact_text:
                    output = output + artifact_text
                log_file.write_text(output, encoding="utf-8", errors="ignore")

                upper = output.upper()
                has_runtime_error = "COULD NOT OPEN" in upper or "NO SUCH FILE" in upper
                has_completion = "STATISTICAL TESTING COMPLETE" in upper
                if (completed.returncode != 0 and not has_completion and not has_final_report) or len(output.strip()) < 40 or has_runtime_error:
                    inconclusive_count += 1
                elif not has_completion and not has_final_report:
                    inconclusive_count += 1

            key = f"{gen}_{size}"
            results[key] = {"inconclusive_files": inconclusive_count, "total_files": count}
            print(f"NIST {key}: inconclusive={inconclusive_count}, total={count}")

    (RESULTS_DIR / "nist_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


def run_testu01(
    generators: List[str],
    sizes: List[int],
    count: int,
    file_battery: str,
    testu01_timeout: int,
    testu01_runner_binary: str,
) -> Dict[str, Dict[str, int]]:
    print(f"=== Running TestU01 {file_battery} ===")
    results: Dict[str, Dict[str, int]] = {}
    log_dir = RESULTS_DIR / "testu01_logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    def parse_pvalue_token(tok: str) -> float | None:
        t = tok.strip().lower().replace(" ", "")
        if t == "eps":
            return 0.0
        if t == "eps1":
            return 1e-15
        if t == "1-eps1":
            return 1.0 - 1e-15
        try:
            return float(tok)
        except ValueError:
            return None

    def parse_testu01_pvalues(log_text: str) -> Dict[str, List[float]]:
        base_test = None
        sub_stat = None
        current_L: int | None = None
        current_L0: int | None = None
        out: Dict[str, List[float]] = {}

        def normalize_spaces(s: str) -> str:
            return " ".join(s.strip().split())

        def base_label(test_name: str) -> str:
            if "_" in test_name:
                return test_name.split("_", 1)[1]
            return test_name

        def make_human_key() -> str:
            if not base_test:
                return "UNKNOWN"
            label = base_label(base_test)
            if label == "MultinomialBitsOver" and current_L is not None:
                return f"MultinomialBitsOver, L = {current_L}"
            if label == "HammingIndep" and current_L is not None:
                return f"HammingIndep, L = {current_L}"
            if label == "HammingCorr" and current_L is not None:
                return f"HammingCorr, L = {current_L}"
            if label == "RandomWalk1" and sub_stat is not None:
                if current_L0 is not None:
                    return f"RandomWalk1 {sub_stat} (L = {current_L0})"
                return f"RandomWalk1 {sub_stat}"
            return label if sub_stat is None else f"{label} {sub_stat}"

        re_test = re.compile(r"^\s*([A-Za-z0-9_]+)\s+test:\s*$")
        re_stat = re.compile(r"^\s*Test on the values of the Statistic\s+([A-Za-z])\s*$")
        re_p = re.compile(
            r"^\s*p-value of test\s*:\s*(eps1?|1\s*-\s*eps1|[0-9]*\.?[0-9]+(?:e[-+]?\d+)?)\s*$",
            re.IGNORECASE,
        )
        re_alphabit_summary_row = re.compile(
            r"^\s*\d+\s+(.+?)\s+(eps1?|1\s*-\s*eps1|[0-9]*\.?[0-9]+(?:e[-+]?\d+)?)\s*$",
            re.IGNORECASE,
        )
        re_param_L = re.compile(r"\bL\s*=\s*([0-9]+)\b")
        re_param_L0 = re.compile(r"\bL0\s*=\s*([0-9]+)\b")

        in_alphabit_summary = False
        for raw in log_text.splitlines():
            line = raw.rstrip("\n")
            if "========= Summary results of Alphabit" in line:
                in_alphabit_summary = True
                continue
            if in_alphabit_summary:
                m = re_alphabit_summary_row.match(line)
                if m:
                    name = normalize_spaces(m.group(1))
                    pv = parse_pvalue_token(m.group(2))
                    if pv is not None:
                        out.setdefault(name, []).append(pv)
                continue

            m = re_test.match(line)
            if m:
                base_test = m.group(1)
                sub_stat = None
                current_L = None
                current_L0 = None
                continue
            m = re_stat.match(line)
            if m:
                sub_stat = m.group(1)
                continue

            if base_test:
                m = re_param_L0.search(line)
                if m:
                    try:
                        current_L0 = int(m.group(1))
                    except ValueError:
                        pass
                m = re_param_L.search(line)
                if m:
                    try:
                        current_L = int(m.group(1))
                    except ValueError:
                        pass

            m = re_p.match(line)
            if m and base_test:
                key = make_human_key()
                pv = parse_pvalue_token(m.group(1))
                if pv is not None:
                    out.setdefault(key, []).append(pv)

        return out

    def is_fail_pvalue(p: float, low: float, high: float) -> bool:
        return (p < low) or (p > high)

    if not testu01_runner_binary:
        raise ValueError("--testu01-runner-binary is required. Compile testu01_runner manually first.")

    runner_bin = Path(testu01_runner_binary)
    if not runner_bin.exists():
        raise FileNotFoundError(f"Provided TestU01 runner binary not found: {runner_bin}")

    for gen in generators:
        for size in sizes:
            fail_count = 0
            run_error_count = 0
            total_files = 0
            per_test_failed_files: Dict[str, int] = {}
            per_test_seen_files: Dict[str, int] = {}

            for i in range(count):
                data_file = TEST_DATA_DIR / gen / str(size) / f"file_{i:03d}.bin"
                log_file = log_dir / gen / str(size) / f"file_{i:03d}.log"
                log_file.parent.mkdir(parents=True, exist_ok=True)

                completed = subprocess.run(
                    [str(runner_bin), file_battery, str(data_file)],
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=testu01_timeout,
                )
                out = (completed.stdout or "") + "\n" + (completed.stderr or "")
                log_file.write_text(out, encoding="utf-8", errors="ignore")
                total_files += 1
                if completed.returncode != 0:
                    run_error_count += 1
                    continue

                if file_battery == "alphabit":
                    pvals = parse_testu01_pvalues(out)
                    file_failed_any = False
                    for test_name, vals in pvals.items():
                        per_test_seen_files[test_name] = per_test_seen_files.get(test_name, 0) + 1
                        if any(is_fail_pvalue(v, 0.001, 0.999) for v in vals):
                            per_test_failed_files[test_name] = per_test_failed_files.get(test_name, 0) + 1
                            file_failed_any = True
                    if file_failed_any:
                        fail_count += 1
                else:
                    upper = out.upper()
                    if "SUSPECT" in upper or "DISASTER" in upper or "REJECTED" in upper:
                        fail_count += 1

            key = f"{gen}_{size}"
            results[key] = {"failed_files": fail_count, "run_error_files": run_error_count, "total_files": total_files}
            print(f"TestU01 {key}: failed={fail_count}, run_errors={run_error_count}, total={count}")

            if file_battery == "alphabit":
                summary_lines = []
                for test_name in sorted(per_test_seen_files.keys()):
                    failed = per_test_failed_files.get(test_name, 0)
                    seen = per_test_seen_files.get(test_name, 0)
                    summary_lines.append(f"{test_name}\t{failed}/{seen}")

                summary_dir = RESULTS_DIR / "testu01_summaries" / gen / str(size)
                summary_dir.mkdir(parents=True, exist_ok=True)
                (summary_dir / "alphabit_summary.txt").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
                (summary_dir / "alphabit_summary.json").write_text(
                    json.dumps(
                        {
                            "generator": gen,
                            "size_bytes": size,
                            "total_files": total_files,
                            "run_error_files": run_error_count,
                            "failed_files_any_test": fail_count,
                            "threshold": {"low": 0.001, "high": 0.999},
                            "per_test_failed_files": per_test_failed_files,
                            "per_test_seen_files": per_test_seen_files,
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )

    (RESULTS_DIR / "testu01_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run NIST/TestU01 tests")
    parser.add_argument("--nist", action="store_true", help="Run NIST STS tests")
    parser.add_argument("--testu01", action="store_true", help="Run TestU01 file tests")
    parser.add_argument("--generators", default="urandom", help="CSV list: lcg,rand,markov,urandom")
    parser.add_argument("--sizes", default="1MB", help="CSV list: 1024,10KB,1MB,...")
    parser.add_argument("--count", type=int, default=1, help="Files count per generator/size")

    parser.add_argument("--nist-path", default="tools/sts-2.1.2/sts-2.1.2/assess")
    parser.add_argument("--nist-work-dir", default="tools/sts-2.1.2/sts-2.1.2")
    parser.add_argument("--nist-timeout", type=int, default=600)
    parser.add_argument("--nist-num-bitstreams", type=int, default=1)

    parser.add_argument("--testu01-file-battery", choices=["rabbit", "alphabit"], default="rabbit")
    parser.add_argument("--testu01-timeout", type=int, default=7200)
    parser.add_argument("--testu01-runner-binary", default="")

    args = parser.parse_args()
    if not (args.nist or args.testu01):
        raise ValueError("Select at least one: --nist or --testu01")

    sizes = parse_sizes(args.sizes)
    generators = parse_generators(args.generators)

    if args.nist:
        nist_path = Path(args.nist_path)
        if not nist_path.is_absolute():
            nist_path = BASE_DIR / nist_path
        nist_work_dir = Path(args.nist_work_dir)
        if not nist_work_dir.is_absolute():
            nist_work_dir = BASE_DIR / nist_work_dir
        run_nist(generators, sizes, args.count, nist_path, nist_work_dir, args.nist_timeout, args.nist_num_bitstreams)

    if args.testu01:
        run_testu01(
            generators,
            sizes,
            args.count,
            args.testu01_file_battery,
            args.testu01_timeout,
            args.testu01_runner_binary,
        )


if __name__ == "__main__":
    main()

