PYTHON ?= python3
PROSPECTOR_PYTHON ?= .venv-prospector/bin/python
ANALYSIS_OUTPUT ?= .analysis-results
LATEX_ANALYSIS_OUTPUT ?= .latex-analysis-results


.PHONY: static-analysis static-analysis-strict latex-analysis latex-analysis-strict shellcheck check contracts lint test simulations library report-template proof-reports report-books simulation-reports
check: library report-template contracts lint test static-analysis latex-analysis

contracts:
	$(PYTHON) verification/check_contract_coverage.py

lint:
	$(PYTHON) verification/check_static_lint.py

static-analysis: shellcheck
	bash scripts/check_python_analysis.sh "$(PYTHON)" "$(PROSPECTOR_PYTHON)" "$(ANALYSIS_OUTPUT)" baseline

static-analysis-strict: shellcheck
	bash scripts/check_python_analysis.sh "$(PYTHON)" "$(PROSPECTOR_PYTHON)" "$(ANALYSIS_OUTPUT)" strict

# Keep LaTeX diagnostics independent of the existing Python baseline.
latex-analysis: report-template
	bash scripts/check_latex_analysis.sh "$(LATEX_ANALYSIS_OUTPUT)" baseline

latex-analysis-strict: report-template
	bash scripts/check_latex_analysis.sh "$(LATEX_ANALYSIS_OUTPUT)" strict

test:
	$(PYTHON) -m pytest -q tests

shellcheck:
	command -v shellcheck
	git ls-files -z '*.sh' | xargs -0 -r shellcheck --severity=warning

report-template: shellcheck
	bash scripts/check_report_template.sh

library: shellcheck
	bash scripts/check_library_layout.sh "$(PYTHON)"

simulations:
	$(PYTHON) -m reporting.simulate --pdf

proof-reports:
	$(PYTHON) -m reporting.rebuild_proofs

report-books: proof-reports

simulation-reports:
	$(PYTHON) -m reporting.rebuild_proofs --simulations-only
