# Companion website for "Goal Encoding in LLMs" -> https://goals.baulab.info
# Everything that is served lives in public/ (baulab.info static hosting serves public/ as committed).
#
#   make demo    render site/ (the demo's source: pages from site/data via the goals repo's renderer) into public/demo/
#   make images  re-render the front-page images from the paper draft PDFs
#   make slides  export the talk deck to public/slides/: a PDF of the visible slides with every click build as its own
#                page (14.1, 14.2, ...; backups dropped) and the .pptx without speaker notes (both linked from the front page)
#   make serve   preview public/ at http://localhost:8765 (the demo fetch()es JSON, so file:// does not work)

GOALS   ?= ..# the goals research repo (this repo sits inside it, gitignored)
OVERLEAF ?= $(GOALS)/Overleaf-draft/Goals-Overleaf
PYTHON  ?= python
PORT    ?= 8765
DECK    ?= $(GOALS)/Presentation/Goals_cs7150.pptx
PPTX_PYTHON ?= $(PYTHON)# needs python-pptx (scripts/expand_builds.py)
SLIDES  := Goal_Encoding_in_LLMs_slides
PDFMARK := [/Title (Goal Encoding in LLMs: talk slides) /Author (Arnab Sen Sharma, Eric Todd, Sheridan Feucht, Andy Arditi, Rohit Gandikota, Natalie Shapira, Gabriele Sarti, Constanza Fierro, Lisa Schut, David Bau) /Subject (Do LLMs have goals? https://goals.baulab.info/) /DOCINFO pdfmark
SLIDETMP := $(shell mktemp -d -u /tmp/goals-slides.XXXXXX)

.PHONY: all demo images slides serve check

all: check

demo:
	GOALS_REPO=$(GOALS) $(PYTHON) site/build_site.py
	rsync -a --delete --info=name1 \
	  --exclude='/data/' --exclude='/data_legacy/' --exclude='__pycache__/' \
	  --exclude='*.py' --exclude='*.sh' \
	  site/ public/demo/

images:
	pdftoppm -png -r 40 -f 1 -l 1 -singlefile $(OVERLEAF)/main.pdf public/images/paper-thumb
	pdftocairo -svg $(OVERLEAF)/Figures/figure1.pdf public/images/teaser.svg
	pdftocairo -svg $(OVERLEAF)/Figures/goalscope/goalscope-schema-eval-crop.pdf public/images/goalscope.svg
	pdftocairo -svg $(OVERLEAF)/Figures/appendix/goals-icl-em-main-v2.pdf public/images/beyond-code.svg

# expand_builds.py keeps the visible slides up to the "Backup" divider and turns every click build into its own slide.
slides:
	mkdir -p $(SLIDETMP)
	$(PPTX_PYTHON) scripts/expand_builds.py $(DECK) $(SLIDETMP)/$(SLIDES).pptx
	soffice -env:UserInstallation=file://$(SLIDETMP)/lo --headless --convert-to pdf --outdir $(SLIDETMP) $(SLIDETMP)/$(SLIDES).pptx
	rm -rf public/slides && mkdir -p public/slides
	gs -q -dNOPAUSE -dBATCH -sDEVICE=pdfwrite -dPDFSETTINGS=/ebook -sOutputFile=public/slides/$(SLIDES).pdf -c "$(PDFMARK)" -f $(SLIDETMP)/$(SLIDES).pdf
	$(PPTX_PYTHON) scripts/strip_notes.py $(DECK) public/slides/$(SLIDES).pptx   # published deck: no speaker notes
	chmod 644 public/slides/*
	pdftoppm -jpeg -jpegopt quality=85 -scale-to-x 240 -scale-to-y -1 -f 1 -l 1 -singlefile $(SLIDETMP)/$(SLIDES).pdf public/images/slides-thumb
	rm -rf $(SLIDETMP)

serve:
	$(PYTHON) -m http.server $(PORT) --directory public

check:
	@test -f public/index.html || (echo "public/index.html missing" && exit 1)
	@test -f public/demo/index.html || (echo "public/demo/index.html missing (run make demo)" && exit 1)
	@test -f public/slides/Goal_Encoding_in_LLMs_slides.pdf -a -f public/slides/Goal_Encoding_in_LLMs_slides.pptx || (echo "public/slides missing (run make slides)" && exit 1)
	@! grep -rlE '(src|href)="/[^/]' public --include='*.html' || (echo "absolute local paths found above" && exit 1)
	@echo "public/ looks deployable"
