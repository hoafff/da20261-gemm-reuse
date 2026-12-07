SHELL := /bin/sh
PY := python3 -B
RUN ?= build/$(shell date +%Y%m%d-%H%M%S)
# SymbiYosys changes directory. Anchor command-line paths, including those with spaces.
override RUN := $(if $(filter /%,$(firstword $(RUN))),$(RUN),$(CURDIR)/$(RUN))
JOBS ?= 2
WORKERS ?= 4
OCR_OPT ?= -Os
REFERENCE_BATCHES := 32 2 3 1
BATCHES ?= $(REFERENCE_BATCHES)
# Reject an invalid worker limit before any parallel regression target writes into RUN.
ifneq ($(filter regression,$(MAKECMDGOALS)),)
ifneq ($(shell $(PY) -c 'import sys; print(int(sys.argv[1]) > 0)' '$(subst ','"'"',$(JOBS))' 2>/dev/null),True)
$(error JOBS must be a positive integer)
endif
endif
.PHONY: help check audit lint blocks formal syn sky130-dot4 sdk-tests sdk-smoke ocr-tests ocr-build ocr-smoke ocr-full ocr-functional regression
.PHONY: _ocr-full-runs
.PHONY: compact-blocks compact-formal compact-syn compact-regression
help:
	@echo 'compact-layout      Whole-SoC floorplan, placement, CTS and global route; set SRAM_VIEWS and MAPPED_NETLIST'
	@echo 'compact-regression  Physical SRAM models, Compact native/DMA/SoC tests, packing proof and SS logic mapping'
	@echo 'Targets: check audit lint blocks formal syn sky130-dot4 sdk-tests sdk-smoke ocr-tests ocr-build ocr-smoke ocr-full ocr-functional regression'
	@echo 'RUN=/path/to/new-dir  JOBS=2 (positive, capped at 3 profiles)  WORKERS=4 (simulation workers)'
	@echo 'ocr-smoke       Run the first 32 images through all six modes.'
	@echo 'ocr-full        Run all 1797 images. M=1,2,3,32 must match the locked ELF, summary and cycle CSV.'
	@echo '                Other batch sizes get functional replay. Default BATCHES="32 2 3 1".'
	@echo 'ocr-functional  Run and replay all 1797 images at any M in 1..32, including with another compatible Clang on PATH.'
	@echo '                Example for Clang/LLD 19.1.7: make ocr-functional BATCHES=32 OCR_OPT=-Oz JOBS=4 RUN=/tmp/ocr-portable'
	@echo '                OCR_OPT selects -Os (reference default) or -Oz for the firmware. The linker enforces the stack reserve.'
	@echo '                FUNCTIONAL PASS checks dumps, labels, traffic and measured counters. MATCH requires the exact reference.'
	@echo 'compare only    python3 -B tools/compare_ocr.py --runs DIR --batches 2 32 --exact-reference'
	@echo '                Use --functional for replay at any M in 1..32. Supply the build and raw evidence.'
	@echo 'regression      check, audit, lint, blocks, formal, syn, sky130-dot4, SDK tests/smoke, OCR tests/full'
check:
	$(PY) tools/check_sources.py
audit:
	cd vendor/sky130-sram && sha256sum --strict --check --quiet SHA256SUMS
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
compact-blocks:
	$(PY) front-end/dv/tests/blocks.py --compact --out "$(RUN)/compact/blocks"
compact-formal:
	@mkdir -p "$(RUN)/compact/formal"
	cd front-end/formal && ../../tools/eda sby -d "$(RUN)/compact/formal/prove" compact_addr.sby prove
	cd front-end/formal && ../../tools/eda sby -d "$(RUN)/compact/formal/cover" compact_addr.sby cover
compact-syn:
	$(PY) back-end/syn/compact.py --out "$(RUN)/compact/syn"
compact-regression: check audit compact-blocks compact-formal compact-syn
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
sdk-tests:
	$(PY) -m unittest discover -v -s software/sdk/tests
sdk-smoke:
	$(PY) software/sdk/da20261.py run software/sdk/examples/gemm/main.c --out "$(RUN)/sdk" --cache "$(RUN)/sdk-cache"
ocr-tests:
	$(PY) -m unittest discover -v -s tools/tests
ocr-build:
	$(PY) software/apps/optdigits_mlp/build.py --out "$(RUN)/ocr-build" --jobs "$(JOBS)" --opt="$(OCR_OPT)"
ocr-smoke: ocr-build
	$(PY) front-end/dv/tests/ocr.py --suite smoke --build "$(RUN)/ocr-build" --out "$(RUN)/smoke" --workers $(WORKERS)
_ocr-full-runs: ocr-build
	@set -e; for m in $(BATCHES); do \
	  $(PY) front-end/dv/tests/ocr.py --suite full --batch-size $$m --build "$(RUN)/ocr-build" --out "$(RUN)/m$$m" --workers $(WORKERS); \
	done
ocr-full: _ocr-full-runs
	$(PY) tools/compare_ocr.py --runs "$(RUN)" --batches $(BATCHES) $(if $(filter-out $(REFERENCE_BATCHES),$(BATCHES)),,--exact-reference)
ocr-functional: _ocr-full-runs
	$(PY) tools/compare_ocr.py --runs "$(RUN)" --batches $(BATCHES) --functional
regression: check audit lint blocks formal syn sky130-dot4 sdk-tests sdk-smoke ocr-tests ocr-full

.PHONY: compact-layout
OPENROAD ?= openroad
LAYOUT_THROUGH ?= global_route
LAYOUT_THREADS ?= 1
LAYOUT_REPAIR ?= none
MAPPED_NETLIST ?= $(RUN)/compact/syn/r4_soc.v
compact-layout:
	$(PY) back-end/layout/compact.py --netlist "$(MAPPED_NETLIST)" --sram-views "$(SRAM_VIEWS)" --openroad "$(OPENROAD)" --threads "$(LAYOUT_THREADS)" --repair "$(LAYOUT_REPAIR)" --through "$(LAYOUT_THROUGH)" --out "$(RUN)/compact/layout"
