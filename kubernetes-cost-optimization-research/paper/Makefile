BUILD := manuscript/.build
RESULTS := ../experiments/one-report-google2019/results
FUNNELS := $(foreach c,a b c d e f g h,$(RESULTS)/funnel-local/$(c)/funnel.csv)
SUMMARY ?= $(RESULTS)/confirm/summary.json

.PHONY: manuscript funnel figures FORCE
manuscript: funnel figures
	@cd manuscript && export BIBINPUTS="$(CURDIR):$$BIBINPUTS:" && \
	if command -v latexmk >/dev/null 2>&1; then \
		latexmk -pdf -halt-on-error -interaction=nonstopmode -outdir=.build main.tex; \
	else \
		pdflatex -halt-on-error -output-directory=.build main.tex && \
		(cd .build && bibtex main) && \
		pdflatex -halt-on-error -output-directory=.build main.tex && \
		pdflatex -halt-on-error -output-directory=.build main.tex; \
	fi
	@! grep -Ei '(reference|citation).*undefined|undefined (references|citations)' $(BUILD)/main.log

funnel: $(BUILD)/funnel.tex
figures: $(BUILD)/cells.tex $(BUILD)/equivalence.tex

$(BUILD):
	mkdir -p $@

$(BUILD)/funnel.tex: figures/funnel.py $(FUNNELS) | $(BUILD)
	python3 -B $< > $@.tmp && mv $@.tmp $@

# Recheck the selected summary even when it has been removed or the path changed.
$(BUILD)/%.tex: figures/%.py figures/interval_plot.py FORCE | $(BUILD)
	python3 -B $< "$(SUMMARY)" > $@.tmp && mv $@.tmp $@
