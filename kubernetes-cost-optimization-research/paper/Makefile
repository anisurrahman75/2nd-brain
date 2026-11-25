.PHONY: manuscript

manuscript:
	@if command -v pdflatex >/dev/null 2>&1; then \
		cd manuscript && export BIBINPUTS="$(CURDIR):$$BIBINPUTS:" && \
		if command -v latexmk >/dev/null 2>&1; then \
			latexmk -pdf -halt-on-error -interaction=nonstopmode -outdir=.build main.tex; \
		else \
			mkdir -p .build && pdflatex -halt-on-error -output-directory=.build main.tex && \
			(cd .build && bibtex main) && \
			pdflatex -halt-on-error -output-directory=.build main.tex && \
			pdflatex -halt-on-error -output-directory=.build main.tex; \
		fi; \
	else \
		printf '%s\n' 'Skipping manuscript build: pdflatex is unavailable.'; \
	fi
