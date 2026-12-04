# Wikimedia bot detection with Apache Spark -- three stages, one codebase.
#
#   Stage 1  Assignment 2       Spark foundations          src/stage1_spark/
#   Stage 2  End-Sem Project    ML on Stage 1's table      src/stage2_ml/
#   Stage 3  Combined           live bot classifier        src/stage3_live/
#
# `make help` lists every target, grouped by stage.

SHELL := /bin/bash
PY    := .venv/bin/python
RUN   := source env.sh && $(PY) -u

# src/ is the package root, so the stage packages import each other cleanly.
export PYTHONPATH := $(CURDIR)/src

# PDF export: prefer the LibreOffice install known to work here, else any
# `soffice` on PATH. With neither, PDF steps are skipped and the .docx/.pptx
# are still built.
SOFFICE ?= $(firstword $(wildcard /opt/libreoffice*/program/soffice) $(shell command -v soffice 2>/dev/null))
define to_pdf
	@if [ -n "$(SOFFICE)" ]; then \
	  $(SOFFICE) --headless --convert-to pdf --outdir reports $(1) >/dev/null 2>&1 \
	    && echo "  pdf: $(1:.docx=.pdf)" | sed 's/\.pptx/.pdf/' ; \
	else echo "  (no LibreOffice found: skipped PDF for $(1))"; fi
endef

.PHONY: help all smoke ingest prepare rdd sql streaming stream \
        features classify cluster tune figures timings \
        live-train live-calibrate live-demo live-demo-offline \
        diagrams report ppt report-a2 ppt-a2 ppt-project ppt-rubric ppt-sample docs clean-derived

help:
	@awk 'BEGIN{FS=":.*## "} \
	  /^##@/ {printf "\n\033[1m%s\033[0m\n", substr($$0,5)} \
	  /^[a-zA-Z0-9_.\/-]+:.*## / {printf "  \033[36m%-22s\033[0m %s\n",$$1,$$2}' $(MAKEFILE_LIST)

##@ Setup
data/raw/simplewiki.all-time.tsv.bz2: ## download the Wikimedia dump (951 MB)
	mkdir -p data/raw && curl -L --retry 3 -o $@ \
	  https://dumps.wikimedia.org/other/mediawiki_history/2026-10/simplewiki/2026-10.simplewiki.all-time.tsv.bz2

smoke: ## Stage 1 -> Stage 2 on 49k real rows, ~1 min: run this first
	$(RUN) tests/smoke_test.py

all: ## full pipeline: Stage 1 ingest/prepare, then all of Stage 2 (~55 min)
	$(RUN) src/run_all.py

##@ Stage 1 · Assignment 2 — Spark foundations  (src/stage1_spark/)
ingest: ## bz2 TSV -> Parquet
	$(RUN) src/run_all.py --only ingest
prepare: ## clean, dedup, impute, label, null guard
	$(RUN) src/run_all.py --only prepare
rdd: ## Part B: RDD transformations + cross-API output validation
	$(RUN) src/stage1_spark/rdd_processing.py
sql: ## Part C: DataFrame API vs Spark SQL
	$(RUN) src/stage1_spark/sql_analytics.py
streaming: ## Part E: Structured Streaming, 20 micro-batches of 10k
	$(RUN) src/stage1_spark/structured_streaming.py --batches 20 --rows 10000
stream: ## capture 2 min of the live Wikimedia feed to data/raw/live.jsonl
	$(RUN) src/stage1_spark/stream_collector.py --minutes 2

##@ Stage 2 · End-Sem Project — ML on Stage 1's table  (src/stage2_ml/)
features: ## 35 behavioural features + TF-IDF -> SVD
	$(RUN) src/run_all.py --only features
classify: ## LR / RF / GBT under an actor-disjoint split
	$(RUN) src/run_all.py --only classification
cluster: ## KMeans / BisectingKMeans / GaussianMixture, k = 2..8
	$(RUN) src/run_all.py --only clustering
tune: ## CrossValidator + ParamGridBuilder on the winning model (~12 min)
	$(RUN) src/stage2_ml/tuning.py
figures: ## evaluation charts and tables
	$(RUN) src/run_all.py --only figures
timings: ## collect measured execution times from the run logs
	$(PY) -u src/reporting/collect_timings.py

##@ Stage 3 · Combined — live bot classifier  (src/stage3_live/)
live-train: ## train + save the live-servable model (~6 min)
	$(RUN) src/stage3_live/train.py
live-calibrate: ## choose the decision threshold on a labelled live sample
	$(RUN) src/stage3_live/calibrate.py
live-demo: ## THE DEMO: dashboard at http://127.0.0.1:8765 (needs internet)
	$(RUN) src/stage3_live/demo.py --minutes 3
live-demo-offline: ## same demo from a saved capture: no internet needed
	$(RUN) src/stage3_live/demo.py --replay --minutes 3

##@ Documents — all built from reports/metrics/*.json  (src/reporting/)
diagrams: ## architecture, workflow and stage-progression figures
	$(RUN) src/reporting/make_diagrams.py
report: ## end-sem report (.docx + .pdf)
	node src/reporting/make_report_endsem.js
	@zip -d reports/MMDS_EndSem_Report.docx '*/' >/dev/null 2>&1 || true
	$(call to_pdf,reports/MMDS_EndSem_Report.docx)
ppt: ## end-sem deck (.pptx + .pdf)
	$(RUN) src/reporting/make_ppt_endsem.py
	$(call to_pdf,reports/MMDS_EndSem_Wikimedia_Bot_Detection.pptx)
report-a2: ## Assignment 2 report (.docx + .pdf)
	node src/reporting/make_report_a2.js
	@zip -d reports/Assignment2_Spark_Report.docx '*/' >/dev/null 2>&1 || true
	$(call to_pdf,reports/Assignment2_Spark_Report.docx)
ppt-a2: ## Assignment 2 deck (.pptx + .pdf)
	$(RUN) src/reporting/make_ppt_a2.py
	$(call to_pdf,reports/Assignment2_Spark_Analytics.pptx)
ppt-project: ## whole-project story deck, all three stages (.pptx + .pdf)
	$(RUN) src/reporting/make_ppt_project.py
	$(call to_pdf,reports/Wikimedia_Bot_Detection_Full_Project.pptx)
ppt-rubric: ## plain rubric-ordered end-sem deck, Phases 1-7 (.pptx + .pdf)
	$(RUN) src/reporting/make_ppt_rubric.py
	$(call to_pdf,reports/EndSem_Rubric_Deck.pptx)
ppt-sample: ## end-sem deck in the department's sample format, with run screenshots
	$(RUN) src/reporting/make_output_images.py
	$(RUN) src/reporting/make_ppt_sample.py
	$(call to_pdf,reports/EndSem_Bot_Detection_Sample_Format.pptx)
docs: diagrams report ppt report-a2 ppt-a2 ppt-project ppt-rubric ppt-sample ## rebuild every figure, report and deck

##@ Housekeeping
clean-derived: ## DELETE processed data AND committed metrics/figures (needs `make all` after)
	rm -rf data/parquet data/features data/_smoke reports/figures/* reports/metrics/*
