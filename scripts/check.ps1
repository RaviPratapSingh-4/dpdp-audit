# Local equivalent of CI. Run from the repo root: .\scripts\check.ps1
python -m ruff check .
if ($LASTEXITCODE -ne 0) { exit 1 }
python -m pytest -q
exit $LASTEXITCODE
