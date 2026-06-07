# Question 2 Solution

Interest rate curve construction, swap pricing, and analytical risk allocation.

## Files

| File | Purpose |
|------|---------|
| `solution.cpp` | Main C++ submission entry point |
| `tenor.h` | Tenor/frequency parsing, day-count |
| `types.h` | Data structures |
| `io.h` | Input.csv / Output.csv I/O |
| `curve.h` | Curve bootstrap and interpolation |
| `swap.h` | Swap pricing |
| `risk.h` | Analytical risk sensitivities |
| `validate.py` | Python reference / cross-check |
| `Input.csv` | Problem input |
| `Output.csv` | Generated results |
| `documentation.docx` | Approach and assumptions |

## Build & Run

```bash
clang++ -std=c++17 -o solution solution.cpp
./solution
```

Requires `Input.csv` in the working directory. Headers use `#ifndef` include guards (no `#pragma once`). Output.csv is written with full double precision for automated grading.

## Validate (optional)

```bash
python validate.py
```

## Output format (17 rows x 4 columns)

- Row 1: Q1 DF(784) — Cash/Lin, Cash/AQ, Swap/Lin, Swap/AQ
- Row 2: Q2.1 Present Value
- Row 3: Q2.1 Par-swap rate
- Rows 4–17: Q2.2 risk vectors (14 pillars)
