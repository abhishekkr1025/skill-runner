"""Phase 1: run one listing item through the skill pipeline, for one or more models.

Examples:
    python run_one.py --listing samples/listing.txt --index 1
    python run_one.py --listing samples/listing.txt --index 1 \
        --models qwen2.5:7b-instruct-q4_K_M,qwen2.5:14b-instruct-q4_K_M
"""
import argparse
from pathlib import Path

from config import DEFAULT_MODEL, OUTPUT_DIR
from parse_listing import parse_listing
from pipeline import run_item


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--listing", required=True)
    parser.add_argument("--index", type=int, default=1, help="1-based item number")
    parser.add_argument("--skill", default="cliq-news-articles")
    parser.add_argument("--models", default=DEFAULT_MODEL, help="comma-separated Ollama models")
    parser.add_argument("--mode", choices=["national", "ncr"], default="national")
    args = parser.parse_args()

    items = parse_listing(Path(args.listing).read_text(encoding="utf-8"))
    print(f"Parsed {len(items)} items")
    matches = [i for i in items if i["index"] == args.index]
    if not matches:
        raise SystemExit(f"No item {args.index}")
    item = matches[0]

    for model in args.models.split(","):
        model = model.strip()
        out_dir = OUTPUT_DIR / model.replace(":", "_").replace("/", "_")
        print(f"\n=== {model} ===")
        result = run_item(item, args.skill, model, mode=args.mode, out_dir=out_dir)
        print(result)


if __name__ == "__main__":
    main()
