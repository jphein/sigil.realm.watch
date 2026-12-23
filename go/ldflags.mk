# Validated ldflags for sigil's Go build variables (#21 item 1). Include it from a project Makefile:
#
#   SIGIL_PKG := example.com/fork/go                     # optional, and only BEFORE the include
#   include path/to/sigil.realm.watch/go/ldflags.mk     # or copy it in
#   build:
#   	go build -ldflags "$(SIGIL_LDFLAGS)" -o myapp .
#
# Every value read from git or date is checked (ASCII, LC_ALL=C, one line) before it reaches the shell line that
# builds: a branch or tag holding ' $ " ` or a space cannot break the -X quoting or run anything. A value that fails
# its check becomes the variable's default (Hash dev, Branch unknown, Describe empty, Built empty), which is what the
# binary reports when no ldflags are given. These checks are for shell safety: Describe's pattern is a restricted
# vMAJOR.MINOR.PATCH[-pre] describe, and ParseDescribe applies semver 2.0 when the binary runs. The computed values
# and the checks are `override`, so a command-line or environment setting cannot replace them.
#
# SIGIL_PKG is the one setting you may change (a fork's module path). Set it before the include: it must be one word
# of shell-safe import-path characters (letters, digits, . / _ - ~ +), or the build stops; setting it to another value
# after the include also stops the build. Like any make variable it is trusted build input: make evaluates a make
# expression in it (a $(shell ...) given on the command line runs) before any check can look at it.
#
# Including this file does not change the including Makefile's default goal. `make sigil-ldflags` prints the flags.
sigil_goal := $(.DEFAULT_GOAL)
SIGIL_PKG ?= github.com/jphein/sigil.realm.watch/go
override sigil_strip = $(if $(2),$(call sigil_strip,$(subst $(firstword $(2)),,$(1)),$(wordlist 2,999,$(2))),$(1))
override SIGIL_PKG_CHARS := a b c d e f g h i j k l m n o p q r s t u v w x y z A B C D E F G H I J K L M N O P Q R S T U V W X Y Z 0 1 2 3 4 5 6 7 8 9 . / _ - ~ +
override sigil_pkg := $(SIGIL_PKG)
ifneq ($(words $(sigil_pkg)),1)
$(error SIGIL_PKG must be one Go import path)
endif
ifneq ($(call sigil_strip,$(sigil_pkg),$(SIGIL_PKG_CHARS)),)
$(error SIGIL_PKG holds a character outside letters, digits and . / _ - ~ +)
endif
override sigil_pkg_same = $(if $(filter-out $(sigil_pkg),$(SIGIL_PKG))$(filter-out $(SIGIL_PKG),$(sigil_pkg)),$(error SIGIL_PKG changed after ldflags.mk was included: set it before the include))
override SIGIL_HASH := $(or $(shell git rev-parse --short HEAD 2>/dev/null | LC_ALL=C grep -E -m1 '^[0-9a-f]{4,40}$$'),dev)
override SIGIL_BRANCH := $(or $(shell git rev-parse --abbrev-ref HEAD 2>/dev/null | LC_ALL=C grep -E -m1 '^[A-Za-z0-9._/-]{1,200}$$'),unknown)
# porcelain, like every other emitter; a status that FAILS inside a work tree counts as dirty (#22); outside a work
# tree (no repo, a bare repo, inside .git) it is false. The sigil's own untracked outputs (.git_info, version.json and
# their atomic-write temps) are left out, as in every other emitter (#21 item 4).
override SIGIL_DIRTY := $(if $(shell test "$$(git rev-parse --is-inside-work-tree 2>/dev/null)" = true && { s=$$(git status --porcelain --untracked-files=all 2>/dev/null) || s=failed; printf '%s\n' "$$s" | LC_ALL=C grep -v -E '^[?][?] (.*/)?([.]git_info|version[.]json|[.]git_info[.][^/]*|[.]version[.]json[.][^/]*)$$'; }),true,false)
override SIGIL_BUILT := $(shell date -u +%Y-%m-%dT%H:%M:%SZ | LC_ALL=C grep -E -m1 '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$$')
override SIGIL_DESCRIBE := $(shell git describe --tags --match 'v[0-9]*.[0-9]*.[0-9]*' --long 2>/dev/null | LC_ALL=C grep -E -m1 '^v(0|[1-9][0-9]*)[.](0|[1-9][0-9]*)[.](0|[1-9][0-9]*)(-[0-9A-Za-z.-]+)?-[0-9]+-g[0-9a-f]{4,40}$$')
override SIGIL_LDFLAGS = $(sigil_pkg_same)-X '$(sigil_pkg).Hash=$(SIGIL_HASH)' -X '$(sigil_pkg).Branch=$(SIGIL_BRANCH)' -X '$(sigil_pkg).Dirty=$(SIGIL_DIRTY)' -X '$(sigil_pkg).Built=$(SIGIL_BUILT)' -X '$(sigil_pkg).Describe=$(SIGIL_DESCRIBE)'

.PHONY: sigil-ldflags
sigil-ldflags:
	@printf '%s\n' "$(SIGIL_LDFLAGS)"

.DEFAULT_GOAL := $(sigil_goal)
