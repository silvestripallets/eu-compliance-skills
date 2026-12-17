# Path check after renames

Registers should cite ids. Where a column holds a file path, test the paths after any rename, move or restructure, and before relying on them.

## One-liner (Python 3.9+)
Replace `communications.csv` and `evidence_path` with your register and column.
```
python -c "import csv,os,sys;rows=list(csv.DictReader(open(sys.argv[1],encoding='utf-8',newline='')));bad=[r for r in rows if r.get(sys.argv[2]) and not os.path.exists(r[sys.argv[2]])];print('FAIL' if bad else 'PASS',len(bad),'missing of',len(rows));[print(' ',r[sys.argv[2]]) for r in bad];sys.exit(1 if bad else 0)" communications.csv evidence_path
```
Relative paths resolve from where you run it; run it from the project root.

## Rules
- A high share of missing paths after a rename means the rename was done before the references: stop, revert or fix before anything else relies on them.
- Fix by appending correction rows with the new path, never by editing old rows.
- Scripts must resolve folder names in one helper (one function), not by hard-coded paths in each script.
- Empty folders without a README are noise. Keep structure small; let it grow by rows, not by folders.
