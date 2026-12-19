# Validated ldflags for sigil's Go build variables (#21 item 1). Include it from a project Makefile:
#
#   include path/to/sigil.realm.watch/go/ldflags.mk     # or copy it in
#   build:
#   	go build -ldflags "$(SIGIL_LDFLAGS)" -o myapp .
#
# Every value is checked before it reaches the shell line that builds: a branch or tag holding ' $ " ` or a space
# cannot break the -X quoting or run anything. A value that fails its check becomes the variable's default (Hash dev,
# Branch unknown, Describe empty), which is what the binary reports when no ldflags are given. `make sigil-ldflags`
# prints the flags.
SIGIL_PKG ?= github.com/jphein/sigil.realm.watch/go
SIGIL_HASH := $(or $(shell git rev-parse --short HEAD 2>/dev/null | grep -E '^[0-9a-f]{4,40}$$'),dev)
SIGIL_BRANCH := $(or $(shell git rev-parse --abbrev-ref HEAD 2>/dev/null | grep -E '^[A-Za-z0-9._/-]{1,200}$$'),unknown)
# porcelain, like every other emitter; a status that FAILS inside a work tree counts as dirty (#22)
SIGIL_DIRTY := $(if $(shell git rev-parse --is-inside-work-tree >/dev/null 2>&1 && { git status --porcelain --untracked-files=normal 2>/dev/null || echo failed; }),true,false)
SIGIL_BUILT := $(shell date -u +%Y-%m-%dT%H:%M:%SZ)
SIGIL_DESCRIBE := $(shell git describe --tags --match 'v[0-9]*.[0-9]*.[0-9]*' --long 2>/dev/null | grep -E '^v(0|[1-9][0-9]*)[.](0|[1-9][0-9]*)[.](0|[1-9][0-9]*)(-[0-9A-Za-z.-]+)?-[0-9]+-g[0-9a-f]{4,40}$$')
SIGIL_LDFLAGS := -X '$(SIGIL_PKG).Hash=$(SIGIL_HASH)' -X '$(SIGIL_PKG).Branch=$(SIGIL_BRANCH)' -X '$(SIGIL_PKG).Dirty=$(SIGIL_DIRTY)' -X '$(SIGIL_PKG).Built=$(SIGIL_BUILT)' -X '$(SIGIL_PKG).Describe=$(SIGIL_DESCRIBE)'

.PHONY: sigil-ldflags
sigil-ldflags:
	@printf '%s\n' "$(SIGIL_LDFLAGS)"
