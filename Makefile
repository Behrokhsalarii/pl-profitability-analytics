.PHONY: all pipeline test figures clean

all: pipeline test

pipeline:
	python scripts/run_pipeline.py

test:
	python -m pytest tests/ -q

figures:
	python scripts/make_figures.py

clean:
	rm -rf data/processed/* reports/report.md reports/figures/*.png
