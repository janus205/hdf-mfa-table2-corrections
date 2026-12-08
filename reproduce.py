"""Recompute the Table 2 correction using only the published CSVs and Python 3."""
import argparse
import csv
from collections import defaultdict
from itertools import product
from math import isfinite
from pathlib import Path
from statistics import mean, stdev

ROOT = Path(__file__).resolve().parent
CLASSES = {
    "HRCDS": ("crack", "spalling", "corrosion", "exposed_rebar"),
    "S2DS": ("crack", "spalling", "corrosion"),
}
ALL_CLASSES = CLASSES["HRCDS"]
METHODS = ("Base", "MFA", "HDF", "HDF-MFA")
SEEDS = (42, 123, 2024)
KEY = ["dataset", "labels_pct", "method", "seed"]


def load_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def run_key(row):
    return row["dataset"], int(row["labels_pct"]), row["method"], int(row["seed"])


def validation_selection(dataset, rows):
    epochs = sorted(rows, key=lambda row: int(row["epoch"]))
    if [int(row["epoch"]) for row in epochs] != list(range(5, 51, 5)):
        raise ValueError("Expected ten validation visits at epochs 5 through 50")
    best_score, best_epoch = -1, None
    for row in epochs:
        scores = [float(row[c]) for c in CLASSES[dataset]]
        if not all(isfinite(v) and 0 <= v <= 1 for v in scores):
            raise ValueError("Invalid validation IoU")
        score = mean(scores)
        if score > best_score + 1e-8:
            best_score, best_epoch = score, int(row["epoch"])
    return best_epoch, best_score


def score_test(dataset, rows):
    counts = {c: [0, 0, 0] for c in CLASSES[dataset]}
    targets = {}
    corrosion = dict(absent_images=0, fp_on_absent_images=0)
    for row in rows:
        image, cls = row["test_image_id"], row["class"]
        tp, fp, fn = (int(row[k]) for k in ("tp", "fp", "fn"))
        if (image, cls) in targets or min(tp, fp, fn) < 0:
            raise ValueError(f"Invalid or repeated counts: {image}, {cls}")
        targets[image, cls] = tp + fn
        totals = counts[cls]
        totals[0] += tp
        totals[1] += fp
        totals[2] += fn
        if cls == "corrosion" and tp + fn == 0:
            corrosion["absent_images"] += 1
            corrosion["fp_on_absent_images"] += fp
    names = {image for image, cls in targets}
    n_images = {"HRCDS": 100, "S2DS": 93}[dataset]
    if len(names) != n_images or len(targets) != n_images * len(counts):
        raise ValueError("Incomplete image/class grid")
    scores = {}
    for cls, (tp, fp, fn) in counts.items():
        union = tp + fp + fn
        if dataset == "HRCDS":
            scores[cls] = (tp + 1e-6) / (union + 1e-6)
        else:
            scores[cls] = tp / max(union, 1)
    scores["miou"] = mean(scores.values())
    corrosion["tp"], corrosion["fp"], corrosion["fn"] = counts["corrosion"]
    return scores, targets, corrosion


def table_rows():
    keys = list(product(CLASSES, (10, 25), METHODS, SEEDS))
    records = load_csv(ROOT / "data/checkpoints.csv")
    checkpoints = {run_key(row): row for row in records}
    validation = defaultdict(list)
    for row in load_csv(ROOT / "data/validation.csv"):
        validation[run_key(row)].append(row)
    test = defaultdict(list)
    for row in load_csv(ROOT / "data/test_counts.csv"):
        test[run_key(row)].append(row)
    if len(records) != len(keys) or any(set(group) != set(keys) for group in (checkpoints, validation, test)):
        raise ValueError("Expected the same 48 runs in each input")

    scores = {}
    support_by_dataset = {}
    by_seed, baseline_errors = [], []
    for key in keys:
        dataset, pct, method, seed = key
        epoch, val = validation_selection(dataset, validation[key])
        if epoch != int(checkpoints[key]["selected_epoch"]):
            raise ValueError(f"Validation selection disagrees with checkpoint index: {key}")
        values, support, errors = score_test(dataset, test[key])
        if support_by_dataset.setdefault(dataset, support) != support:
            raise ValueError(f"Test IDs or ground-truth supports differ: {key}")
        scores[key] = values
        by_seed.append([*key, epoch, f"{100*val:.6f}",
                        *[f"{100*values[c]:.6f}" if c in values else "" for c in ALL_CLASSES],
                        f"{100*values['miou']:.6f}"])
        if dataset == "HRCDS" and method == "Base":
            baseline_errors.append([pct, seed, f"{100*values['corrosion']:.6f}",
                                    *[errors[k] for k in ("tp", "fp", "fn", "absent_images", "fp_on_absent_images")]])

    groups, comparisons = [], []
    for dataset, pct, method in product(CLASSES, (10, 25), METHODS):
        runs = [scores[dataset, pct, method, s] for s in SEEDS]
        group = [dataset, pct, method]
        for c in ALL_CLASSES:
            group.append(f"{100*mean(r[c] for r in runs):.2f}" if c in CLASSES[dataset] else "")
        miou = [100*r["miou"] for r in runs]
        groups.append([*group, f"{mean(miou):.2f}", f"{stdev(miou):.2f}"])
        if method != "HDF-MFA":
            continue
        for reference in ("Base", "HDF"):
            controls = [scores[dataset, pct, reference, s] for s in SEEDS]
            differences = [100*(r["miou"] - b["miou"]) for r, b in zip(runs, controls)]
            class_deltas = [
                f"{100*mean(r[c]-b[c] for r, b in zip(runs, controls)):.2f}"
                if c in CLASSES[dataset] else "" for c in ALL_CLASSES]
            comparisons.append([dataset, pct, f"HDF-MFA minus {reference}",
                                *[f"{v:.2f}" for v in differences], f"{mean(differences):.2f}", *class_deltas])

    return {
        "table2.csv": (KEY[:3] + [*ALL_CLASSES, "miou_mean_pct", "miou_sd_pct"], groups),
        "by_seed.csv": (KEY + ["selected_epoch", "validation_miou_pct", *ALL_CLASSES, "test_miou_pct"], by_seed),
        "paired_changes.csv": (["dataset", "labels_pct", "contrast", *[f"miou_seed_{s}_pp" for s in SEEDS],
                                "miou_mean_pp", *[c + "_mean_pp" for c in ALL_CLASSES]], comparisons),
        "hrcds_base_corrosion.csv": (["labels_pct", "seed", "corrosion_iou_pct", "tp", "fp", "fn",
                                      "absent_images", "fp_on_absent_images"], baseline_errors),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write recomputed tables here. Default: verify the released tables.")
    target = parser.parse_args().output
    for name, (header, rows) in table_rows().items():
        if target is None:
            path = ROOT / "tables" / name
            with path.open(encoding="utf-8", newline="") as stream:
                actual = list(csv.reader(stream))
            expected = [header] + [[str(cell) for cell in row] for row in rows]
            if actual != expected:
                raise SystemExit(f"Mismatch: {name}")
            print(f"Verified {name} ({len(rows)} rows)")
        else:
            target.mkdir(parents=True, exist_ok=True)
            with (target / name).open("w", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(header)
                writer.writerows(rows)


if __name__ == "__main__":
    main()
