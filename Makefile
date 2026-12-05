# hpc-docs-workbench: thin wrapper over scripts/. `make help` lists targets.
#   B=<branch>  a PR worktree under worktrees/ (empty: the hpc-docs/ clone)
#   D=<deck>    a companion deck under decks/
SHELL := /bin/bash
S     := scripts
B     ?=
D     ?=
PR    ?=
FMT   ?= html
P     ?=
AREA  ?=
H     ?=
F     ?=
N     ?=
Q     ?=

.PHONY: help bootstrap conda-env sync new list rm serve check shot style test sweep audit review preview canary \
        deck-new deck deck-qa deck-embed lint \
        hpc-check hpc-snapshot modules-list job big-job

help:            ## list targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | sed 's/:.*## /\t/' | expand -t 16

bootstrap:       ## clone NCAR/HPC-Docs -> hpc-docs/, pin vendor/quarto-livery-decks, install the push guard
	@$(S)/bootstrap.sh
conda-env:       ## build ./conda-env from hpc-docs/conda.yaml + checking tools
	@$(S)/env.sh
sync:            ## fast-forward hpc-docs/ to origin/main
	@$(S)/sync.sh

new:             ## B=<branch>: worktree for a PR (tracks origin/<branch> if it exists)
	@$(S)/wt.sh new "$(B)"
list:            ## list worktrees
	@$(S)/wt.sh list
rm:              ## B=<branch>: remove a worktree (keeps unmerged branches)
	@$(S)/wt.sh rm "$(B)"

serve:           ## [B=] mkdocs serve --strict (port stable per branch; PORT= to choose)
	@$(S)/serve.sh "$(B)"
check:           ## [B=] build --strict, nav, anchors, house style, codespell, whitespace, new broken links
	@$(S)/check.sh "$(B)"
shot:            ## [B=] P=<page path>: screenshot a page of the last check's build
	@$(S)/screenshot.sh "$(or $(B),main)" "$(P)"
sweep:           ## [B=] consistency leads for what a branch changes (whole tree with B empty)
	@$(S)/sweep.sh "$(B)"
audit:           ## [AREA=pbs|casper|...] whole-tree consistency report -> build/audit/report.md
	@$(S)/audit.sh "$(AREA)"
review:          ## PR=<n>: brief for reviewing a PR (worktree review-<n>, collisions, sweep)
	@$(S)/pr_brief.sh "$(PR)"
preview:         ## PR=<n>: RTD preview build state and URL (WAIT=1 to poll)
	@$(S)/rtd-preview.sh "$(PR)" $(if $(WAIT),--wait)
canary:          ## strict build of upstream main as RTD would
	@$(S)/canary.sh

deck-new:        ## D=<deck>: scaffold decks/<deck>/<deck>.qmd
	@$(S)/deck.sh new "$(D)"
deck:            ## D=<deck> [FMT=html|pptx|pdf|"html pptx"]: build in the livery container (FRAMEWORK= for a checkout)
	@$(S)/deck.sh build "$(D)" $(FMT)
deck-qa:         ## D=<deck>: the framework's visual QA (see the deck-polish skill)
	@$(S)/deck.sh build "$(D)" qa
deck-embed:      ## D=<deck> B=<branch> P=<page.md> [MODE=html|gslides]: embed a deck in a page
	@$(S)/deck-embed.sh "$(D)" "$(B)" "$(P)"

# Derecho and Casper over Ben's ssh sockets (.claude/rules/hpc.md). The job
# targets name the script by full path so S= on the command line cannot swap it.
hpc-check:       ## are the derecho and casper ssh masters live? (H= for one host)
	@$(S)/hpc.sh check $(H)
hpc-snapshot:    ## [H=derecho|casper] read-only: modules, queues, login env -> build/hpc/<host>/latest
	@$(S)/hpc.sh snapshot $(H)
modules-list:    ## B=<branch> [H=]: regenerate the docs' module lists with upstream's utils script
	@$(S)/hpc.sh modules-list "$(B)" $(H)
job:             ## H=derecho|casper (F=<script> | P=<page.md> N=<k>) [B=] [Q=]: 1 node, <=30 min, waits
	@$(CURDIR)/scripts/hpc-job.sh --gate=small "$(H)" "$(B)" "$(F)" "$(P)" "$(N)" "$(Q)"
big-job:         ## same as job, no size limit: only with Ben's OK
	@$(CURDIR)/scripts/hpc-job.sh --gate=big "$(H)" "$(B)" "$(F)" "$(P)" "$(N)" "$(Q)"

style:           ## [B=|AREA=] house-style counts: a branch's new text, a docs section, or the whole tree
	@$(S)/style.sh "$(B)" "$(AREA)"
test:            ## unit tests of the workbench's Python checks
	@python3 -m unittest discover -s tests
lint:            ## shellcheck scripts/, unit tests, and prose_check the workbench's own markdown
	@PATH="$(CURDIR)/conda-env/bin:$$PATH" shellcheck -x $(S)/*.sh $(S)/remote/*.sh $(S)/hooks/pre-push
	@python3 -m unittest discover -s tests 2>&1 | tail -1
	@python3 $(S)/prose_check.py --errors-only $$(git ls-files '*.md' '*.qmd')
