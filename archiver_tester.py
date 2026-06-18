#!/usr/bin/env python3

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from vkr_common import BASE_DIR, TEST_DATA_DIR, RESULTS_DIR, parse_generators, parse_sizes

# ---------------------------------------------------------------------------
# GZIP
# ---------------------------------------------------------------------------
def gzip_compress(
    gzip_path: Path,
    input_file: Path,
    output_file: Path,
    timeout_s: int,
    level: int = 6,
) -> Tuple[bool, int, str, str, Optional[int]]:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    if output_file.exists():
        output_file.unlink()

    args = [str(gzip_path), "-c", f"-{level}", str(input_file)]

    try:
        with open(output_file, "wb") as f_out:
            proc = subprocess.run(
                args,
                stdout=f_out,
                stderr=subprocess.PIPE,
                text=False,
                timeout=timeout_s,
            )
    except FileNotFoundError:
        return False, -1, "", f"binary not found: {gzip_path}", None

    compressed_size = output_file.stat().st_size if output_file.exists() else None
    stderr = proc.stderr.decode("utf-8", errors="ignore") if proc.stderr else ""
    if proc.returncode != 0 or compressed_size is None:
        return False, proc.returncode, "", stderr, compressed_size

    return compressed_size < input_file.stat().st_size, proc.returncode, "", stderr, compressed_size

