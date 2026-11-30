SHELL := /bin/sh
PY := python3 -B
RUN ?= build/$(shell date +%Y%m%d-%H%M%S)
# SymbiYosys changes directory. Anchor command-line paths, including those with spaces.
override RUN := $(if $(filter /%,$(firstword $(RUN))),$(RUN),$(CURDIR)/$(RUN))
JOBS ?= 2
WORKERS ?= 4
BATCHES ?= 32 2 3 1
.PHONY: help check audit lint blocks formal syn sky130-dot4 sdk-smoke ocr-build ocr-smoke ocr-full regression
help:
	@echo 'Targets: check audit lint blocks formal syn sky130-dot4 sdk-smoke ocr-build ocr-smoke ocr-full regression'
	@echo 'RUN=/path/to/new-dir JOBS=2 WORKERS=4 BATCHES="32 2 3 1"'
check:
	$(PY) tools/check_sources.py
audit:
	cd back-end/tech/sky130 && awk -F '\t' 'NR > 1 {print $$4 "  " $$1}' manifest.tsv | sha256sum --strict --check --quiet -
	cd reference/r4.5/spec/figures && sha256sum --check --quiet SHA256SUMS
	cd evidence/standalone && sha256sum --check --quiet SHA256SUMS
	$(PY) tools/audit_evidence.py
lint:
	@mkdir -p "$(RUN)/lint"
	@set -e; for row in 'base 0 0 0' 'reload 1 0 1' 'retain 1 1 1'; do \
	  set -- $$row; (cd front-end && ../tools/eda verilator --lint-only --assert --top-module r4_soc -Wall -Wno-fatal \
	    -GA_ONLY=$$2 -GRETAIN_A=$$3 -GDMA_E1=$$4 -f rtl/soc.f) > "$(RUN)/lint/$$1.log" 2>&1; \
	  echo "$$1 lint completed, diagnostics in $(RUN)/lint/$$1.log"; \
	done
blocks:
	$(PY) front-end/dv/tests/blocks.py --out "$(RUN)/blocks"
formal:
	@mkdir -p "$(RUN)/formal"
	cd front-end/formal && ../../tools/eda sby -d "$(RUN)/formal/prove" issuer_e2.sby prove
	cd front-end/formal && ../../tools/eda sby -d "$(RUN)/formal/cover" issuer_e2.sby cover
syn:
	@set -e; for profile in base reload retain; do \
	  $(PY) back-end/syn/structure.py --out "$(RUN)/syn/$$profile" --profile $$profile; \
	done
sky130-dot4:
	$(PY) back-end/syn/sky130_dot4.py --out "$(RUN)/sky130-dot4"
sdk-smoke:
	$(PY) software/sdk/da20261.py run software/sdk/examples/gemm/main.c --out "$(RUN)/sdk" --cache "$(RUN)/sdk-cache"
ocr-build:
	$(PY) software/apps/optdigits_mlp/build.py --out "$(RUN)/ocr-build" --jobs $(JOBS)
ocr-smoke: ocr-build
	$(PY) front-end/dv/tests/ocr.py --suite smoke --build "$(RUN)/ocr-build" --out "$(RUN)/smoke" --workers $(WORKERS)
ocr-full: ocr-build
	@set -e; for m in $(BATCHES); do \
	  $(PY) front-end/dv/tests/ocr.py --suite full --batch-size $$m --build "$(RUN)/ocr-build" --out "$(RUN)/m$$m" --workers $(WORKERS); \
	done
	$(PY) tools/compare_ocr.py --runs "$(RUN)" --batches $(BATCHES)
regression: check lint blocks formal syn sdk-smoke ocr-full
