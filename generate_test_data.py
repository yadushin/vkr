#!/usr/bin/env python3
"""
Генератор тестовых бинарных файлов для RNG‑исследований.
Использует C‑реализации генераторов: LCG, PCG32, xoshiro256**, ChaCha8.
Каждый генератор принимает количество бит, выходной файл и опциональный seed.
"""

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Dict, List

# ---------------------------------------------------------------------------
# Конфигурация
# ---------------------------------------------------------------------------
DEFAULT_GENERATORS = ["lcg", "pcg32", "xoshiro256", "chacha8"]
DEFAULT_COUNT = 100
TEST_DATA_DIR = Path("test_data")

# Имена исходных C‑файлов (без расширения .c) и соответствующие исполняемые файлы
C_SOURCE_MAP: Dict[str, str] = {
    "lcg":          "lcg_gen",
    "pcg32":        "pcg32_gen",
    "xoshiro256":   "xoshiro256_gen",
    "chacha8":      "chacha8_gen",
}

# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------
def parse_sizes(size_string: str) -> List[int]:
    """Преобразует строку вида '1KB,10KB,1MB' в список размеров в байтах."""
    sizes = []
    for s in size_string.split(","):
        s = s.strip().upper()
        if s.endswith("KB"):
            sizes.append(int(s[:-2]) * 1024)
        elif s.endswith("MB"):
            sizes.append(int(s[:-2]) * 1024 * 1024)
        elif s.endswith("GB"):
            sizes.append(int(s[:-2]) * 1024 * 1024 * 1024)
        else:
            sizes.append(int(s))
    return sizes

def parse_generators(gen_string: str) -> List[str]:
    """Разбирает список генераторов, разделённых запятыми."""
    return [g.strip().lower() for g in gen_string.split(",") if g.strip()]

def ensure_dirs(generators: List[str], sizes: List[int]) -> None:
    """Создаёт выходные каталоги для каждой комбинации генератора и размера."""
    for gen in generators:
        for size in sizes:
            (TEST_DATA_DIR / gen / str(size)).mkdir(parents=True, exist_ok=True)

def compile_c_generators(generators: List[str], cc: str, source_dir: Path) -> None:
    """
    Компилирует необходимые C‑файлы в исполняемые файлы.
    Исходники ищутся в source_dir, бинарники создаются там же.
    """
    compiled = set()
    for gen in generators:
        if gen in C_SOURCE_MAP and gen not in compiled:
            src_file = source_dir / f"{C_SOURCE_MAP[gen]}.c"
            bin_file = source_dir / C_SOURCE_MAP[gen]
            if not src_file.exists():
                raise FileNotFoundError(f"Исходный файл не найден: {src_file}")
            cmd = [cc, "-O2", "-o", str(bin_file), str(src_file)]
            print(f"Компиляция: {' '.join(cmd)}")
            subprocess.run(cmd, check=True)
            compiled.add(gen)

def generate_one_file(
    gen: str, size_bytes: int, index: int, seed: int, skip_existing: bool, binary_dir: Path
) -> None:
    """
    Генерирует один бинарный файл размером size_bytes байт,
    используя скомпилированный генератор gen.
    """
    out_dir = TEST_DATA_DIR / gen / str(size_bytes)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"file_{index:03d}.bin"

    if skip_existing and out_file.exists():
        return

    # Количество бит для генератора (size_bytes * 8)
    bits = size_bytes * 8
    exe = binary_dir / C_SOURCE_MAP[gen]
    if not exe.exists():
        raise FileNotFoundError(f"Исполняемый файл не найден: {exe}")
    # Запуск: generator <bits> <output_file> [seed]
    cmd = [str(exe), str(bits), str(out_file), str(seed)]
    subprocess.run(cmd, check=True)

def generate_data(
    generators: List[str],
    sizes: List[int],
    count: int,
    skip_existing: bool,
    binary_dir: Path,
) -> None:
    """Главный цикл генерации данных."""
    for gen in generators:
        for size in sizes:
            for i in range(count):
                # Детерминированный seed на основе (генератор, размер, индекс)
                seed = hash((gen, size, i)) & 0xFFFFFFFF
                generate_one_file(gen, size, i, seed, skip_existing, binary_dir)
    print(f"Сгенерировано {count} файлов для {gen} / {size} байт")

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="Генерация тестовых данных (LCG, PCG32, xoshiro256**, ChaCha8)")
    parser.add_argument(
        "--generators",
        default=",".join(DEFAULT_GENERATORS),
        help=f"Список генераторов через запятую (по умолчанию: {','.join(DEFAULT_GENERATORS)})",
    )
    parser.add_argument(
        "--sizes",
        default="1KB,10KB,100KB,500KB,1MB",
        help="Размеры файлов (например: 1KB,10KB,1MB)",
    )
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT, help="Количество файлов на каждый размер")
    parser.add_argument("--skip-existing", action="store_true", help="Пропускать уже существующие файлы")
    parser.add_argument("--cc", default="gcc", help="C-компилятор (по умолчанию: gcc)")
    parser.add_argument("--source-dir", default=".", help="Каталог с исходными .c файлами генераторов")
    args = parser.parse_args()

    generators = parse_generators(args.generators)
    sizes = parse_sizes(args.sizes)

    # Проверка допустимых генераторов
    for gen in generators:
        if gen not in C_SOURCE_MAP:
            print(f"Ошибка: неизвестный генератор '{gen}'. Допустимые: {list(C_SOURCE_MAP.keys())}", file=sys.stderr)
            sys.exit(1)

    source_dir = Path(args.source_dir).resolve()
    ensure_dirs(generators, sizes)
    compile_c_generators(generators, args.cc, source_dir)
    generate_data(generators, sizes, args.count, args.skip_existing, source_dir)

if name == "__main__":
    main()