def run_gzip_suite(
    generators: List[str],
    sizes: List[int],
    count: int,
    gzip_path: Path,
    timeout_s: int,
    delete_noncompressed: bool,
    level: int,
) -> Dict[str, Dict[str, int]]:
    results: Dict[str, Dict[str, int]] = {}
    out_root = RESULTS_DIR / "archivers" / "gzip"
    logs_root = RESULTS_DIR / "archivers" / "gzip_logs"
    out_root.mkdir(parents=True, exist_ok=True)
    logs_root.mkdir(parents=True, exist_ok=True)

    for gen in generators:
        for size in sizes:
            compressed = 0
            errors = 0
            for i in range(count):
                inp = TEST_DATA_DIR / gen / str(size) / f"file_{i:03d}.bin"
                out = out_root / gen / str(size) / f"file_{i:03d}.gz"
                log = logs_root / gen / str(size) / f"file_{i:03d}.log"
                log.parent.mkdir(parents=True, exist_ok=True)

                try:
                    ok, rc, stdout, stderr, out_size = gzip_compress(
                        gzip_path, inp, out, timeout_s=timeout_s, level=level
                    )
                except subprocess.TimeoutExpired:
                    ok, rc, stdout, stderr, out_size = False, -1, "", "TIMEOUT\n", None
                    errors += 1
                except Exception as e:
                    ok, rc, stdout, stderr, out_size = False, -1, "", f"ERROR: {e}\n", None
                    errors += 1

                orig_size = inp.stat().st_size if inp.exists() else -1
                cmd_str = f"{gzip_path} -c -{level} {inp} > {out}"
                log_text = (
                    f"COMMAND: {cmd_str}\n"
                    f"RETURN_CODE: {rc}\n"
                    f"ORIGINAL_SIZE: {orig_size}\n"
                    f"COMPRESSED_SIZE: {out_size}\n"
                    f"COMPRESSED_LT_ORIGINAL: {ok}\n"
                    f"\n--- STDERR ---\n{stderr}\n"
                )
                log.write_text(log_text, encoding="utf-8", errors="ignore")

                if ok:
                    compressed += 1
                else:
                    if out.exists() and delete_noncompressed:
                        out.unlink()

            key = f"{gen}_{size}"
            results[key] = {"compressed_files": compressed, "total_files": count, "errors": errors}
            print(f"gzip {key}: compressed={compressed}/{count}, errors={errors}")

    (RESULTS_DIR / "gzip_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results

# ---------------------------------------------------------------------------
# XZ (LZMA2)
# ---------------------------------------------------------------------------
def xz_compress(
    xz_path: Path,
    input_file: Path,
    output_file: Path,
    timeout_s: int,
    level: int = 6,
    threads: int = 0,
) -> Tuple[bool, int, str, str, Optional[int]]:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    if output_file.exists():
        output_file.unlink()

    args = [str(xz_path), "-c", f"-{level}", f"-T{threads}", str(input_file)]

    try:
        with open(output_file, "wb") as f_out:
            proc = subprocess.run(
                args,
                stdout=f_out,
                stderr=subprocess.PIPE,
                text=False,
                timeout=timeout_s,
            )
    except FileNotFoundError:
        return False, -1, "", f"binary not found: {xz_path}", None

    compressed_size = output_file.stat().st_size if output_file.exists() else None
    stderr = proc.stderr.decode("utf-8", errors="ignore") if proc.stderr else ""
    if proc.returncode != 0 or compressed_size is None:
        return False, proc.returncode, "", stderr, compressed_size

    return compressed_size < input_file.stat().st_size, proc.returncode, "", stderr, compressed_size

def run_xz_suite(
    generators: List[str],
    sizes: List[int],
    count: int,
    xz_path: Path,
    timeout_s: int,
    delete_noncompressed: bool,
    level: int,
    threads: int,
) -> Dict[str, Dict[str, int]]:
    results: Dict[str, Dict[str, int]] = {}
    out_root = RESULTS_DIR / "archivers" / "xz"
    logs_root = RESULTS_DIR / "archivers" / "xz_logs"
    out_root.mkdir(parents=True, exist_ok=True)
    logs_root.mkdir(parents=True, exist_ok=True)

    for gen in generators:
        for size in sizes:
            compressed = 0
            errors = 0
            for i in range(count):
                inp = TEST_DATA_DIR / gen / str(size) / f"file_{i:03d}.bin"
                out = out_root / gen / str(size) / f"file_{i:03d}.xz"
                log = logs_root / gen / str(size) / f"file_{i:03d}.log"
                log.parent.mkdir(parents=True, exist_ok=True)

                try:
                    ok, rc, stdout, stderr, out_size = xz_compress(
                        xz_path, inp, out, timeout_s=timeout_s, level=level, threads=threads
                    )
                except subprocess.TimeoutExpired:
                    ok, rc, stdout, stderr, out_size = False, -1, "", "TIMEOUT\n", None
                    errors += 1
                except Exception as e:
                    ok, rc, stdout, stderr, out_size = False, -1, "", f"ERROR: {e}\n", None
                    errors += 1

                orig_size = inp.stat().st_size if inp.exists() else -1
                cmd_str = f"{xz_path} -c -{level} -T{threads} {inp} > {out}"
                log_text = (
                    f"COMMAND: {cmd_str}\n"
                    f"RETURN_CODE: {rc}\n"
                    f"ORIGINAL_SIZE: {orig_size}\n"
                    f"COMPRESSED_SIZE: {out_size}\n"
                    f"COMPRESSED_LT_ORIGINAL: {ok}\n"
                    f"\n--- STDERR ---\n{stderr}\n"
                )
                log.write_text(log_text, encoding="utf-8", errors="ignore")

                if ok:
                    compressed += 1
                else:
                    if out.exists() and delete_noncompressed:
                        out.unlink()

            key = f"{gen}_{size}"
            results[key] = {"compressed_files": compressed, "total_files": count, "errors": errors}
            print(f"xz {key}: compressed={compressed}/{count}, errors={errors}")

    (RESULTS_DIR / "xz_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results

# ---------------------------------------------------------------------------
# ZSTD
# ---------------------------------------------------------------------------
def zstd_compress(
    zstd_path: Path,
    input_file: Path,
    output_file: Path,
    timeout_s: int,
    level: int = 3,
    threads: int = 0,
) -> Tuple[bool, int, str, str, Optional[int]]:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    if output_file.exists():
        output_file.unlink()

    args = [str(zstd_path), "-c", f"-{level}", f"-T{threads}", str(input_file)]

    try:
        with open(output_file, "wb") as f_out:
            proc = subprocess.run(
                args,
                stdout=f_out,
                stderr=subprocess.PIPE,
                text=False,
                timeout=timeout_s,
            )
    except FileNotFoundError:
        return False, -1, "", f"binary not found: {zstd_path}", None

    compressed_size = output_file.stat().st_size if output_file.exists() else None
    stderr = proc.stderr.decode("utf-8", errors="ignore") if proc.stderr else ""
    if proc.returncode != 0 or compressed_size is None:
        return False, proc.returncode, "", stderr, compressed_size

    return compressed_size < input_file.stat().st_size, proc.returncode, "", stderr, compressed_size

def run_zstd_suite(
    generators: List[str],
    sizes: List[int],
    count: int,
    zstd_path: Path,
    timeout_s: int,
    delete_noncompressed: bool,
    level: int,
    threads: int,
) -> Dict[str, Dict[str, int]]:
    results: Dict[str, Dict[str, int]] = {}
    out_root = RESULTS_DIR / "archivers" / "zstd"
    logs_root = RESULTS_DIR / "archivers" / "zstd_logs"
    out_root.mkdir(parents=True, exist_ok=True)
    logs_root.mkdir(parents=True, exist_ok=True)

    for gen in generators:
        for size in sizes:
            compressed = 0
            errors = 0
            for i in range(count):
                inp = TEST_DATA_DIR / gen / str(size) / f"file_{i:03d}.bin"
                out = out_root / gen / str(size) / f"file_{i:03d}.zst"
                log = logs_root / gen / str(size) / f"file_{i:03d}.log"
                log.parent.mkdir(parents=True, exist_ok=True)

                try:
                    ok, rc, stdout, stderr, out_size = zstd_compress(
                        zstd_path, inp, out, timeout_s=timeout_s, level=level, threads=threads
                    )
                except subprocess.TimeoutExpired:
                    ok, rc, stdout, stderr, out_size = False, -1, "", "TIMEOUT\n", None
                    errors += 1
                except Exception as e:
                    ok, rc, stdout, stderr, out_size = False, -1, "", f"ERROR: {e}\n", None
                    errors += 1

                orig_size = inp.stat().st_size if inp.exists() else -1
                cmd_str = f"{zstd_path} -c -{level} -T{threads} {inp} > {out}"
                log_text = (
                    f"COMMAND: {cmd_str}\n"
                    f"RETURN_CODE: {rc}\n"
                    f"ORIGINAL_SIZE: {orig_size}\n"
                    f"COMPRESSED_SIZE: {out_size}\n"
                    f"COMPRESSED_LT_ORIGINAL: {ok}\n"
                    f"\n--- STDERR ---\n{stderr}\n"
                )
                log.write_text(log_text, encoding="utf-8", errors="ignore")

                if ok:
                    compressed += 1
                else:
                    if out.exists() and delete_noncompressed:
                        out.unlink()

            key = f"{gen}_{size}"
            results[key] = {"compressed_files": compressed, "total_files": count, "errors": errors}
            print(f"zstd {key}: compressed={compressed}/{count}, errors={errors}")

    (RESULTS_DIR / "zstd_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results

# ---------------------------------------------------------------------------
def resolve_binary(path_str: str) -> Path:
    """Return absolute path to a binary, trying PATH and BASE_DIR if needed."""
    p = Path(path_str)
    if p.is_absolute():
        if p.exists():
            return p
        raise FileNotFoundError(f"Binary not found: {p}")

    # try PATH first
    which = shutil.which(path_str)
    if which:
        return Path(which)

    # try relative to BASE_DIR
    candidate = BASE_DIR / path_str
    if candidate.exists():
        return candidate
    output_file.parent.mkdir(parents=True, exist_ok=True)
    if output_file.exists():
        output_file.unlink()

    args = [str(zstd_path), "-c", f"-{level}", f"-T{threads}", str(input_file)]

    try:
        with open(output_file, "wb") as f_out:
            proc = subprocess.run(
                args,
                stdout=f_out,
                stderr=subprocess.PIPE,
                text=False,
                timeout=timeout_s,
            )
    except FileNotFoundError:
        return False, -1, "", f"binary not found: {zstd_path}", None

    compressed_size = output_file.stat().st_size if output_file.exists() else None
    stderr = proc.stderr.decode("utf-8", errors="ignore") if proc.stderr else ""
    if proc.returncode != 0 or compressed_size is None:
        return False, proc.returncode, "", stderr, compressed_size

    return compressed_size < input_file.stat().st_size, proc.returncode, "", stderr, compressed_size

def run_zstd_suite(
    generators: List[str],
    sizes: List[int],
    count: int,
    zstd_path: Path,
    timeout_s: int,
    delete_noncompressed: bool,
    level: int,
    threads: int,
) -> Dict[str, Dict[str, int]]:
    results: Dict[str, Dict[str, int]] = {}
    out_root = RESULTS_DIR / "archivers" / "zstd"
    logs_root = RESULTS_DIR / "archivers" / "zstd_logs"
    out_root.mkdir(parents=True, exist_ok=True)
    logs_root.mkdir(parents=True, exist_ok=True)

    for gen in generators:
        for size in sizes:
            compressed = 0
            errors = 0
            for i in range(count):
                inp = TEST_DATA_DIR / gen / str(size) / f"file_{i:03d}.bin"
                out = out_root / gen / str(size) / f"file_{i:03d}.zst"
                log = logs_root / gen / str(size) / f"file_{i:03d}.log"
                log.parent.mkdir(parents=True, exist_ok=True)

                try:
                    ok, rc, stdout, stderr, out_size = zstd_compress(
                        zstd_path, inp, out, timeout_s=timeout_s, level=level, threads=threads
                    )
                except subprocess.TimeoutExpired:
                    ok, rc, stdout, stderr, out_size = False, -1, "", "TIMEOUT\n", None
                    errors += 1
                except Exception as e:
                    ok, rc, stdout, stderr, out_size = False, -1, "", f"ERROR: {e}\n", None
                    errors += 1

                orig_size = inp.stat().st_size if inp.exists() else -1
                cmd_str = f"{zstd_path} -c -{level} -T{threads} {inp} > {out}"
                log_text = (
                    f"COMMAND: {cmd_str}\n"
                    f"RETURN_CODE: {rc}\n"
                    f"ORIGINAL_SIZE: {orig_size}\n"
                    f"COMPRESSED_SIZE: {out_size}\n"
                    f"COMPRESSED_LT_ORIGINAL: {ok}\n"
                    f"\n--- STDERR ---\n{stderr}\n"
                )
                log.write_text(log_text, encoding="utf-8", errors="ignore")

                if ok:
                    compressed += 1
                else:
                    if out.exists() and delete_noncompressed:
                        out.unlink()

            key = f"{gen}_{size}"
            results[key] = {"compressed_files": compressed, "total_files": count, "errors": errors}
            print(f"zstd {key}: compressed={compressed}/{count}, errors={errors}")

    (RESULTS_DIR / "zstd_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results

# ---------------------------------------------------------------------------
def resolve_binary(path_str: str) -> Path:
    """Return absolute path to a binary, trying PATH and BASE_DIR if needed."""
    p = Path(path_str)
    if p.is_absolute():
        if p.exists():
            return p
        raise FileNotFoundError(f"Binary not found: {p}")

    # try PATH first
    which = shutil.which(path_str)
    if which:
        return Path(which)

    # try relative to BASE_DIR
    candidate = BASE_DIR / path_str
    if candidate.exists():
        return candidate
raise FileNotFoundError(f"Binary not found in PATH or BASE_DIR: {path_str}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Test compression of generated files with gzip/xz/zstd")
    parser.add_argument("--archiver", choices=["gzip", "xz", "zstd"], default="gzip")
    parser.add_argument("--generators", default="lcg,rand,markov,urandom")
    parser.add_argument("--sizes", default="1KB,10KB,100KB,500KB,1MB")
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--timeout-s", type=int, default=3600, help="Per-file timeout for compression")
    parser.add_argument(
        "--delete-noncompressed",
        action="store_true",
        help="Delete output files when compressed size is not smaller",
    )

    # gzip
    parser.add_argument("--gzip-path", default="gzip", help="Path to gzip binary")
    parser.add_argument("--gzip-level", type=int, default=6, help="gzip compression level (1..9, default 6)")

    # xz
    parser.add_argument("--xz-path", default="xz", help="Path to xz binary")
    parser.add_argument("--xz-level", type=int, default=6, help="xz compression level (0..9, default 6)")
    parser.add_argument("--xz-threads", type=int, default=0, help="xz thread count (0=auto, default 0)")

    # zstd
    parser.add_argument("--zstd-path", default="zstd", help="Path to zstd binary")
    parser.add_argument("--zstd-level", type=int, default=3, help="zstd compression level (1..19, default 3)")
    parser.add_argument("--zstd-threads", type=int, default=0, help="zstd thread count (0=auto, default 0)")

    args = parser.parse_args()

    generators = parse_generators(args.generators)
    sizes = parse_sizes(args.sizes)

    if args.archiver == "gzip":
        gzip_path = resolve_binary(args.gzip_path)
        if not gzip_path.exists():
            raise FileNotFoundError(f"gzip binary not found: {gzip_path}")

        run_gzip_suite(
            generators=generators,
            sizes=sizes,
            count=args.count,
            gzip_path=gzip_path,
            timeout_s=args.timeout_s,
            delete_noncompressed=args.delete_noncompressed,
            level=args.gzip_level,
        )

    elif args.archiver == "xz":
        xz_path = resolve_binary(args.xz_path)
        if not xz_path.exists():
            raise FileNotFoundError(f"xz binary not found: {xz_path}")

        run_xz_suite(
            generators=generators,
            sizes=sizes,
            count=args.count,
            xz_path=xz_path,
            timeout_s=args.timeout_s,
            delete_noncompressed=args.delete_noncompressed,
            level=args.xz_level,
            threads=args.xz_threads,
        )

    elif args.archiver == "zstd":
        zstd_path = resolve_binary(args.zstd_path)
        if not zstd_path.exists():
            raise FileNotFoundError(f"zstd binary not found: {zstd_path}")

        run_zstd_suite(
            generators=generators,
            sizes=sizes,
            count=args.count,
            zstd_path=zstd_path,
            timeout_s=args.timeout_s,
            delete_noncompressed=args.delete_noncompressed,
            level=args.zstd_level,
            threads=args.zstd_threads,
        )
    else:
        raise ValueError(f"Unsupported archiver: {args.archiver}")

if name == "__main__":
    main()
