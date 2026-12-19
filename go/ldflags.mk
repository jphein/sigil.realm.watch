# Validated ldflags for sigil's Go build variables (#21 item 1). Include it from a project Makefile:
#
#   include path/to/sigil.realm.watch/go/ldflags.mk     # or copy it in
#   build:
#   	go build -ldflags "$(SIGIL_LDFLAGS)" -o myapp .
#
# Every value read from git or date is checked (ASCII, LC_ALL=C, one line) before it reaches the shell line that
# builds: a branch or tag holding ' $ " ` or a space cannot break the -X quoting or run anything. A value that fails
# its check becomes the variable's default (Hash dev, Branch unknown, Describe empty, Built empty), which is what the
# binary reports when no ldflags are given. The computed values are `override`, so a command-line or environment
# setting cannot replace them. SIGIL_PKG is the one setting you may change (a fork's module path); it must look like
# a Go import path, or the build stops with an error. `make sigil-ldflags` prints the flags.
SIGIL_PKG ?= github.com/jphein/sigil.realm.watch/go
sigil_strip = $(if $(2),$(call sigil_strip,$(subst $(firstword $(2)),,$(1)),$(wordlist 2,999,$(2))),$(1))
SIGIL_PKG_CHARS := a b c d e f g h i j k l m n o p q r s t u v w x y z A B C D E F G H I J K L M N O P Q R S T U V W X Y Z 0 1 2 3 4 5 6 7 8 9 . / _ - ~
ifneq ($(words $(SIGIL_PKG)),1)
$(error SIGIL_PKG must be one Go import path)
endif
ifneq ($(call sigil_strip,$(SIGIL_PKG),$(SIGIL_PKG_CHARS)),)
$(error SIGIL_PKG holds a character a Go import path cannot hold)
endif
override SIGIL_HASH := $(or $(shell git rev-parse --short HEAD 2>/dev/null | LC_ALL=C grep -E -m1 '^[0-9a-f]{4,40}$$'),dev)
override SIGIL_BRANCH := $(or $(shell git rev-parse --abbrev-ref HEAD 2>/dev/null | LC_ALL=C grep -E -m1 '^[A-Za-z0-9._/-]{1,200}$$'),unknown)
# porcelain, like every other emitter; a status that FAILS inside a work tree counts as dirty (#22); outside a work
# tree (no repo, a bare repo, inside .git) it is false
override SIGIL_DIRTY := $(if $(shell test "$$(git rev-parse --is-inside-work-tree 2>/dev/null)" = true && { git status --porcelain --untracked-files=normal 2>/dev/null || echo failed; }),true,false)
override SIGIL_BUILT := $(shell date -u +%Y-%m-%dT%H:%M:%SZ | LC_ALL=C grep -E -m1 '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$$')
override SIGIL_DESCRIBE := $(shell git describe --tags --match 'v[0-9]*.[0-9]*.[0-9]*' --long 2>/dev/null | LC_ALL=C grep -E -m1 '^v(0|[1-9][0-9]*)[.](0|[1-9][0-9]*)[.](0|[1-9][0-9]*)(-[0-9A-Za-z.-]+)?-[0-9]+-g[0-9a-f]{4,40}$$')
override SIGIL_LDFLAGS := -X '$(SIGIL_PKG).Hash=$(SIGIL_HASH)' -X '$(SIGIL_PKG).Branch=$(SIGIL_BRANCH)' -X '$(SIGIL_PKG).Dirty=$(SIGIL_DIRTY)' -X '$(SIGIL_PKG).Built=$(SIGIL_BUILT)' -X '$(SIGIL_PKG).Describe=$(SIGIL_DESCRIBE)'

.PHONY: sigil-ldflags
sigil-ldflags:
	@printf '%s\n' "$(SIGIL_LDFLAGS)"
