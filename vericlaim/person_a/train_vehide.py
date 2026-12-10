"""Fine-tune a small YOLO segmentation model on locally prepared VehiDE data."""

from __future__ import annotations

import argparse
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/vehide/processed/vehide.yaml"))
    parser.add_argument("--weights", default="yolo11n-seg.pt", help="Pretrained segmentation checkpoint")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--device", default=None, help="For example cpu, 0, or mps; default is auto")
    parser.add_argument("--project", type=Path, default=Path("runs/vehide"))
    args = parser.parse_args()
    if not args.data.is_file():
        parser.error(f"Dataset config missing: {args.data}. Run prepare_vehide.py first.")
    if args.epochs < 1 or args.imgsz < 32:
        parser.error("--epochs must be positive and --imgsz must be at least 32.")

    try:
        from ultralytics import YOLO
    except ImportError:
        parser.error("Install vision dependencies first: pip install -r requirements-vision.txt")

    model = YOLO(args.weights)
    options = {
        "data": str(args.data),
        "epochs": args.epochs,
        "imgsz": args.imgsz,
        "project": str(args.project),
        "name": "damage-segmentation",
        "exist_ok": True,
    }
    if args.device:
        options["device"] = args.device
    model.train(**options)
    print("Training finished. Set --image-model to the resulting weights/best.pt checkpoint.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
