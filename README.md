# realm-sigil

Deterministic magical version name generation. One library, three languages (Go, Python, JS), seven themed realms.

**Same git hash + realm = same name, every time, in every language.**

```
e4f5a6b  →  "Primal Sigil · e4f5a6b"     (fantasy)
a1b2c3d  →  "Relayed Qubit · a1b2c3d"    (signal)
f0f0f0f  →  "Pulsating Pulsar · f0f0f0f" (stellar)
```

## What It Does

- Generates magical version names from git commit hashes
- Provides a standardized `/api/version` JSON endpoint for all services
- Builds `version.json` + meta tags for static sites
- Ships a React `<Sigil />` component that renders the live build name as a corner badge
- Works identically across Go, Python, and JavaScript

## Quick Start

### Go

```go
import sigil "github.com/jphein/sigil.realm.watch/go"

// One-liner HTTP handler
http.Handle("/api/version", sigil.Handler("myapp", "My Application", "fantasy", "https://github.com/jphein/myapp"))
```

Inject build info via ldflags from `go/ldflags.mk` (include it, or copy it into your project):

```makefile
# SIGIL_PKG := example.com/fork/go    # only for a fork, and before the include
include path/to/sigil.realm.watch/go/ldflags.mk

build:
	go build -ldflags "$(SIGIL_LDFLAGS)" -o myapp .
```

