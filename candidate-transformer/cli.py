from __future__ import annotations

import argparse
import json
import logging
import sys

from transformer.pipeline import run_pipeline, write_profiles


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Multi-source candidate data transformer")
    parser.add_argument("--csv", required=True, help="Path to recruiter CSV export")
    parser.add_argument("--linkedin", required=True, help="Path to LinkedIn JSON snapshot")
    parser.add_argument("--config", required=True, help="Path to projection config JSON")
    parser.add_argument("--output", required=True, help="Output JSON path, or '-' to print JSON to stdout")
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(message)s")
    args = parse_args()
    result = run_pipeline(args.csv, args.linkedin, args.config)
    try:
        if args.output == "-":
            print(json.dumps(result.profiles, indent=2, sort_keys=True))
        else:
            write_profiles(result.profiles, args.output)
    except OSError as exc:
        logging.error("Could not write output to %s: %s", args.output, exc)
        if getattr(exc, "errno", None) == 28:
            logging.error("The target drive is out of free space. Free space, choose another drive, or use --output - to print JSON to stdout.")
        return 2
    for warning in result.warnings:
        logging.warning(json.dumps(warning.as_dict(), sort_keys=True))
    print(result.summary(), file=sys.stderr if args.output == "-" else sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
