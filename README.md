# HDF-MFA: corrected Table 2 results on HRCDS and S2DS

This release documents the numerical corrections to the original same-SAM/CPS component comparison. It contains all 48 evaluated runs: two datasets, two labeled fractions, four models and three labeled splits (seeds 42, 123 and 2024). All scores below are test-set percentages. SD is the sample standard deviation across the three splits.

## Corrected HDF-MFA rows

| Dataset | Labels | Submitted mIoU | Corrected mIoU ± SD | Crack | Spalling | Corrosion | Exposed rebar | Gain over Base (points) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| HRCDS | 10% | 79.81 | 74.69 ± 4.48 | 74.39 | 91.21 | 69.82 | 63.35 | +0.06 |
| HRCDS | 25% | 83.93 | 81.63 ± 2.03 | 81.23 | 92.06 | 79.91 | 73.32 | +9.52 |
| S2DS | 10% | 66.69 | 66.69 ± 2.33 | 48.20 | 82.91 | 68.97 | — | +4.89 |
| S2DS | 25% | 68.79 | 68.00 ± 0.77 | 45.29 | 84.94 | 73.77 | — | +1.30 |

In the submitted 25% rows, the mIoUs of 83.93 and 68.79 both came from seed 123. The HRCDS spalling entry came from seed 2024. The S2DS crack, spalling and corrosion entries came from seeds 2024, 42 and 123, respectively. The HRCDS 10% row reported seed 2024. Each corrected row uses all three splits for every class and for mIoU. At 25% labels, the validation-selected HDF-MFA epochs in seed order 42/123/2024 were 35/40/40 for HRCDS and 35/50/40 for S2DS. [Results by seed](tables/by_seed.csv)

On HRCDS at 10% labels the full model and Base differ by 0.06 points. At 25% labels the same comparison gives a 9.52-point gain. On S2DS at 25% labels, adding MFA to HDF changes crack, spalling and corrosion IoU by −2.70, −0.38 and +1.39 points. The mean falls from 68.56 to 68.00 (−0.56 points). Differences use unrounded run scores. [All 16 Table 2 rows](tables/table2.csv) · [Paired differences](tables/paired_changes.csv)

The HRCDS baseline corrosion IoU falls from 72.57 at 10% labels to 54.13 at 25%. False positives on the 85 corrosion-negative test images increase from 28,956 to 454,143 at seed 123 and from 14,178 to 331,366 at seed 2024. At seed 42 they decrease from 90,868 to 26,122. These counts locate the errors. The training cause remains open. [Baseline corrosion counts](tables/hrcds_base_corrosion.csv)

## Verify the tables

From the directory containing this README, run the following command with Python 3.8 or later. It uses only the standard library and reads the three CSVs in `data/`. The default command checks every cell of the four released tables. To write a fresh copy, run `python reproduce.py --output rebuilt`.

```shell
python reproduce.py
```

1. **Select the checkpoint.** Within each dataset, labeled fraction, method and seed, compute the unweighted mean of the validation class IoUs at epochs 5, 10, …, 50. Keep the earliest checkpoint unless a later score exceeds it by more than 1e−8 (scores on the 0–1 scale). Verify its epoch against the checkpoint index.
2. **Compute test IoU.** Sum TP, FP and FN across all test images for each class, then compute class IoU and take the unweighted mean across classes. HRCDS uses 100 test images and four classes. Its archived evaluator adds 1e−6 to numerator and denominator. S2DS uses 93 test images and three classes, excludes ignored pixels, and computes TP / max(TP + FP + FN, 1). S2DS uses independent binary channels. An empty exposed-rebar cell indicates that this class is outside the S2DS evaluation.
3. **Combine splits.** Average the three unrounded run scores with equal weight. For paired differences, subtract within each seed before averaging. The summary reports percentages and differences in percentage points, rounded only for display.

## Input records

| File | Contents |
| --- | --- |
| [Checkpoint index](data/checkpoints.csv) | 48 validation-selected epochs, checkpoint filenames and SHA-256 hashes of each local weight file and its original evaluation record |
| [Validation scores](data/validation.csv) | 480 validation visits with per-class IoU on a 0–1 scale |
| [Test counts](data/test_counts.csv) | 16,296 image-by-class records with integer TP, FP and FN for the selected checkpoints |

The public inputs are tabular extracts of the archived evaluations. The script reproduces the reported metrics from those counts. The checkpoint hashes identify the weights used in the original runs.
