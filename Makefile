# One command regenerates every number and figure: make all
PY := .venv/bin/python
export PYTHONPATH := src

.PHONY: need-data need-manual all data desk maersk serve open setup fetch stage distances analysis figures web test notebook clean

# from the committed data in data/processed/ and data/manual/
all: need-data analysis figures web test

# re-download every source and rebuild data/processed/ (needs network)
data: need-manual fetch stage distances maersk

# market prices from Yahoo Finance for private research: stored in data/yahoo/ and web/desk.json, never committed
desk:
	$(PY) -m cargospread.yahoo
	$(PY) -m cargospread.desk

maersk:
	$(PY) -m cargospread.maersk_ir

# refresh market prices if older than 6 hours, then open the terminal
open:
	$(PY) tools/open_terminal.py

# the terminal on http://127.0.0.1:8761, as it is
serve:
	cd web && python3 -m http.server 8761

setup:
	python3.12 -m venv .venv && $(PY) -m pip install -r requirements.txt

fetch:
	$(PY) -m cargospread.fetch

stage:
	$(PY) -m cargospread.parse_maersk
	$(PY) -m cargospread.stage

distances:
	$(PY) -m cargospread.places
	$(PY) -m cargospread.road
	$(PY) -m cargospread.searoute

analysis:
	$(PY) -m cargospread.analysis

figures:
	$(PY) -m cargospread.figures

web:
	$(PY) -m cargospread.export_web
	node web/parity.mjs

test:
	$(PY) -m pytest -q tests

notebook:
	$(PY) -m ipykernel install --sys-prefix --name cargospread --display-name "cargospread (.venv)" > /dev/null
	$(PY) notebooks/build_notebook.py
	cd notebooks && ../.venv/bin/python -m nbconvert --to notebook --execute --inplace \
	  --ExecutePreprocessor.kernel_name=cargospread --ExecutePreprocessor.timeout=600 walkthrough.ipynb

clean:
	rm -rf results/tables/* results/figures/* results/metrics.json

need-data:
	@test -f data/processed/fuel_quarters.csv || (echo "The datasets are not in this repository. Rebuild them with make data, or run the terminal without them: make serve"; exit 1)

need-manual:
	@test -f data/manual/freight_rates.csv || (echo "data/manual/ (quoted rates, surcharges, guidance and checkpoints) is missing; it ships with the repository."; exit 1)

# numbers quoted by the walkthrough guide (report/numbers.tex)
guide-numbers:
	$(PY) -m cargospread.texnumbers