It checks every value it reads from git or `date` (ASCII, one line) before it reaches the build line, and a
command-line or environment setting cannot replace those values. `SIGIL_PKG` (a fork's module path) is the one
setting you may change: set it BEFORE the include, as one word of letters, digits and `. / _ - ~ +`, or the build
stops with an error (so does changing it after the include). It is trusted build input, like any make variable.
Including the file does not change your Makefile's default goal. Never paste `$(shell git describe …)` or a branch name
straight into `-X '…'`: a tag such as `v1.2.3'$(id>x)` is a legal git ref, and that line then runs it at build
time (#21). A value that fails its check becomes the default the binary reports without ldflags (`dev`, `unknown`,
empty Describe); `make sigil-ldflags` prints the flags.

> **The package path in `-X` must match the module path exactly.** The Go linker
> silently ignores `-X importpath.Var=value` when the symbol does not exist — no
> warning, exit status 0 — so a wrong path yields a binary that reports
> `hash "dev"`, `branch "unknown"` while the build and deploy both look successful.
> Confirm with `go tool nm <binary> | grep sigil`: the paths it lists must be the
> ones your ldflags write to.

### Python

```python
from realm_sigil.handler import version_handler

# Returns (status_code, headers, body_bytes)
handler = version_handler("myapp", "My Application", "fantasy", "https://github.com/jphein/myapp")
```

Or just generate a name:

```python
from realm_sigil import generate_name

generate_name("e4f5a6b", "fantasy")  # → "Primal Sigil · e4f5a6b"
```

### JavaScript (Node.js / Next.js / Express / Vercel)

```js
// Next.js API route
const { nextHandler } = require('realm-sigil/handler');
export default nextHandler('myapp', 'My Application', 'forge', 'https://github.com/jphein/myapp');

// Express
const { expressHandler } = require('realm-sigil/handler');
app.get('/api/version', expressHandler('myapp', 'My Application', 'forge', 'https://github.com/jphein/myapp'));

// Vercel serverless
const { vercelHandler } = require('realm-sigil/handler');
export default vercelHandler('myapp', 'My Application', 'forge', 'https://github.com/jphein/myapp');
```

### Static HTML Sites

```bash
./static/build.sh --name mysite --description "My Site" \
    --realm stellar --repo https://github.com/jphein/mysite \
    --html index.html
```

This generates `version.json` and injects a `<meta name="realm-version">` tag into your HTML.

### React component (visible in-app sigil)

A small badge mounted at the app shell that renders the realm-sigil
name + hash in the corner of every screen. Idle pill, hover-expand
panel, GitHub-commit link.

```tsx
import { Sigil } from "realm-sigil/react";
import "realm-sigil/react/style.css";

export function App() {
  return (
    <>
      <Routes>{/* … */}</Routes>
      <Sigil />
    </>
  );
}
```

The component is shipped as TSX source; `realm-sigil/react/style.css`
is the only CSS subpath the package exports. Most modern bundlers
(Vite, Next.js, CRA, Remix) handle CSS-module compilation
automatically — drop the import in `main.tsx`/`_app.tsx`/equivalent
and the styles wire up.

By default the Sigil fetches `/version.json` (which the static
`build.sh` or your own writer produces). Themed via CSS custom
properties — override `--rs-bg`, `--rs-fg`, `--rs-accent`,
`--rs-serif`, etc. on `:root` to match your project palette.

Props (all optional):

| prop | default | description |
|---|---|---|
| `versionUrl` | `/version.json` | Where to fetch the version JSON. |
| `versionInfo` | — | Pre-fetched object; skips the fetch (useful for SSR). |
| `position` | `"bottom-left"` | Or `"bottom-right"`. Bottom-left is the default to dodge common dev-tools UIs. |
| `glyph` | `"✦"` | Single character or short string before the magic name. |
| `hideHashOnPill` | `false` | Show only the magic name on the resting pill. |

A11y: the closed panel uses `inert`, so its GitHub-commit link is
out of the tab order while collapsed. The pulsing ✦ honors
`prefers-reduced-motion`.

#### Generating `/version.json` in dev too

Most projects only run the version writer at build time, so
`npm run dev` ships a stale or missing `version.json` and the Sigil
either lies or stays empty. Add a `predev` script that runs the
same writer:

```json
{
  "scripts": {
    "predev":  "node scripts/version.mjs",
    "dev":     "vite",
    "prebuild":"node scripts/version.mjs",
    "build":   "vite build"
  }
}
```

`npm run dev` will then write a fresh `version.json` before the dev
server starts. The Sigil's idle pill becomes a useful "you are
currently editing commit X" affordance during local development.

## Version Response

All handlers return the same JSON shape:

```json
{
  "name": "myapp",
  "description": "My Application",
  "version": "Blazing Crown · e4f5a6b",
  "hash": "e4f5a6b",
  "branch": "main",
  "dirty": false,
  "built": "2025-01-15T12:00:00Z",
  "started": "2025-01-15T12:00:05Z",
  "uptime": 3600,
  "realm": "fantasy",
  "runtime": "go1.24.0",
  "os": "linux/amd64",
  "host": "myserver",
  "pid": 12345,
  "repo": "https://github.com/jphein/myapp",
  "commit_url": "https://github.com/jphein/myapp/commit/e4f5a6b"
}
```

Static sites omit server-only fields (`started`, `uptime`, `runtime`, `os`, `host`, `pid`).

Optional server-only field `disk`, currently emitted by the WordPress plugin only, describes the root filesystem:
`{"path": "/", "total_bytes": …, "free_bytes": …, "used_pct": 85.0}`. `free_bytes` is the space non-root can still write.
Consumers must treat it as optional.

## Realms

Each realm has 20 adjectives and 20 nouns, giving 400 unique combinations per realm.

| Realm | Flavor | Example |
|-------|--------|---------|
| `fantasy` | Swords & sorcery | Arcane Sigil, Mythic Beacon |
| `tarot` | Cards & divination | Charmed Pentacle, Moonlit Tower |
| `oracle` | Prophecy & vision | Delphic Mirror, Veiled Omen |
| `void` | Cosmic emptiness | Abyssal Rift, Entropic Lattice |
| `forge` | Metalwork & craft | Molten Crucible, Tempered Anvil |
| `signal` | Radio & comms | Amplified Beacon, Synced Relay |
| `stellar` | Stars & space | Cosmic Nova, Nebular Pulsar |

## Algorithm

All three implementations use the same deterministic algorithm:

```
seed = parseInt(hash, 16)
adjective = realm.adjectives[seed % 20]
noun = realm.nouns[(seed >> 8) % 20]
name = "{adjective} {noun} · {hash}"
```

This guarantees cross-language consistency — the same hash and realm produce the same name in Go, Python, and JavaScript.

## Ports & downstream consumers

**[smol](https://github.com/jphein/smol)** — a whole game console on a $3 ESP32-C3 — is the first downstream consumer, and ships the **first Rust / `no_std` implementation** of the sigil algorithm: [`rust/clock/src/net/names.rs`](https://github.com/jphein/smol/blob/main/rust/clock/src/net/names.rs). Heap-free, zero-alloc, const-foldable (~0.5 KB flash per realm); the index math is faithful (`adj = A[seed % |A|]`, `noun = N[(seed >> 8) % |N|]`) and output is verified to match Go/Python/JS for the same seed. (Candidate to upstream as an official `sigil-rs` crate — [#5](https://github.com/jphein/sigil.realm.watch/issues/5).)

It names two things on each device, from two seed sources:

- **Node names** (`fantasy` realm) — one per physical board, seeded from the board's `u8` id via a golden-ratio spread: `seed = (id as u32).wrapping_mul(2_654_435_761)`. **Why the spread:** a raw small id (< 256) makes `(seed >> 8) % N == 0` for every board, collapsing all nodes onto noun index 0 (one shared noun); the multiply decorrelates the adjective and noun draws. A useful **optional seeder for anyone feeding sigil small integers** instead of git hashes.
- **Version names** (`forge` realm) — the firmware's own build identity, seeded the native way (`parse_hex(git short hash)`), rendered as the boot splash / menu build tag (e.g. `Dominion v42`).

Verified parity (fantasy realm, node ids): **id7 → "Draconic Dominion", id8 → "Eldritch Nexus", id9 → "Jade Herald"** — identical to what the Go/Python/JS generators emit for the same seeds.

**Pinned-snapshot practice.** smol vendors a **dated snapshot (2026-07-07) of the word tables the bindings shipped then**, copied verbatim, so device identities never move with a sigil release. Since the convergence (#18, #19) the three word sources agree: lexicon's vocabularies generate `words/realms.json` (lexicon `sync-vocabularies.sh --check` exits 0 when they match), and `words/realms.json` generates all five bindings (`tools/audit_corpora.py` checks every binding, order included). A consumer that wants today's names re-copies the bindings' tables and re-pins; one that must never rename keeps its snapshot. See [Word changes are breaking](#word-changes-are-breaking).

## Project Structure

```
words/realms.json          # Word lists, generated from lexicon's vocabularies (edit them there)
sync-words.sh              # Generates language-specific files from realms.json
go/
  sigil.go                 # Core library + GenerateName
  handler.go               # HTTP handler
  realms.go                # Generated — do not edit
  sigil_test.go            # Tests
python/realm_sigil/
  __init__.py              # Core library + generate_name
  handler.py               # HTTP handler helpers
  realms.py                # Generated — do not edit
js/
  index.js                 # Core library + generateName
  handler.js               # Express/Next.js/Vercel handlers
  realms.js                # Generated — do not edit
  Sigil.tsx                # React component — visible in-app sigil badge
  Sigil.module.css         # Styles, themed via --rs-* CSS variables
static/
  build.sh                 # version.json + meta tag generator
```

## Development

### Editing Word Lists

1. Edit the vocabularies in lexicon.realm.watch (`vocabularies/{realms,adjectives,nouns}.yaml`) and run its
   `sync-vocabularies.sh --sigil-dir <this checkout>` to regenerate `words/realms.json`
2. Run `./sync-words.sh --all` to regenerate every binding (go, python, js, rust, wordpress); it fails (exit 3) when
   any binding is left behind `words/realms.json`
3. Never edit `words/realms.json` or the generated files directly
4. Check both links before a release: lexicon `sync-vocabularies.sh --check` and `python3 tools/audit_corpora.py`

### Word changes are breaking

Names come from `seed % len(list)`, so adding, removing or reordering ONE word re-maps every seed in that realm and
renames every consumer's version names. Any change to a realm's word lists is a **major** version bump of sigil, named
in the release notes with the realms it touches; additions are not minor. Consumers that must not rename pin a
snapshot of the tables (as smol does) or pin sigil's major version.

### Testing

```bash
# Go
cd go && go test -v ./...

# Python
python3 -c "from python.realm_sigil import generate_name; print(generate_name('abc1234', 'fantasy'))"

# JavaScript
node -e "const {generateName} = require('./js'); console.log(generateName('abc1234', 'fantasy'))"
```

## License

[LGPL-3.0-only](COPYING.LESSER) — the GPLv3 base ([COPYING](COPYING)) plus the LGPL's additional
permissions, so any project may link this library regardless of its own licence. That is the point
of the choice: sigil is consumed from Go, Python, JS and vendored into `no_std` firmware.
