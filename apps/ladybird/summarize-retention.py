#!/usr/bin/env python3
"""Summarize process PSS from benchmark-rendering.py retention runs."""
import argparse
import csv
import json
from pathlib import Path
import sys

MEMORY_FIELDS = ("Pss", "Pss_Anon", "Pss_File", "Pss_Shmem", "Rss", "SwapPss")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+", type=Path)
    parser.add_argument("--csv", dest="csv_path", type=Path, help="Write per-process samples in KiB.")
    args = parser.parse_args()
    rows = []
    for path in args.logs:
        print(path.stem)
        with path.open() as log:
            for line in log:
                entry = json.loads(line)
                if entry["stage"] not in ("retention_baseline", "retention_after_close"):
                    continue
                sample = entry["value"]
                cycle = sample.get("cycle", 0)
                delay = sample.get("target_s", 0)
                elapsed = sample.get("elapsed_s", 0)
                details = []
                for proc in sample["processes"]:
                    memory = proc["memory_kib"]
                    rows.append([path.stem, cycle, delay, elapsed, proc["pid"], proc["start_ticks"],
                                 proc["name"], *(memory.get(key) for key in MEMORY_FIELDS)])
                    if proc["name"] in ("ladybird-gpu", "ladybird-render", "firefox", "GPU Process",
                                         "Isolated Web Co"):
                        details.append(f'{proc["name"]}#{proc["pid"]} {memory["Pss"] / 1024:.1f}')
                print(f'  {cycle:2d} / {delay:3d} s   {sample["total_pss_kib"] / 1024:6.1f} MiB'
                      f'   {", ".join(details)}')
    if args.csv_path:
        with args.csv_path.open("w", newline="") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(["workload", "cycle", "target_s", "elapsed_s", "pid", "start_ticks", "process",
                             *(f"{field}_KiB" for field in MEMORY_FIELDS)])
            writer.writerows(rows)
    if not rows:
        sys.exit("No retention samples found.")


if __name__ == "__main__":
    main()
