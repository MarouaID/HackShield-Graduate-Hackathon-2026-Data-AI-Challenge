"""Convert VehiDE VIA polygon annotations into local YOLO segmentation files."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any


def _annotation_records(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict) and "_via_img_metadata" in payload:
        payload = payload["_via_img_metadata"]
    if isinstance(payload, dict):
        return [v for v in payload.values() if isinstance(v, dict) and "filename" in v]
    if isinstance(payload, list):
        return [v for v in payload if isinstance(v, dict) and "filename" in v]
    raise ValueError(f"Unsupported VIA annotation structure in {path}")


def _regions(record: dict[str, Any]) -> list[dict[str, Any]]:
    raw = record.get("regions", [])
    if isinstance(raw, dict):
        return [v for v in raw.values() if isinstance(v, dict)]
    if isinstance(raw, list):
        return [v for v in raw if isinstance(v, dict)]
    return []


def _label(region: dict[str, Any]) -> str | None:
    attributes = region.get("region_attributes", {})
    if isinstance(attributes, dict):
        for key, value in attributes.items():
            if isinstance(value, str) and value.strip().lower() in {"1", "true", "yes"}:
                return str(key).strip().lower().replace(" ", "_")
            if isinstance(value, str) and value.strip():
                return value.strip().lower().replace(" ", "_")
            if value is True or value == 1:
                return str(key).strip().lower().replace(" ", "_")
    return None


def _points(region: dict[str, Any]) -> list[tuple[float, float]] | None:
    shape = region.get("shape_attributes", {})
    if not isinstance(shape, dict) or shape.get("name") != "polygon":
        return None
    xs, ys = shape.get("all_points_x"), shape.get("all_points_y")
    if not isinstance(xs, list) or not isinstance(ys, list) or len(xs) != len(ys) or len(xs) < 3:
        return None
    try:
        return [(float(x), float(y)) for x, y in zip(xs, ys)]
    except (TypeError, ValueError):
        return None


def prepare(dataset_dir: Path, output_dir: Path) -> dict[str, int]:
    """Prepare train/val image and polygon labels; keep source files untouched."""
    image_dir = dataset_dir / "image"
    train_json = dataset_dir / "0Train_via_annos.json"
    val_json = dataset_dir / "0Val_via_annos.json"
    for path in (image_dir, train_json, val_json):
        if not path.exists():
            raise FileNotFoundError(f"Required VehiDE item not found: {path}")

    records_by_split = {
        "train": _annotation_records(train_json),
        "val": _annotation_records(val_json),
    }
    labels = sorted({
        label
        for records in records_by_split.values()
        for record in records
        for region in _regions(record)
        if (label := _label(region)) is not None and _points(region) is not None
    })
    if not labels:
        raise ValueError("No labeled VIA polygon regions found; inspect region_attributes in the dataset.")
    class_ids = {name: index for index, name in enumerate(labels)}
    counts = {"images": 0, "polygons": 0, "skipped_images": 0}

    for split, records in records_by_split.items():
        out_images = output_dir / "images" / split
        out_labels = output_dir / "labels" / split
        out_images.mkdir(parents=True, exist_ok=True)
        out_labels.mkdir(parents=True, exist_ok=True)
        for record in records:
            filename = Path(str(record["filename"])).name
            source_image = image_dir / filename
            if not source_image.is_file():
                counts["skipped_images"] += 1
                continue
            destination = out_images / filename
            if not destination.exists():
                shutil.copy2(source_image, destination)
            try:
                from PIL import Image
                with Image.open(source_image) as image:
                    width, height = image.size
            except Exception as exc:
                counts["skipped_images"] += 1
                destination.unlink(missing_ok=True)
                continue
            lines: list[str] = []
            for region in _regions(record):
                label = _label(region)
                points = _points(region)
                if label not in class_ids or points is None:
                    continue
                normalized = []
                for x, y in points:
                    normalized.extend((max(0.0, min(1.0, x / width)), max(0.0, min(1.0, y / height))))
                if len(normalized) >= 6:
                    lines.append(str(class_ids[label]) + " " + " ".join(f"{value:.6f}" for value in normalized))
            (out_labels / f"{source_image.stem}.txt").write_text("\n".join(lines), encoding="utf-8")
            counts["images"] += 1
            counts["polygons"] += len(lines)

    yaml_text = "\n".join([
        f"path: {output_dir.resolve().as_posix()}",
        "train: images/train",
        "val: images/val",
        "names:",
        *[f"  {index}: {label}" for label, index in class_ids.items()],
        "",
    ])
    (output_dir / "vehide.yaml").write_text(yaml_text, encoding="utf-8")
    (output_dir / "classes.json").write_text(json.dumps(class_ids, indent=2), encoding="utf-8")
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/vehide"))
    parser.add_argument("--output", type=Path, default=Path("data/vehide/processed"))
    args = parser.parse_args()
    try:
        counts = prepare(args.dataset, args.output)
    except (FileNotFoundError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(counts, indent=2))
    print(f"Dataset config: {args.output / 'vehide.yaml'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
