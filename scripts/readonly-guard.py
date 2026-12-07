#!/usr/bin/env python3
"""PreToolUse guard — enforce read-only agents at the command level, by ALLOWLIST.

Wired in THIS repo at plugin scope: `hooks/hooks.json` receives every Bash `PreToolUse` event.
The read-only ALLOWLIST below acts only when `agent_type` identifies `sre-assistant` or
`principal-engineer`; the credential DENYLIST near the bottom of the file acts for every roster lane. Both no-op for the main loop. (`observability-engineer` left the roster on
2026-08-21 — docs/decisions/2026-08-21-observability-engineer-unguarded-bash.md — so it can apply
Grafana dashboards over HTTP and run config validators itself; it now holds unguarded Bash like
`software-engineer`.) Claude Code silently ignores hooks embedded in plugin-shipped agent frontmatter, so the
session hook is load-bearing.
The guard scopes ITSELF on the payload's agent identity and no-ops for everything else.

Why it cannot simply live on the agent, as it used to: a plugin-shipped agent's `hooks:` frontmatter
is SILENTLY IGNORED ("For security reasons, `hooks`, `mcpServers`, and `permissionMode` are not
supported for plugin-shipped agents" — code.claude.com/docs/en/plugins-reference). Probed on CLI
2.1.200: a plugin agent's frontmatter hook never fired, while a byte-identical hook on a
project-scope agent did. Leaving `hooks:` on a plugin agent would read as armor and provide none, so
generate_platform_adapters.py and test_hook_wiring.py now reject that key outright.

Nor can the `tools:` field do this job. A scoped grant like `tools: Bash(git diff:*)` LOOKS like it
narrows Bash, and does nothing: probed on CLI 2.1.200, agents granted `Bash(git diff:*)` and
`Bash(git diff *)` both ran `git status` exactly like an agent granted a bare `Bash`. Scoped
specifiers are real, but only in settings.json permission rules — which are session-wide and would
restrict the USER's Bash too. There is no native per-agent command scoping. This hook is not a
workaround for a better mechanism; it is the only mechanism.

ALLOWLIST, NOT DENYLIST — the load-bearing design decision.

  This guard used to enumerate the state-changing verbs and deny them. That is an unbounded problem
  and it lost: `git clone`, `git submodule update`, `git lfs pull`, `npm ci`, `uv sync`,
  `gh api -f` (which POSTs) and `curl --json` all sailed through, while `rg "gh pr create" docs/` —
  a harmless search whose TEXT contained a verb — was denied. Every new tool ships new ways to
  write, so a denylist is permanently behind, and its failure mode is SILENT: an unlisted writer
  simply runs.

  So it is inverted. We enumerate what a read-only guarded agent actually NEEDS — a bounded, knowable
  set — and deny everything else. Failure now means a legitimate read gets blocked: loud, obvious,
  and fixed by adding one entry. That is the right direction to fail in.

  It also means the guard no longer has to out-parse a hostile shell. Anything it cannot confidently
  understand — command substitution, a subshell, an unbalanced quote — is simply not on the list,
  and is denied. Only exact unquoted discard/stream-duplication redirects are removed before
  tokenization. Other operator-shaped tokens fail closed; a comparison inside a quoted Logging
  filter remains ordinary argument text.
  Every denial names the rule that fired — a guard that can only say "no" trains people to work
  around it; one that says "no, because X, do Y instead" is policy.

NO CODE EXECUTION, DELIBERATELY. There is no `python`, `pytest`, `npm`, or `make` on the allowlist,
and no exemption for any script — not even this repository's own validator. Running a repo's test
suite executes that repo's code under your account; no command filter can make that read-only, and
pretending otherwise is the dishonest part. A guarded agent cites the builder's test evidence or CI
instead. This also dissolves, rather than fixes, the old relative-path exemption for
`scripts/generate_platform_adapters.py`, which a repository under inspection could have supplied itself.

Honest boundary — this is still NOT a sandbox. An allowlisted command with a flag combination we
did not consider may yet do something surprising, and an agent that can read files can read
secrets. The LOAD-BEARING control remains OS-level least privilege. What this now guarantees is far
narrower and far more defensible than before: nothing outside a short, reviewed list of readers ever
runs.

SCOPING CONTRACT (probed, not assumed): the stdin payload carries `agent_type` — namespaced for a
plugin agent (`save-toolkit:sre-assistant`), bare for a project/user-scope one. THE MAIN LOOP CARRIES
NO `agent_type` KEY AT ALL, which is what makes a session-wide hook safe: the user's own Bash can
never match GUARDED_AGENTS and is never inspected. `agent_type` is UNDOCUMENTED, so if it is ever
renamed upstream the guard would silently stop guarding — see the contract canary in main().

Decision transport: a deny is the permissionDecision JSON on stdout with exit EXIT_DENY (43); an
allow is empty stdout with exit EXIT_ALLOW (42). The distinctive codes are how the hook tells THIS
guard's answer from a stand-in interpreter that merely exits 0 — see the comment at EXIT_ALLOW.
The hook shell string translates them back to the documented exit-0 contract
(https://code.claude.com/docs/en/hooks) before Claude Code sees anything.

Covered by scripts/test_readonly_guard.py and, at the hook boundary,
scripts/test_hook_wiring.py. Run both directly when the guard or hook changes; Gate A does not run
component tests.
"""
import json
import re
import runpy
import shlex
import sys
from pathlib import Path

# Type checkers treat a name spelled TYPE_CHECKING as true; at runtime this skips importing
# `typing`, which measured ~1.5 ms of every hook call's ~17 ms on Python 3.11.
TYPE_CHECKING = False
if TYPE_CHECKING:
    from typing import NoReturn

# The namespace Claude Code would prepend if this repo were ever installed as a plugin; guarding
# both forms means the guard cannot be sidestepped by installing the agents a different way.
PLUGIN_NAME = "save-toolkit"
# This allowlist protects sre-assistant and principal-engineer. Builders and reviewer have unguarded
# Bash; reviewer's scratch-copy execution rule is instructed, not enforced here.
# researcher has no Bash tool.
GUARDED_AGENT_NAMES = frozenset({"sre-assistant", "principal-engineer"})
GUARDED_AGENTS = frozenset(
    set(GUARDED_AGENT_NAMES) | {f"{PLUGIN_NAME}:{name}" for name in GUARDED_AGENT_NAMES}
)
_PRINCIPAL_ENGINEER_AGENTS = frozenset({
    "principal-engineer",
    f"{PLUGIN_NAME}:principal-engineer",
})
_PRINCIPAL_ENGINEER_COMMANDS = frozenset({"git", "gh"})

# Every lane in the roster. The read-only allowlist above covers two of them; the credential
# deny near the bottom of this file covers all of them, because AGENTS.md states that rule for
# the whole fleet; builders and reviewer hold unguarded Bash.
FLEET_AGENT_NAMES = frozenset({
    "software-engineer", "reviewer", "repository-investigator", "sre-assistant",
    "observability-engineer", "scribe", "researcher", "reliability-engineer",
    "principal-engineer",
})
FLEET_AGENTS = frozenset(
    set(FLEET_AGENT_NAMES) | {f"{PLUGIN_NAME}:{name}" for name in FLEET_AGENT_NAMES}
)

# Exit codes AUTHENTICATE the guard's answer to the hook — they are not decoration.
#
# The hook must locate a Python at runtime (the plugin has no install step that could pin an
# absolute interpreter, and on Windows the Microsoft Store `python3` stub wins the PATH lookup).
# If the hook simply took "exit 0 + empty stdout" as ALLOW, then ANY binary named `python3` that
# exits 0 — a PATH-planted shim, the Store stub on a bad day — would be accepted as the guard and
# would silently allow every command. So an ALLOW must be positively asserted with a code no
# accidental or hostile stand-in produces; the hook treats anything else as "this was not my guard"
# and moves to the next candidate interpreter, failing closed if none answers correctly.
EXIT_ALLOW = 42
EXIT_DENY = 43
# The third answer, deliberately NOT authoritative: "this input is not something I can vouch for."
# Input the guard cannot parse must never earn EXIT_ALLOW — 42 stops the hook cold, so a truncated
# GUARDED payload would silently be permitted (GOV-001: reproduced — the same guarded push that
# denies intact flipped to allow when the JSON was cut and `except: _allow()` vouched for it).
# Exiting with neither sentinel makes the hook treat this run like a stand-in interpreter's: it
# walks to the next candidate and, finding none that answers 42/43, lands on its blanket deny. So a
# malformed payload denies Bash rather than allowing it. The value only needs to be
# not-42-and-not-43; it is pinned so the tests can tell a deliberate indeterminate from an uncaught
# crash's exit 1. Trade-off, accepted: a malformed payload denies session-wide, not only for
# guarded agents — the same stance the hook already takes when no interpreter answers.
EXIT_INDETERMINATE = 44

# --- shell constructs we refuse to reason about ---------------------------------------------
# An allowlist only means something if the string really is the commands we think it is. Command
# substitution and backgrounding smuggle in a second command past the token inspection below, and
# `$(`/backticks execute even INSIDE double quotes — so for those, mere PRESENCE in the raw string
# is disqualifying, quoted or not. That is not guessing at shell quoting; it is refusing to.
#
# Quotes neutralize redirection, but POSIX shlex drops that provenance. Remove only recognized
# unquoted discard/stream-duplication forms before tokenizing. Any remaining operator-shaped token
# is denied; comparison operators inside a quoted Logging filter remain ordinary argument text.
#
# `${NAME}` (a plain identifier in braces) is byte-for-byte equivalent to `$NAME` and is normalized
# to it before this scan; every other `${...}` form (defaults, slicing, indirection) stays denied —
# not because each is dangerous, but because vouching for them means parsing them.
_STRUCTURE_DENY = re.compile(
    r"\$\(|`|\$\{"           # command substitution, non-trivial ${...} (post-normalization)
    r"|(?<![&>])&(?!&)"      # a lone & (background); && separates, >& is judged at token level
)
# The one `${...}` shape we vouch for: braces around a bare identifier, rewritten to `$NAME` before
# any other inspection so the structure scan and tokenizer see the equivalent simple form.
_SIMPLE_VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
# Operator tokens that separate one command from the next. Every resulting segment must stand on its
# own as an allowed read — `git log; rm -rf /` gets no free pass from its harmless first half.
_SEPARATORS = {"|", "||", "&&", ";", "\n"}
# Any run of separator punctuation counts, not just the four spellings above. `shlex` with
# punctuation_chars emits `;;` and `&&&` as SINGLE tokens, and neither was in _SEPARATORS — so
# `git log ;; git push` collapsed into one segment whose command was the allowed reader and whose
# `git push` became an inert trailing argument. Both spellings are shell syntax errors, so nothing
# ever executed, but a fail-open inside a fail-closed control is not something to leave sitting.
_SEPARATOR_CHARS = frozenset(";|&")
# After raw harmless redirects are removed, punctuation-only tokens fail closed. shlex loses quote
# provenance, so literal operator-shaped arguments are denied too; embedded comparisons stay data.
_PUNCTUATION = frozenset("();<>|&")
# `timeout <duration> <allowed command>` bounds a read (including `tail -f`, which otherwise
# never returns). Only the flagless form is vouched for: `-k`/`-s` take
# separate values that would misalign the wrapped-command check, so they fail closed.
_TIMEOUT_DURATION = re.compile(r"^\d+(\.\d+)?[smhd]?$")
# `date` earns its slot because the packet convention demands UTC timestamps and the timeline is
# incident work's core artifact — but it is gated by ALLOWLIST, not by denying `--set`/`-s`.
# `date(1)` has a SECOND synopsis form, `date [-u] [MMDDhhmm[[CC]YY][.ss]]`, in which a bare numeric
# OPERAND (no flag at all) sets the system clock: `date 081319002026` is a write. Gating only the
# set FLAGS let that through — the exact silent-writer failure this file's allowlist doctrine
# exists to prevent, reintroduced by treating one command as "obviously a reader". So: a format
# string (`+...`) and known display flags are permitted, and anything else — a bare operand, an
# unrecognized flag — denies.
_DATE_DISPLAY_BARE = frozenset({
    "-u", "--utc", "--universal", "-R", "--rfc-email", "--debug", "--resolution",
})
# Flags whose value may arrive attached (`--date=yesterday`) or as the next token (`-d yesterday`);
# the value is consumed so it is never mistaken for a clock-setting operand.
_DATE_DISPLAY_WITH_VALUE = frozenset({
    "-d", "--date", "-r", "--reference", "-f", "--file", "--rfc-3339",
})
# `-I`/`--iso-8601` take an OPTIONAL timespec, which getopt only accepts ATTACHED (`-Iseconds`,
# `--iso-8601=seconds`) — never as a separate token, so no value is consumed for these.
_DATE_ISO_PREFIX = "-I"
_DATE_ISO_LONG = "--iso-8601"
# Skip quoted/escaped text before matching exact harmless redirects. Removing them after shlex
# would mistake literal argv such as uniq '>&' 1 for redirection, hiding an output-file operand.
# Only a standalone number attached to the operator is a descriptor; a separated/quoted one stays.
_READ_REDIRECT = re.compile(
    r"""'[^']*'|"(?:\\.|[^"\\])*"|\\.|"""
    r"(?P<redirect>(?:(?<![^ \t])(?<!\\[ \t])[0-9]+)?"
    r"(?:>>?[ \t]*/dev/null|>&[ \t]*[12]))(?=[ \t]|$|[;|&])"
)
# Inspect whole words, including adjacent quote/escape pieces, before shlex drops provenance.
# Only operator-shaped literal operands are rejected; embedded grep/query punctuation stays data.
_SHELL_WORD = re.compile(
    r"""(?:'[^']*'|"(?:\\.|[^"\\])*"|\\.|[^ \t;|&()<>'"\\])+"""
)

# --- the allowlist --------------------------------------------------------------------------
# Plain readers and filters: they consume input and print. None can write a file on its own (a
# redirect would be needed, and redirects are refused above) — with one flag-gated exception:
# `file -C`/`--compile` writes a compiled `.mgc` magic file, so _segment_allowed rejects that flag
# (see _FILE_WRITE_FLAGS). `sed` and `awk` are deliberately ABSENT
# — both can write files without any redirect (`sed -i`, awk's `print > "f"` and `system()`).
# `tree` and `less` are absent: `tree -o` writes to a named file, and `less -o` logs its input to a
# file (and `less` can also execute a program interactively). `sort` is absent too: GNU sort can run
# an arbitrary helper through `--compress-program`, accepts caller-selected spill locations through
# `-T`/`--temporary-directory`, and may write spill files even without either flag. A complete safe
# flag gate would have to predict runtime spilling, so the command fails closed instead.
_SIMPLE_READERS = frozenset({
    "cat", "head", "tail", "nl", "wc", "cut", "tr", "column",
    "grep", "egrep", "fgrep", "rg",
    "ls", "file", "stat", "du", "basename", "dirname", "realpath", "pwd",
    "echo", "diff", "cmp", "jq", "true", "false",
})
# `dig` is allowed for DNS triage, except flags that read local files or TSIG secrets (`dig -f
# <file>` sends every line of <file> as a DNS query; `-k`/`-y` read or carry TSIG keys).
_DIG_FILE_FLAGS = frozenset({"-f", "-k", "-y"})
_DIG_FILE_SHORT = frozenset({"f", "k", "y"})
# uniq INPUT OUTPUT writes the second positional without a shell redirect. Keep only stdin-to-
# stdout filtering with reviewed flag-only forms; use cat INPUT | uniq for a file-backed read.
_UNIQ_FILTER_FLAGS = frozenset({
    "--count", "--repeated", "--unique", "--ignore-case", "--zero-terminated",
})

# Fixed observation forms: do not grant arbitrary flags or a general-purpose HTTP client.
_OS_READ_FORMS: dict[str, set[tuple[str, ...]]] = {
    "uname": {(), ("-s",), ("-a",), ("-m",), ("-r",)},
    "sw_vers": {(), ("-productVersion",), ("-productName",), ("-buildVersion",)},
    "uptime": {()},
    "df": {(), ("-h",), ("-k",)},
}

# POSIX observation heads the sre-assistant native-observations list advertises for macOS that the PowerShell
# grammar has no spelling for: Windows reaches the same two needs through `Get-Date` and
# `Resolve-DnsName`. Admitted in Copilot mode only, and only through the Bash classifier, so
# `_date_reason`'s clock-SETTING check and the structural denial of `dig $(...)` still decide.
_COPILOT_POSIX_READERS = frozenset({"date", "dig"})


def grafana_helper_allowed(command: str, powershell: bool = False, *, shell_independent: bool = False) -> bool:
    """Fixed installed helpers, with literal args validated by their own parser.

    No general interpreter, workspace script, shell chain, redirection or dynamic
    expression is admitted. PATH and the installed plugin remain trusted inputs.
    """
    # PowerShell treats typographic quotes as delimiters; POSIX shlex does not.
    # Reject them even inside ASCII quotes before either host can execute this form.
    if len(command) > 12000 or re.search(r"[\x00-\x1f\x7f\u2018\u2019\u201c\u201d]", command):
        return False
    # Copilot does not establish the configured terminal shell. Single quotes do
    # not protect cmd.exe arguments, and percent/bang/caret syntax can alter argv.
    # Bash also expands assignment-shaped argv such as host=~ or host=a:~.
    # Pointer escapes (/a~1b) are literal and remain available for saved evidence.
    literal = (r"(?!~)(?![A-Za-z_][A-Za-z0-9_]*=[^ ]*~)[A-Za-z0-9_+/:=.,~-]+"
               if shell_independent else r"(?:[A-Za-z0-9_+/=-]+|'[^'\r\n]*')")
    path_literal = r'"[^"$`%!^\r\n]+"' if shell_independent else r'''(?:"[^"$`\r\n]+"|'[^'\r\n]+')'''
    match = re.fullmatch(
        r'python(?:3|\.exe)? -I(?P<no_site> -S)? (?P<path>' + path_literal + r') '
        + r"(?P<args>" + literal + r"(?: " + literal + r")*)", command,
    )
    wrapper = False
    if not match and powershell and not shell_independent:
        match = re.fullmatch(
            r'''& (?P<path>"[^"$`\r\n]+"|'[^'\r\n]+') '''
            + r"(?P<args>" + literal + r"(?: " + literal + r")*)", command,
        )
        wrapper = True
    if not match:
        return False
    root = Path(__file__).resolve().parents[1]
    canonical = root / "skills/grafana/scripts/grafana_read.py"
    projected = root / ".github/skills/grafana/scripts/grafana_read.py"
    supplied = match["path"][1:-1]
    # Compare only fixed installed paths, never resolve/load a caller-selected file.
    installed = (canonical, projected) if not wrapper else (canonical.with_suffix(".ps1"), projected.with_suffix(".ps1"))
    paths = {str(p): p for p in installed}
    paths.update({p.as_posix(): p for p in installed})
    selected = paths.get(supplied)
    if selected is None:
        return False
    # The read helper and this guard remain stdlib-only; no general Python/path grant is added.
    if not wrapper and not match['no_site']:
        return False
    try:
        # A generated copy must still be the reviewed canonical helper, not a stale
        # or edited same-named program. Missing files fail closed.
        reviewed = canonical.with_suffix(".ps1") if wrapper else canonical
        if selected.read_bytes().replace(b"\r\n", b"\n") != reviewed.read_bytes().replace(b"\r\n", b"\n"):
            return False
        if wrapper and selected.with_suffix(".py").read_bytes().replace(b"\r\n", b"\n") != canonical.read_bytes().replace(b"\r\n", b"\n"):
            return False
        arguments = shlex.split(match["args"], posix=True)
        if wrapper:
            required = {"-Datasource", "-Kind", "-From", "-To", "-Expr"}
            flags = {"-Datasource": "--datasource", "-Kind": "--kind", "-From": "--from", "-To": "--to", "-Expr": "--expr",
                     "-Mode": "--mode", "-Output": "--output", "-IntervalMs": "--interval-ms", "-RateIntervalMs": "--rate-interval-ms"}
            supplied_flags = arguments[::2]
            if (len(arguments) % 2 or len(supplied_flags) != len(set(supplied_flags))
                    or not required <= set(supplied_flags) <= set(flags)):
                return False
            arguments = ["query"] + [value for flag, value in zip(arguments[::2], arguments[1::2], strict=True) for value in (flags[flag], value)]
        elif powershell and "--expr" in arguments:
            # Windows PowerShell 5.1 strips embedded quotes at native argv transfer.
            # The fixed wrapper or already-encoded expression is portable across hosts.
            return False
        if not arguments or arguments[0] not in {"dashboard", "query", "search", "alerts", "annotations", "silences", "render"}:
            return False
        helper = runpy.run_path(str(canonical), run_name="_grafana_read_guard")
        helper["parse_args"](arguments)
    except (Exception, SystemExit):
        return False
    return True


def explain_powershell(command: str, *, shell_independent: bool = False) -> str | None:
    """Small literal-command grammar, not a POSIX parse of general PowerShell code.

    Reject expressions, expansions, scripts, redirection, stop-parsing and command chains.
    Only fixed cmdlets and the existing external CLI readers may pass. No aliases are inferred.
    """
    if grafana_helper_allowed(command, powershell=True, shell_independent=shell_independent):
        return None
    if not command.strip():
        return None
    if re.search(r"[$`;&{}()<>\r\n@]|--%", command):
        return "PowerShell expressions, scripts, redirection, expansion and command chains are not allowed"
    token = r'''(?:"[^"\r\n]*"|'[^'\r\n]*'|[A-Za-z0-9_./:=,?*%+\\-]+)'''
    native_forms = (
        r"get-date(?: -format (?:o|s|u))?",
        r"get-service(?: -name [a-z0-9_.*?-]+)?",
        r"get-process(?: -name [a-z0-9_.*?-]+)?",
        r"get-nettcpconnection",
        r"resolve-dnsname [a-z0-9.-]+(?: -type (?:a|aaaa|cname|txt|mx|ns))?",
        r"test-netconnection [a-z0-9.-]+ -port [0-9]{1,5}",
        r"select-object -first [1-9][0-9]{0,2}",
        r"select-object -property (?:name|status|id|cpu|ws|handles)(?:,(?:name|status|id|cpu|ws|handles))*",
        r"convertto-json(?: -depth (?:[1-9]|10))?",
    )
    safe_projection = False
    for index, part in enumerate(command.split("|")):
        part = part.strip()
        if not re.fullmatch(token + r"(?:\s+" + token + r")*", part):
            return "PowerShell read commands require literal arguments in a supported shape"
        if any(re.fullmatch(form, part, re.IGNORECASE) for form in native_forms):
            if index and not part.lower().startswith(("select-object ", "convertto-json")):
                return "PowerShell pipelines may end only in the supported output filters"
            # Process.StartInfo.EnvironmentVariables includes the current environment. JSON
            # depth/row limits do not sanitize that object; select only approved scalar fields.
            if part.lower().startswith("convertto-json") and not safe_projection:
                return "JSON output requires Select-Object -Property with approved fields first"
            if part.lower().startswith("select-object -property "):
                safe_projection = True
            continue
        if index:
            return "PowerShell pipelines may end only in the supported output filters"
        words = re.findall(token, part)
        words = [word[1:-1] if word.startswith(('"', "'")) else word for word in words]
        binary = words[0].lower()
        if binary.endswith(".exe"):
            binary = binary[:-4]
        if binary not in {"git", "gh", "cf", "gcloud"}:
            return "this PowerShell command is not an approved observation"
        reason = _segment_reason([binary, *words[1:]])
        if reason:
            return reason
    return None
# `ag` (the silver searcher) was here and is deliberately GONE: it documents `--pager COMMAND`, the
# same execute-a-program lever gated on `rg` below, and it is redundant — `rg` and `grep` both cover
# search. Per this file's own rule the allowlist carries what a read-only guarded agent NEEDS; an un-enumerable
# tool nothing needs is the easiest to leave off. Restoring it means an `_RG_EXECUTION_FLAGS`-style
# gate verified against the installed binary, not just putting the name back.
# ripgrep flags that run an external program (or a PATH-resolved helper) mid-search, turning a
# reader into code execution. `--pre COMMAND` runs COMMAND on every file; `--hostname-bin COMMAND`
# runs COMMAND to resolve the hostname for hyperlinks (rg 14+); `--search-zip`/`-z` shells out to
# decompressors found on PATH, which a planted `gzip` subverts. `rg` is useful enough for review to
# retain with this gate — enumerate EVERY exec-capable flag, since one unlisted flag reopens the
# hole (proven: `--hostname-bin=/bin/sh` executed before this list grew past `--pre`).
_RG_EXECUTION_FLAGS = frozenset({"--pre", "--hostname-bin", "--search-zip", "-z"})
# `-z` (--search-zip) is a bundling short flag: `rg -iz` = `-i` + `-z`, so match the letter in a
# cluster, not just the standalone token. See _short_cluster_has.
_RG_EXECUTION_SHORT = frozenset({"z"})

# `file` is a reader with ONE write lever: `-C`/`--compile` compiles a magic source file into a
# `.mgc` file on disk — no shell redirect involved, so _STRUCTURE_DENY never sees it (the
# `tree -o` shape again). The short form bundles (`-bC` = `-b` + `-C`), so the letter is matched
# in a cluster too. See _short_cluster_has.
_FILE_WRITE_FLAGS = frozenset({"--compile"})
_FILE_WRITE_SHORT = frozenset({"C"})

# `git` subcommands that have no write SUBCOMMAND (per `git-<name>(1)` synopsis). Several still
# accept `--output=<file>`/`-o <file>` to write a report to disk (diff, log, show, diff-tree,
# whatchanged) — those flag forms are rejected below in _git_allowed, since being on this list is
# not a licence to write files.
_GIT_READ = frozenset({
    "diff", "log", "show", "blame", "status", "shortlog", "describe", "rev-parse", "rev-list",
    "ls-files", "ls-tree", "cat-file", "show-ref", "grep", "whatchanged", "diff-tree",
    "merge-base", "name-rev", "version", "check-ignore",
})
# `check-ignore` earns its slot the way every reader must: a triage NEED (proving a secret/key path
# is actually gitignored, negation rules included — reconstructing that from .gitignore by hand is
# where an agent silently gets it wrong) and a clean surface (per git-check-ignore(1) it prints
# ignore status and the matching rule, with no exec-capable or output-redirect flag).
# `help` was on this list and is deliberately GONE: `git help -w/--web` hands off to
# `git web--browse`, which runs the command named by `web.browser`/`browser.<tool>.cmd` config, and
# `-i` shells out to an info reader. Removing the SUBCOMMAND closes every viewer spelling at once,
# where denying the flags would leave the next one to be discovered. Inspecting a repository never needs
# git's own manual.
# Flags on _GIT_READ subcommands that redirect output into a file. `--output=<file>` and its
# separate-argument form `-o <file>` are accepted by diff/log/show/diff-tree/whatchanged (they
# share the diff plumbing) and write to the named path with no shell redirect involved, so
# _STRUCTURE_DENY never sees them. Any occurrence is disqualifying.
_GIT_READ_WRITE_FLAGS = frozenset({"-o", "--output"})
# Flags on _GIT_READ subcommands that EXECUTE a program — the git twin of `rg --pre`. `git grep`
# opens matching files in a pager named by `--open-files-in-pager[=CMD]` or its attached short form
# `-O<CMD>`, and runs CMD even with no TTY (proven: `git grep -O/bin/sh` executed the pager). The
# `-O` short form can't be caught by the `split("=")` membership test the write-flags use, so
# _git_allowed rejects any `-O`-prefixed arg explicitly. That also denies the benign
# `git diff -O<orderfile>` — a false positive we accept, per this guard's fail-loud-not-silent rule.
_GIT_READ_EXEC_FLAGS = frozenset({"--open-files-in-pager"})
# The SHORT form of the pager-exec flag: `git grep -O<cmd>` runs CMD, and it bundles
# (`-nO<cmd>` = `-n` + `-O<cmd>`), so a start-of-token test alone misses it. See _short_cluster_has.
_GIT_READ_EXEC_SHORT = frozenset({"O"})
# Honest residual on the git readers, in the docstring's "not a sandbox" class: `git diff`, `log`,
# and `show` run diff DRIVERS and textconv filters named by an existing `.git/config` +
# `.gitattributes` BY DEFAULT — no flag involved, so no flag gate here can see it. The guard denies
# the injection paths it does see (`-c key=val` config and `VAR=x` env prefixes are both rejected
# below), but a config already on disk is outside a command filter's sight. OS-level least
# privilege remains the load-bearing control, per the boundary note at the top of this file.
# Subcommands whose FIRST POSITIONAL decides read vs write (`git stash list` reads, a bare
# `git stash` pushes; `git submodule status` reads, `git submodule update` writes;
# `git reflog show` reads, `git reflog expire` prunes reflog entries).
_GIT_READ_VERBS = {
    "stash": frozenset({"list", "show"}),
    "worktree": frozenset({"list"}),
    "notes": frozenset({"list", "show"}),
    "submodule": frozenset({"status"}),
    "remote": frozenset({"show", "get-url"}),
    # `git reflog` with no subcommand defaults to `show`, but `expire`, `delete`, `drop`, and
    # `write` all mutate the reflog. Gate on an EXPLICIT read verb; a bare `git reflog` is denied
    # rather than defaulted, since the "no positional" shape here is indistinguishable from a
    # typo of a write verb and the safe direction is loud.
    "reflog": frozenset({"show", "list", "exists"}),
}
# Subcommands that list when read-flagged and CREATE when handed a bare name (`git branch feature`,
# `git tag v1.0`). The flag sets differ per subcommand on purpose: `-a` means --all for branch
# (read) but --annotate for tag (WRITE); `-v` means --verbose for branch (a modifier that does NOT
# stop a create) but --verify for tag (which does).
#
# LIST_MODE, not "read" — the load-bearing distinction, and the one this gate got wrong.
#
#   The old shape allowed a positional whenever ANY read flag was present, on the theory that "a
#   read flag makes the intent explicit". That premise is false, and git does not care what we
#   think the intent was. Probed on git 2.43.0, each of these CREATED a real ref while the guard
#   returned allow: `git tag --sort=refname vX1`, `git tag --format=%(refname) vX2`,
#   `git tag -i vX3`, `git branch --sort=refname bX1`, `git branch -i bX2`, `git branch -v bX3`.
#
#   The flags that are actually safe are the ones that force git into LIST (or VERIFY) mode, which
#   makes every positional a pattern or a commit-ish rather than a new ref name. Pure modifiers —
#   `--sort`, `--format`, `-i`/`--ignore-case`, and branch's `-v`/`--verbose` — change only the
#   output and leave the positional free to name a ref. `--sort=x`/`--format=x` are especially
#   deceptive: the attached `=value` means the flag never consumes the following word.
#
#   So only LIST_MODE members authorize a positional. Anything else — a pure modifier, or a git
#   flag released after this was written — falls through to the no-positional rule and denies.
#   That is what keeps the next new modifier from silently reopening the hole.
_GIT_LIST_LIKE = {
    "branch": {
        "list_mode": frozenset({
            "-a", "-r", "--all", "--remotes", "--list", "--contains", "--no-contains",
            "--merged", "--no-merged", "--show-current", "--points-at",
        }),
        "write": frozenset({
            "-d", "-D", "-m", "-M", "-c", "-C", "-f", "--delete", "--move", "--copy", "--force",
            "--set-upstream-to", "-u", "--unset-upstream", "--track", "-t", "--no-track",
            "--edit-description",
        }),
    },
    "tag": {
        "list_mode": frozenset({
            "-l", "--list", "-n", "--contains", "--no-contains", "--points-at",
            "--merged", "--no-merged", "-v", "--verify",
        }),
        "write": frozenset({
            "-a", "--annotate", "-s", "--sign", "-d", "--delete", "-f", "--force", "-m", "-F",
            "-u", "--local-user", "--create-reflog",
        }),
    },
}
# `git config` writes whenever it is not explicitly reading, so require a read flag.
_GIT_CONFIG_READ = frozenset({
    "--get", "--get-all", "--get-regexp", "--get-urlmatch", "--list", "-l",
})
# git's own global options, permitted between `git` and the subcommand. `-c key=val` is NOT here:
# it injects config into the command's execution, which is a lever we have no need to hand over.
_GIT_GLOBAL_WITH_VALUE = frozenset({"-C", "--git-dir", "--work-tree"})
_GIT_GLOBAL_BARE = frozenset({
    "--no-pager", "-P", "--no-replace-objects", "--literal-pathspecs", "--no-optional-locks",
})

# `gh` read-only subcommand pairs. `gh api` is absent by design: it silently switches to POST when
# given `-f`/`-F` fields, so "read-only gh api" is a shape too easy to get wrong.
# `gh <group> <verb> --web/-w` opens the resource in $BROWSER — launching an application, not a
# read — so the flag disqualifies any otherwise-allowed pair.
_GH_EXECUTION_FLAGS = frozenset({"--web", "-w"})
# `-w` (--web) bundles too (`gh pr view -cw`), so match the letter in a cluster. See
# _short_cluster_has.
_GH_EXECUTION_SHORT = frozenset({"w"})
_GH_READ = {
    "pr": frozenset({"view", "diff", "list", "checks", "status"}),
    "issue": frozenset({"view", "list", "status"}),
    "repo": frozenset({"view"}),
    "run": frozenset({"view", "list"}),
    "release": frozenset({"view", "list"}),
    "search": frozenset({"prs", "issues", "repos", "commits", "code"}),
}

# `find`'s action flags run commands or delete files — the reason `find` cannot simply be a reader.
_FIND_ACTIONS = ("-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint", "-fprintf", "-fls")

# Selected Cloud Foundry CLI v8 observations. _cf_allowed checks their exact arguments, requires
# --recent for logs, and excludes inventory expansion. `target` is bare-form-only because its
# flag form WRITES the target. `cf env` is ABSENT by design: it
# prints the app's full environment — credentials included — to an agent that also holds web
# egress, and that pairing is exactly the exfiltration shape the fleet's doctrine forbids.
# `revisions` lists revision metadata, not droplet GUIDs or environment values. A rollback needs
# separately supplied artifact/configuration evidence; `revision` and `rollback` stay denied.
_CF_READ = frozenset({"app", "events", "logs", "target", "revisions"})

# `gcloud` read-only triage for the GCP migration — the `cf` analog, gated by POSITIONAL PREFIX
# because gcloud nests groups two or three levels deep (`run services list`). Same philosophy as
# every list here: enumerate the reads triage NEEDS, deny the rest. `gcloud auth
# print-access-token` / `print-identity-token` / `application-default print-access-token` and
# `gcloud secrets versions access` print live credentials or secret payloads to an agent that also
# holds egress — the `cf env` shape again — and are not on the list, like every unlisted path.
# Configuration can contain credentials. Only exact reads of reviewed noncredential target
# properties are permitted; broad listings and authentication identity are excluded.
# Release-track prefixes (`gcloud beta …`) shift the
# positional path and deny — fail-loud, add the exact tracked path if a read genuinely needs it.
# A flag value passed as a separate token (`--limit 50`) lands AFTER the matched prefix and is
# inert. A flag BEFORE the command path is denied outright in _gcloud_allowed: the space-separated
# form (`--project foo logging read`) would shift the prefix anyway, but the attached form
# (`--project=foo logging read`) would not — _positionals() skips it — so leading-flag inputs were
# silently prefix-matched until the explicit first-arg check closed the pair. Write the flags
# after the command path (`gcloud logging read … --project=foo`), gcloud's own documented style.
_GCLOUD_READ_PREFIXES = (
    ("run", "services", "list"), ("run", "services", "describe"),
    ("run", "services", "logs", "read"),
    ("run", "revisions", "list"), ("run", "revisions", "describe"),
    ("logging", "read"), ("logging", "logs", "list"),
    ("projects", "describe"),
)
_GCLOUD_TARGET_PROPERTIES = frozenset({
    "project", "core/project", "run/region", "compute/region", "compute/zone",
})
# Flags that make even an allowed gcloud read something we refuse to vouch for:
# `--impersonate-service-account` performs the read AS another identity (an access-path lever, not
# a read), and `--flags-file` loads more flags from a file the guard never sees — the same
# smuggling shape as command substitution, so its mere presence is disqualifying.
_GCLOUD_DENY_FLAGS = frozenset({"--impersonate-service-account", "--flags-file"})


# The generic tail appended to every denial. The SPECIFIC rule that fired is stated first by
# explain(); a denial that cannot say why it fired trains the agent (and the human reading the
# transcript) to treat the guard as weather instead of policy.
_GUIDANCE = (
    "This read-only agent's Bash is limited to an allowlist of read-only commands (git/gh/cf/gcloud "
    "reads plus grep/rg/cat/ls-style filters; `timeout <n> <cmd>`, `date`, `>/dev/null`, and "
    "`2>&1` are permitted shapes). It may not execute code or apply changes — cite the builder's or "
    "CI's evidence and report what needs changing as a finding. A denied command you believe is a "
    "legitimate read is a loud, one-line allowlist fix by PR — never work around the guard."
)
_PRINCIPAL_ENGINEER_GUIDANCE = (
    "principal-engineer shell access is limited to literal read-only `git` and `gh` commands "
    "(with `--no-ext-diff --no-textconv` on diff/show/patch reads, and no `$` expansion, pipes to "
    "external filters, or redirects); use `Read`, `Grep`, and `Glob` for local file search."
)
# Interpreters and build/package entry points get a first-class explanation: this is the denial an
# agent is most tempted to argue with, and the reason is doctrine, not an allowlist gap.
_CODE_RUNNERS = frozenset({
    "python", "python3", "py", "node", "deno", "bash", "sh", "zsh", "dash", "pwsh", "powershell",
    "perl", "ruby", "npx", "npm", "yarn", "pnpm", "make", "cargo", "go", "pytest", "tox", "uv",
    "pip", "pip3", "poetry", "docker", "podman", "source", ".",
})


def _allow() -> NoReturn:
    """Positively assert ALLOW (no stdout, distinctive exit code) and stop."""
    sys.exit(EXIT_ALLOW)


def _deny(reason: str) -> NoReturn:
    """Emit the deny decision on stdout and assert DENY via the exit code."""
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))
    sys.exit(EXIT_DENY)


def _split_segments(tokens: list[str]) -> list[list[str]]:
    """Split a token stream on shell operators into individual commands."""
    segments: list[list[str]] = []
    current: list[str] = []
    for token in tokens:
        if token in _SEPARATORS or (token and all(ch in _SEPARATOR_CHARS for ch in token)):
            segments.append(current)
            current = []
        else:
            current.append(token)
    segments.append(current)
    return [segment for segment in segments if segment]


def _positionals(args: list[str]) -> list[str]:
    return [arg for arg in args if not arg.startswith("-")]


def _short_cluster_has(token: str, letters: frozenset[str]) -> bool:
    """True if a single-dash short-option token bundles any of `letters`.

    Bundled short options are how an exec flag hides behind a benign one: `git grep -nO<cmd>` is
    `-n` + `-O<cmd>`, and `rg -iz` is `-i` + `-z` (--search-zip) — both defeated a naive
    `token in FLAGSET` membership test. We scan the whole cluster (up to any `=`) and treat any
    occurrence of a dangerous letter as present. That OVER-denies the rare case where the letter is
    actually another flag's attached value (`rg -ez` = search for 'z'), which is exactly this
    guard's accepted fail-loud direction: a blocked legitimate read is a one-line allowlist fix, an
    allowed exec is a breach. `--long` options are not clusters and return False here (their exec
    forms are matched by name in the callers).
    """
    if not token.startswith("-") or token.startswith("--"):
        return False
    return any(ch in letters for ch in token[1:].split("=", 1)[0])


def _carries_flag(args: list[str], long_flags: frozenset[str], short_letters: frozenset[str]) -> bool:
    """True if any arg is one of `long_flags` (by name, `=`-value tolerant) or bundles a short letter.

    The one detection mechanism behind every per-command flag gate (git/gh/rg): the auditable
    POLICY stays in each command's named frozensets, only the error-prone matching mechanics live
    here once. Threading the cluster-aware form into every call site by hand is how the bundled-flag
    bypass slipped in; with one predicate that class of fix lands in a single place.
    """
    return any(
        arg.split("=", 1)[0] in long_flags or _short_cluster_has(arg, short_letters)
        for arg in args
    )


def _git_flag_names(args: list[str]) -> set[str]:
    """Normalize flag tokens for membership testing, expanding single-dash clusters.

    Two spellings defeat a plain `token in FLAGSET` test, and both appear in real git usage:
    `--sort=refname` carries its value inline (compare the name only), and `git branch -av` bundles
    `-a` with `-v` in one token. Expanding the cluster letter by letter is what lets `-av` count as
    list-mode via `-a` while a lone `-v` does not. A cluster letter that is really another flag's
    attached value (`git tag -n5` yields a spurious `-5`) is harmless: it simply matches nothing.
    """
    names: set[str] = set()
    for arg in args:
        if not arg.startswith("-"):
            continue
        base = arg.split("=", 1)[0]
        if arg.startswith("--"):
            names.add(base)
        else:
            names.update(f"-{char}" for char in base[1:])
    return names


def _date_reason(args: list[str]) -> str | None:
    """None if this `date` invocation only displays; otherwise why it is refused.

    Short-flag CLUSTERS (`date -uR`) are denied rather than decomposed: a cluster would have to be
    split to prove no set-flag hides in it, and the spelled-out `date -u -R` is one keystroke away.
    Fail-loud over-denial is this guard's accepted direction.
    """
    index = 0
    while index < len(args):
        arg = args[index]
        if arg.startswith("+"):  # a strftime format string: display only
            index += 1
            continue
        if not arg.startswith("-") or arg == "-":
            return (
                f"`date {arg}` is the clock-SETTING operand form (`MMDDhhmm[[CC]YY][.ss]`) — it "
                "writes the system time; display with `date -u`, `date -u +FORMAT`, or "
                "`date -d <when> +FORMAT`"
            )
        base = arg.split("=", 1)[0]
        if base in _DATE_DISPLAY_BARE:
            index += 1
        elif base in _DATE_DISPLAY_WITH_VALUE:
            index += 1 if "=" in arg else 2
        elif arg.startswith(_DATE_ISO_PREFIX) or base == _DATE_ISO_LONG:
            index += 1
        else:
            return (
                f"`date {arg}` is not a known display flag — `--set`/`-s` write the system clock, "
                "and unrecognized flags are denied rather than guessed at"
            )
    return None


def _git_allowed(args: list[str]) -> bool:
    # Step over git's global options to find the subcommand.
    index = 0
    while index < len(args) and args[index].startswith("-"):
        option = args[index]
        base = option.split("=", 1)[0]
        if base in _GIT_GLOBAL_WITH_VALUE:
            index += 1 if "=" in option else 2
        elif option in _GIT_GLOBAL_BARE:
            index += 1
        else:
            return False  # includes `-c key=val`
    if index >= len(args):
        return False
    subcommand, rest = args[index], args[index + 1:]

    if subcommand in _GIT_READ:
        # Even a read subcommand can escape read-only WITHOUT a shell redirect: `--output=<file>` /
        # `-o <file>` writes a report to disk, and `git grep --open-files-in-pager[=CMD]` / `-O<CMD>`
        # (bundled `-nO<CMD>`) executes CMD. Reject every spelling in one check.
        return not _carries_flag(
            rest, _GIT_READ_WRITE_FLAGS | _GIT_READ_EXEC_FLAGS, _GIT_READ_EXEC_SHORT
        )

    if subcommand in _GIT_READ_VERBS:
        verbs = _positionals(rest)
        return bool(verbs) and verbs[0] in _GIT_READ_VERBS[subcommand]

    if subcommand == "config":
        return any(arg.split("=", 1)[0] in _GIT_CONFIG_READ for arg in rest)

    if subcommand in _GIT_LIST_LIKE:
        flags = _GIT_LIST_LIKE[subcommand]
        present = _git_flag_names(rest)
        if present & flags["write"]:
            return False
        # A positional is a CREATE unless a list-mode flag reframes it as a pattern. Note the
        # direction: we require a known-safe flag to permit the positional, rather than trying to
        # enumerate the modifiers that are unsafe — an unknown flag therefore denies.
        if _positionals(rest) and not (present & flags["list_mode"]):
            return False
        return True

    return False


def _gh_allowed(args: list[str]) -> bool:
    # `--web`/`-w` (bundled `-cw`) launches $BROWSER — an app, not a read.
    if _carries_flag(args, _GH_EXECUTION_FLAGS, _GH_EXECUTION_SHORT):
        return False
    positionals = _positionals(args)
    if len(positionals) < 2:
        return False
    group, verb = positionals[0], positionals[1]
    return verb in _GH_READ.get(group, frozenset())


def _rg_allowed(args: list[str]) -> bool:
    # `rg` reads unless a flag runs an external program mid-search: a named exec flag
    # (`--pre`, `--search-zip`, `-z`) or `-z` bundled into a short cluster (`-iz`).
    return not _carries_flag(args, _RG_EXECUTION_FLAGS, _RG_EXECUTION_SHORT)


def _cf_allowed(args: list[str]) -> bool:
    if not args or args[0] not in _CF_READ:
        return False
    if args[0] == "target":
        return args == ["target"]
    if args[0] == "logs":
        if len(args) != 3 or args.count("--recent") != 1:
            return False
        app = args[2] if args[1] == "--recent" else args[1]
    else:
        if len(args) != 2:
            return False
        app = args[1]
    # Require one literal app, not an option, environment expansion, or glob that can become
    # multiple arguments after shell parsing. Quoted whitespace/Unicode names remain usable.
    return bool(app) and not app.startswith("-") and not re.search(r"[$*?\[\]{}~]", app)


def _gcloud_allowed(args: list[str]) -> bool:
    # A leading flag is denied before any prefix matching: `--project=foo logging read` would
    # otherwise prefix-match because _positionals() skips the attached-value flag entirely. See
    # the comment at _GCLOUD_READ_PREFIXES.
    if not args or args[0].startswith("-"):
        return False
    if _carries_flag(args, _GCLOUD_DENY_FLAGS, frozenset()):
        return False
    if args[0] == "config":
        # No section/wildcard listings, alternate configurations, formatting or debug flags.
        return (len(args) == 3 and args[1] in {"list", "get-value"}
                and args[2] in _GCLOUD_TARGET_PROPERTIES)
    positionals = tuple(_positionals(args))
    return any(
        positionals[: len(prefix)] == prefix for prefix in _GCLOUD_READ_PREFIXES
    )


def _segment_reason(segment: list[str]) -> str | None:
    """None if this segment is an allowed read; otherwise the specific rule that denies it.

    The reasons name the rule so the agent's next move is obvious: rephrase into an allowed shape,
    hand the command to a human, or propose the one-line allowlist PR. The policy itself is
    unchanged from the boolean helpers this wraps — only the answer got articulate.
    """
    command, args = segment[0], segment[1:]
    if command in _OS_READ_FORMS:
        return None if tuple(args) in _OS_READ_FORMS[command] else "unsupported OS observation flags"
    # A path to a binary (`/bin/cat`, `./deploy.sh`, `scripts/setup.sh`) is never allowed: the
    # allowlist names commands, and a path is how you smuggle a different one in.
    if "/" in command or "\\" in command or "=" in command:
        return (
            f"`{command}` is a path or assignment in command position — the allowlist names bare "
            "commands only, because a path is how a different binary gets smuggled in"
        )
    if command == "timeout":
        if not args or args[0].startswith("-") or not _TIMEOUT_DURATION.match(args[0]):
            return (
                "`timeout` is allowed only in the flagless form `timeout <duration> <allowed "
                "command>` (e.g. `timeout 30 cf logs my-app --recent`)"
            )
        if len(args) < 2:
            return "`timeout` needs a command to bound: `timeout <duration> <allowed command>`"
        return _segment_reason(args[1:])
    if command == "date":
        return _date_reason(args)
    if command == "git":
        if _git_allowed(args):
            return None
        return (
            "this `git` form is not an allowed read: only read subcommands (log, diff, show, "
            "status, blame, …) without write verbs or output/pager-exec flags (`-o`, `--output`, "
            "`-O`, `--open-files-in-pager`) are permitted"
        )
    if command == "gh":
        if _gh_allowed(args):
            return None
        if args and _positionals(args)[:1] == ["api"]:
            return (
                "`gh api` silently switches to POST with `-f`/`-F` fields, so no shape of it is "
                "on the read-only list — hand the exact call to a human or evidence job"
            )
        return (
            "this `gh` form is not an allowed read: only view/list/diff/checks/status pairs "
            "without `--web`/`-w` are permitted"
        )
    if command == "rg":
        if _rg_allowed(args):
            return None
        return (
            "this `rg` form carries an exec-capable flag (`--pre`, `--hostname-bin`, "
            "`-z`/`--search-zip`) that runs a program mid-search — drop the flag"
        )
    if command == "uniq":
        if all(arg in _UNIQ_FILTER_FLAGS or re.fullmatch(r"-[cduiz]+", arg) for arg in args):
            return None
        return (
            "`uniq` is stdin-to-stdout only with count/repeated/unique/ignore-case/zero-terminated "
            "flags; file operands can overwrite an output file — use `cat INPUT | uniq`"
        )
    if command == "file":
        if not _carries_flag(args, _FILE_WRITE_FLAGS, _FILE_WRITE_SHORT):
            return None
        return (
            "this `file` form carries `-C`/`--compile`, which writes a compiled magic file — "
            "drop the compile flag for a read-only inspection"
        )
    if command == "cf":
        if _cf_allowed(args):
            return None
        first = _positionals(args)[:1]
        if first in (["env"], ["ssh"]):
            return (
                f"`cf {first[0]}` exposes credentials or a live shell to an agent that also holds "
                "egress — a human runs it and pastes the sanitized excerpt"
            )
        return (
            "this `cf` form is not an allowed read: use bare `cf target`, `cf app <app>`, "
            "`cf events <app>`, `cf logs <app> --recent`, or `cf revisions <app>` with one literal "
            "app and no other flags — inventory, streaming, credentials and mutations are denied"
        )
    if command == "gcloud":
        if _gcloud_allowed(args):
            return None
        return (
            "this `gcloud` form is not on the read allowlist (run services/revisions "
            "list/describe/logs, logging read, projects describe, config list/get-value — flags "
            "after the command path, no `--impersonate-service-account`/`--flags-file`); "
            "credential-printing and secret-access paths are denied by doctrine, not oversight"
        )
    if command == "find":
        if not any(arg.startswith(_FIND_ACTIONS) for arg in args):
            return None
        return (
            "`find` with an action flag (`-exec`, `-delete`, `-fprint`, …) runs commands or "
            "writes files — use plain `find` and pipe to a reader"
        )
    if command == "dig":
        if not _carries_flag(args, _DIG_FILE_FLAGS, _DIG_FILE_SHORT):
            return None
        return (
            "`dig` with `-f` (batch file), `-k` (key file), or `-y` (TSIG secret) reads local "
            "files or secrets into DNS queries — query a literal hostname instead"
        )
    if command in _SIMPLE_READERS:
        return None
    if command in _CODE_RUNNERS:
        return (
            f"`{command}` executes code — tests, scripts, builds, and package managers are never "
            "read-only, whatever the command looks like"
        )
    return f"`{command}` is not on the read-only allowlist"


def _tokenize(line: str, *, comments: bool = True) -> list[str]:
    """Tokenize one line, with shell operators as their OWN tokens.

    `shlex.split` is the obvious choice and it is WRONG here: it splits on whitespace only, so
    `echo hi; git push` comes back as ['echo', 'hi;', 'git', 'push'] — one command, starting with an
    allowed reader, and the `git push` rides in behind it. That bypasses the entire allowlist, which
    is exactly the silent-allow failure this guard exists to prevent (caught by the corpus below).
    `punctuation_chars=True` makes shlex emit `;`, `|`, `||`, `&&`, `(`, `)` as separate tokens,
    while still honouring quotes — so an operator inside a quoted search pattern stays part of its
    argument and never splits anything.
    """
    lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    # The allowlist keeps # literal: shlex otherwise truncates ledger#; and hides a later command.
    # The separate fleet credential scanner retains its existing comment handling.
    if not comments:
        lexer.commenters = ""
        lexer.whitespace = " \t"
    return list(lexer)


def _line_reason(line: str) -> str | None:
    """None if every segment of one line is an allowed read; otherwise the first denial reason."""
    try:
        for match in _SHELL_WORD.finditer(line):
            raw_word = match.group()
            if any(char in raw_word for char in "'\"\\"):
                word = shlex.split(raw_word, comments=False)[0]
                if word and all(char in _PUNCTUATION for char in word):
                    return "quoted or escaped operator-shaped arguments are not supported"
        line = _READ_REDIRECT.sub(lambda match: "" if match.group("redirect") else match.group(), line)
        tokens = _tokenize(line, comments=False)
    except ValueError:
        return "unbalanced quotes — the guard cannot parse the command, so it cannot vouch for it"
    for token in tokens:
        if token in _SEPARATORS or not token:
            continue
        if all(ch in _PUNCTUATION for ch in token):
            # Anything not consumed by the raw harmless-redirect pass fails closed. shlex may
            # have removed quotes, so even a literal operator-shaped argument is ambiguous here.
            if "<" in token or ">" in token:
                return (
                    f"the redirection `{token}` — only `>/dev/null` (any fd) and `2>&1` are "
                    "permitted; return results in the conversation instead of writing files"
                )
            return f"the shell grouping operator `{token}` — subshells are not permitted"
    segments = _split_segments(tokens)
    if not segments:
        return "no recognizable command"
    for segment in segments:
        reason = _segment_reason(segment)
        if reason is not None:
            return reason
    return None


def explain(command: str) -> str | None:
    """None if `command` is entirely allowed reads; otherwise the specific rule that denies it.

    No rule is agent-specific since `observability-engineer` left the roster, so no agent is
    passed; a future per-agent extra would add that parameter back with its first rule.
    """
    if re.search(r"[\x00-\x08\x0b-\x1f\x7f]", command):
        return "Bash commands may not contain control characters other than tab and newline"
    if grafana_helper_allowed(command):
        return None
    if not command.strip(" \t\n"):
        return None  # nothing to run
    if re.search(r"\$(?:env:|\{)?GRAFANA_SA_TOKEN\b|\bglsa_", command, re.IGNORECASE):
        return "use the installed Grafana read helper; it handles authentication internally"
    normalized = _SIMPLE_VAR.sub(r"$\1", command)
    structure = _STRUCTURE_DENY.search(normalized)
    if structure:
        return (
            f"the shell construct `{structure.group(0)}` — command substitution, backticks, "
            "`${...}` beyond a plain `${NAME}`, and backgrounding smuggle a second command past "
            "the allowlist (inside double quotes too), so their presence is disqualifying"
        )
    # Split only on Bash's LF separator. str.splitlines() would discard literal CR/Unicode
    # operands. Multiline quoted strings still fail closed instead of being interpreted.
    for line in normalized.split("\n"):
        if not line.strip(" \t"):
            continue
        reason = _line_reason(line)
        if reason is not None:
            return reason
    return None


_GIT_LOG_DIFF_FLAGS = frozenset({
    "-p", "-u", "-U", "--patch", "--unified", "--patch-with-raw", "--patch-with-stat",
    "--ext-diff", "--textconv", "--stat", "--numstat", "--shortstat", "--dirstat",
    "--summary", "-S", "-G", "-L", "--cc", "-c",
})


def _principal_git_patch_reason(args: list[str]) -> str | None:
    """Require --no-ext-diff and --no-textconv on diff/patch reads for principal-engineer."""
    index = 0
    while index < len(args) and args[index].startswith("-"):
        option = args[index]
        base = option.split("=", 1)[0]
        if base in _GIT_GLOBAL_WITH_VALUE:
            index += 1 if "=" in option else 2
        elif option in _GIT_GLOBAL_BARE:
            index += 1
        else:
            return None
    if index >= len(args):
        return None
    subcommand, rest = args[index], args[index + 1:]
    before_dd = rest[: rest.index("--")] if "--" in rest else rest
    flags = _git_flag_names(before_dd)
    if flags & {"--ext-diff", "--textconv"}:
        return (
            f"`git {subcommand}` in principal-engineer may not pass `--ext-diff` or `--textconv`"
        )
    is_stash_show = subcommand == "stash" and _positionals(before_dd)[:1] == ["show"]
    needs_safe_diff = (
        subcommand in {"diff", "show", "diff-tree", "whatchanged"}
        or is_stash_show
        or (subcommand == "log" and bool(flags & _GIT_LOG_DIFF_FLAGS))
    )
    if needs_safe_diff and not {"--no-ext-diff", "--no-textconv"} <= flags:
        return (
            f"`git {subcommand}` in principal-engineer requires `--no-ext-diff --no-textconv` "
            "before `--` so `.gitattributes` / `.git/config` drivers cannot execute scripts"
        )
    return None


def _principal_engineer_reason(command: str, *, powershell: bool = False) -> str | None:
    """Restrict principal-engineer to literal read-only git and gh commands."""
    if "$" in command:
        return "shell variable expansion (`$`) is not permitted for principal-engineer"
    if powershell:
        if "|" in command:
            return (
                "pipelines (`|`) are not permitted for principal-engineer in PowerShell; "
                "run one literal `git` or `gh` command"
            )
        ps_token = r'''(?:"[^"\r\n]*"|'[^'\r\n]*'|[A-Za-z0-9_./:=,?*%+\\-]+)'''
        words = [
            w[1:-1] if w.startswith(('"', "'")) else w
            for w in re.findall(ps_token, command.strip())
        ]
        if not words:
            return None
        binary = words[0].lower().removesuffix(".exe")
        if binary not in _PRINCIPAL_ENGINEER_COMMANDS:
            return (
                f"`{words[0]}` is not permitted for principal-engineer; "
                "use read-only `git` or `gh` commands (or `Read`/`Grep`/`Glob` for local files)"
            )
        return _principal_git_patch_reason(words[1:]) if binary == "git" else None
    for line in command.split("\n"):
        if not line.strip(" \t"):
            continue
        cleaned = _READ_REDIRECT.sub(
            lambda match: "" if match.group("redirect") else match.group(), line
        )
        try:
            tokens = _tokenize(cleaned, comments=False)
        except ValueError:
            return "unbalanced quotes — the guard cannot parse the command"
        for segment in _split_segments(tokens):
            if not segment:
                continue
            if segment[0] not in _PRINCIPAL_ENGINEER_COMMANDS:
                return (
                    f"`{segment[0]}` is not permitted for principal-engineer; "
                    "use read-only `git` or `gh` commands (or `Read`/`Grep`/`Glob` for local files)"
                )
            if segment[0] == "git":
                patch_reason = _principal_git_patch_reason(segment[1:])
                if patch_reason is not None:
                    return patch_reason
    return None


def copilot_read_allowed(command: str) -> bool:
    """True when a command the PowerShell grammar rejects is still a documented host read.

    Copilot's integrated terminal is one entry point for both hosts, so it classifies with the
    restricted PowerShell grammar first. That grammar denies the macOS spellings the
    sre-assistant native-observations list advertises, which would make the documented time and DNS
    observations unusable on a macOS execution host. Widening is deliberately narrow: the fixed
    OS forms and the two POSIX heads above.
    """
    stripped = command.strip()
    if any(stripped == " ".join((name, *args))
           for name, forms in _OS_READ_FORMS.items() for args in forms):
        return True
    try:
        tokens = _tokenize(stripped)
    except ValueError:
        return False  # unlexable is not a read; the caller's deny stands
    # The head gates which classifier may speak. Everything after it is still judged by the full
    # Bash pipeline, so `date -u; rm -rf /` dies on the second segment rather than riding in.
    if not tokens or tokens[0] not in _COPILOT_POSIX_READERS:
        return False
    # `dig` is admitted only in the advertised flagless `dig <name>` shape. Bash's allowlist takes
    # `dig` from _SIMPLE_READERS and accepts its flags, which includes the batch-file form
    # `dig -f <path>` -- a file whose every line leaves as a DNS query. That is a pre-existing
    # Bash-path property, not one this narrower entry point needs to reproduce.
    if tokens[0] == "dig" and any(token.startswith("-") for token in tokens[1:]):
        return False
    return explain(stripped) is None


# --- fleet-wide credential deny ---------------------------------------------------------------
# HONEST SCOPE, stated before the code so nobody mistakes what this buys: it is a DENYLIST, the
# shape this file argues against for read-only containment, and it is a TRIPWIRE, not a boundary.
# It cannot be complete — `cf curl` on an arbitrary v3 path, a wrapper script, a base64 round-trip,
# or any tool that reads the same API reaches the same bytes. OS-level credential scoping stays the
# load-bearing control. What it does buy: the paths a helpful agent actually reaches for stop being
# prose in four agent bodies, in every lane rather than only the guarded one.
#
# Two deliberate limits keep it from breaking the build lanes it now covers:
#   * It fires only on a POSITIVE match over lexed tokens, so quoted data is never a command —
#     `rg "cf env" docs/` is one token and matches nothing.
#   * A line that will not lex is NOT a denial here. The guarded lane's allowlist already denies
#     what it cannot parse; denying every unparseable command in the unguarded build lanes (a
#     heredoc, an unbalanced quote in a commit message) would break ordinary work for no gain.
# Matching is by ADJACENCY, not command position: `xargs cf env`, `sudo cf env`, and `$(cf env app)`
# are the same disclosure as a bare `cf env`. The accepted over-reach is a contrived `echo cf env`,
# which denies loudly with the rule that fired.
_ASSIGNMENT = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)=")
_TRACE_OFF = frozenset({"", "false", "0", "no", "off"})
_RELEASE_TRACKS = frozenset({"alpha", "beta"})
_CF_CREDENTIAL_SUBCOMMANDS = {
    "env": "`cf env` prints the app's full environment, VCAP_SERVICES credentials included",
    "e": "`cf e` is `cf env`, which prints the app's environment with its credentials",
    "service-key": "`cf service-key` prints a service instance's live credentials",
    "sk": "`cf sk` is `cf service-key`, which prints live service credentials",
}
# The Grafana helper's per-user settings file holds its token. Matched on the raw line, because
# POSIX lexing drops PowerShell's backslash separators; a search naming the path is the accepted
# over-reach, and Read/Grep/Glob never reach this hook.
_GRAFANA_SETTINGS = re.compile(r"\.config[\\/]+save-toolkit|save-toolkit[\\/]+grafana\.env", re.IGNORECASE)


def _strip_substitution(token: str) -> str:
    """The command word inside `$(...)` or backticks, so a substitution is not a hiding place."""
    return token.strip("`").lstrip("$(").rstrip(")")


def _executable_name(token: str) -> str:
    """A command word reduced to its basename: `/usr/local/bin/cf` and `./cf` are both `cf`.

    Applied ONLY to the token being tested as the executable, never to the arguments after it.
    Basenaming everything would make `rg cf docs/env` look like `cf env` — a search turned into a
    credential read by a path that happens to end in the subcommand's name.
    """
    word = _strip_substitution(token)
    for separator in ("/", "\\"):
        word = word.rpartition(separator)[2] or word
    return word


def _assignment_prefix(segment: list[str]) -> list[str]:
    """The leading `VAR=value` assignments of one segment, including after `env`/`export`.

    Position is the whole point: `CF_TRACE=1 cf apps` sets the variable, while `rg CF_TRACE=true .`
    only reads about it. Scanning every token for an assignment shape denied the search.
    """
    index = 0
    while index < len(segment) and _executable_name(segment[index]) in ("env", "export"):
        index += 1
    prefix: list[str] = []
    while index < len(segment) and _ASSIGNMENT.match(segment[index]):
        prefix.append(segment[index])
        index += 1
    return prefix


def _gcloud_credential_reason(words: list[str]) -> str | None:
    words = [word for word in words if word not in _RELEASE_TRACKS]
    if not words:
        return None
    head, rest = words[0], words[1:]
    if head == "config" and rest and rest[0] in {"list", "get-value", "get"}:
        if len(rest) != 2 or rest[1] not in _GCLOUD_TARGET_PROPERTIES:
            return "`gcloud config` reads must select one reviewed noncredential target property"
    if head == "auth" and any(
        word in ("print-access-token", "print-identity-token") for word in rest
    ):
        return "`gcloud auth print-access-token`/`print-identity-token` prints a live OAuth token"
    if head == "secrets" and "access" in rest:
        return "`gcloud secrets versions access` prints a secret's payload"
    if head == "kms" and "decrypt" in rest:
        return "`gcloud kms decrypt` returns decrypted plaintext"
    return None


def _credential_reason_for_tokens(tokens: list[str]) -> str | None:
    for token in _assignment_prefix(tokens):
        # Each prefix token matched `NAME=`, and a name holds no `=`, so this split is that match.
        name, _, value = token.partition("=")
        if name == "CF_TRACE" and value.strip().strip("\"'").lower() not in _TRACE_OFF:
            return (
                "`CF_TRACE` dumps the whole CF API exchange, bearer token included, into the "
                "transcript"
            )
    words = [_strip_substitution(token) for token in tokens]
    for index, word in enumerate(words):
        following = [item for item in words[index + 1:] if item and not item.startswith("-")]
        if not following:
            continue
        executable = _executable_name(word)
        if executable == "cf":
            reason = _CF_CREDENTIAL_SUBCOMMANDS.get(following[0])
            if reason is not None:
                return reason
            if following[0] == "curl" and any(
                "env" in item or "credential" in item for item in following[1:]
            ):
                return (
                    "`cf curl` on an env or credential endpoint returns the same secrets `cf env` "
                    "does"
                )
        elif executable == "gcloud":
            reason = _gcloud_credential_reason(following)
            if reason is not None:
                return reason
    return None


def credential_reason(command: str) -> str | None:
    """The rule denying a credential-printing command, or None when nothing matched."""
    if not command.strip():
        return None
    if _GRAFANA_SETTINGS.search(command):
        return "the Grafana helper's settings file holds its token; only the helper reads it"
    # Bash joins a backslash-continued line before running it, so the scanner must too: `cf \`
    # newline `env checkout` reached the API while the first physical line failed to lex and the
    # second carried no `cf` (Codex review, PR #216). Collapsing can only widen what is seen; a
    # continuation inside a quoted string still lexes to one token and still matches nothing.
    joined = command.replace("\\\r\n", " ").replace("\\\n", " ")
    for line in joined.splitlines():
        if not line.strip():
            continue
        try:
            tokens = _tokenize(line)
        except ValueError:
            continue  # not a match; see the honest-scope note above
        for segment in _split_segments(tokens):
            reason = _credential_reason_for_tokens(segment)
            if reason is not None:
                return reason
    return None


def _copilot_payload(data: dict[object, object]) -> tuple[str | None, dict[object, object], str | None] | None:
    """Normalize snake_case and Copilot native camelCase PreToolUse payloads."""
    raw_tool_name = data.get("tool_name")
    camel_tool_name = data.get("toolName")
    if not isinstance(raw_tool_name, str | None) or not isinstance(camel_tool_name, str | None):
        return None
    if raw_tool_name is not None and camel_tool_name is not None and raw_tool_name != camel_tool_name:
        return None
    tool_name = raw_tool_name if raw_tool_name is not None else camel_tool_name

    raw_agent = data.get("agent_type")
    camel_agent = data.get("agentType")
    if not isinstance(raw_agent, str | None) or not isinstance(camel_agent, str | None):
        return None
    if raw_agent is not None and camel_agent is not None and raw_agent != camel_agent:
        return None
    agent = raw_agent if raw_agent is not None else camel_agent

    raw_input = data.get("tool_input")
    camel_args: object = data.get("toolArgs")
    if isinstance(camel_args, str):
        try:
            camel_args = json.loads(camel_args)
        except ValueError:
            return None
        if not isinstance(camel_args, dict):
            return None
    if not isinstance(raw_input, dict | None) or not isinstance(camel_args, dict | None):
        return None
    if raw_input is not None and camel_args is not None and raw_input != camel_args:
        return None
    tool_input: dict[object, object] = (
        raw_input if raw_input is not None else (camel_args if camel_args is not None else {})
    )
    return tool_name, tool_input, agent


def main() -> None:
    try:
        # Read raw bytes and decode with utf-8-sig so a leading BOM (which some Windows shells
        # and pipes prepend) is stripped reliably, regardless of the locale encoding.
        raw = sys.stdin.buffer.read().decode("utf-8-sig", errors="replace")
        data = json.loads(raw) if raw.strip() else {}
    except Exception:
        # Never vouch for input you could not read. _allow() here (the old behavior) positively
        # certified a truncated GUARDED payload as safe — GOV-001. Exit indeterminate so the hook
        # falls through to its blanket deny instead. See the EXIT_INDETERMINATE comment.
        sys.exit(EXIT_INDETERMINATE)
    if not isinstance(data, dict):
        # Parseable JSON that is not the documented dict envelope (e.g. a bare list) is equally
        # unreadable to the scoping logic below — before this check it crashed on `.get` and only
        # failed safe by accident of the hook treating a traceback's exit 1 as not-its-guard.
        sys.exit(EXIT_INDETERMINATE)

    copilot = sys.argv[1:] == ["--copilot"]
    if sys.argv[1:] and not copilot:
        sys.exit(EXIT_INDETERMINATE)
    if copilot:
        parsed = _copilot_payload(data)
        if parsed is None:
            sys.exit(EXIT_INDETERMINATE)
        copilot_tool, copilot_input, copilot_agent = parsed
        # This entry point is attached to sre-assistant's own VS Code agent hook. It must not
        # depend on Claude's undocumented agent_type field, nor be installed session-wide.
        terminals = {
            "run_in_terminal", "runterminalcommand", "runinterminal",
            "execute/runinterminal", "bash", "powershell", "shell",
        }
        if (isinstance(copilot_tool, str) and copilot_tool.lower() in terminals) or "command" in copilot_input:
            copilot_command = copilot_input.get("command")
            if not isinstance(copilot_command, str) or not copilot_command.strip():
                sys.exit(EXIT_INDETERMINATE)
            credential = credential_reason(copilot_command)
            if credential is not None:
                _deny(
                    f"Blocked by the fleet credential rule: {credential}. Ask the human owner to "
                    "run it and paste a sanitized excerpt; never route a live credential through "
                    "an agent's context."
                )
            # Copilot's integrated terminal can be configured independently of host OS. Use
            # the restricted grammar on every host; POSIX-only observation forms are literal.
            reason = explain_powershell(copilot_command, shell_independent=True)
            if reason is not None and copilot_read_allowed(copilot_command):
                reason = None
            if reason is None and copilot_agent in _PRINCIPAL_ENGINEER_AGENTS:
                reason = _principal_engineer_reason(copilot_command, powershell=True)
            if reason:
                if copilot_agent in _PRINCIPAL_ENGINEER_AGENTS:
                    _deny(f"Blocked by the read-only agent allowlist guard: {reason}. {_PRINCIPAL_ENGINEER_GUIDANCE}")
                _deny("Blocked by the SRE command guard: " + reason)
        _allow()

    tool_name = data.get("tool_name")
    agent = data.get("agent_type")
    tool_input = data.get("tool_input")
    if tool_input is None:
        tool_input = {}
    # A field present with the wrong type is unreadable in the same way; null still means absent.
    # tool_name and agent_type decide scoping: an unhashable one crashed the membership tests with
    # exit 1, and an agent_type of another type (a numeric id, an object) read as "some other
    # agent" and was allowed — a silent disarm if the undocumented field ever changes shape.
    if not (isinstance(tool_input, dict) and isinstance(tool_name, str | None)
            and isinstance(agent, str | None)):
        sys.exit(EXIT_INDETERMINATE)
    if tool_name not in {"Bash", "PowerShell"}:
        _allow()

    # The plugin hook is session-wide, so scope here before inspecting the command. The main loop
    # carries NO `agent_type`
    # key, so the user's own Bash exits here and is never inspected.
    command = tool_input.get("command")
    if command is None:
        command = ""  # an absent command is nothing to run
    elif agent in FLEET_AGENTS and not isinstance(command, str):
        # Every lane inspected below reads the command as text, the guarded one included (it is a
        # fleet lane). A number, list or object is not a command the guard can vouch for: a truthy
        # one used to crash with exit 1, and a falsy one read as empty and was allowed.
        sys.exit(EXIT_INDETERMINATE)

    # Fleet-wide first: every roster lane, not only the guarded one. The main loop is still
    # exempt — this rule is addressed to the fleet's agents, and denying a human's own
    # `cf env` in their own terminal is over-reach the fleet has no standing to impose.
    if agent in FLEET_AGENTS:
        credential = credential_reason(command)
        if credential is not None:
            _deny(
                f"Blocked by the fleet credential rule: {credential}. Ask the human owner to "
                "run it and paste a sanitized excerpt; never route a live credential through "
                "an agent's context."
            )

    if agent not in GUARDED_AGENTS:
        # Contract canary. `agent_type` is undocumented. If it is renamed upstream, every payload
        # starts looking like the main loop and the guard would quietly stop guarding — precisely
        # the silent-disarm class of bug this fleet hardened against in test_hook_wiring.py. So when
        # the payload still identifies a guarded agent under some OTHER key, yet no `agent_type`
        # did, treat the contract as broken and fail CLOSED.
        #
        # The check is deliberately keyed, not a substring search over the envelope:
        #   * `tool_input` is excluded outright — the command is attacker- and user-controlled
        #     text, and scanning it would deny an ordinary main-session command that merely
        #     MENTIONS the agent (`git commit -m "fix save-toolkit:sre-assistant"`).
        #   * only keys whose NAME contains "agent" are consulted, and only for exact GUARDED
        #     values, so `cwd`/`transcript_path` — which could legitimately contain an agent's name
        #     as a directory component — can never trip it.
        # Residual: a rename of the identity key itself to a name without "agent" in it is not
        # caught here. This fleet ships no automated probe for it; it is caught only by re-probing
        # the live PreToolUse payload shape after a Claude Code upgrade, the manual step the
        # SCOPING CONTRACT note at the top of this file requires. test_hook_wiring.py exercises the
        # payload shapes we know, but a genuinely new key name is an upstream contract change no
        # offline test can anticipate.
        # Second canary, same silent-disarm class on a different axis: the PLUGIN can be renamed
        # under us. `agent_type` still arrives, still namespaced, but with a namespace PLUGIN_NAME
        # no longer spells — so the exact-match above misses and the `agent is None` canary below
        # never fires, because `agent_type` is present. The guard would hand `sre-assistant`
        # unguarded Bash while looking perfectly healthy. A namespaced
        # payload whose BARE name is guarded is unambiguously one of our agents under a moved
        # namespace, so deny and say which constant to fix.
        #
        # Trade-off, accepted deliberately: an unrelated plugin shipping its own agent named `sre-assistant`
        # is denied too. That is over-reach, but it is loud, self-explanatory, and one constant
        # away from resolution — whereas the alternative is this fleet's read-only boundary
        # disappearing silently on a rename.
        if isinstance(agent, str) and ":" in agent and agent.rsplit(":", 1)[-1] in GUARDED_AGENT_NAMES:
            _deny(
                f"Blocked: the read-only guard saw a guarded agent under an unrecognized plugin "
                f"namespace ({agent!r}), but PLUGIN_NAME in scripts/readonly-guard.py is still "
                f"{PLUGIN_NAME!r}. The plugin was most likely renamed without updating the guard. "
                "The guard fails closed rather than silently stop guarding. Update PLUGIN_NAME to "
                "match the installed plugin."
            )
        if agent is None and any(
            "agent" in key.lower() and isinstance(value, str) and value in GUARDED_AGENTS
            for key, value in data.items()
            if key != "tool_input"
        ):
            _deny(
                "Blocked: the read-only guard could not identify the calling agent. The PreToolUse "
                "payload named a guarded agent but carried no 'agent_type' field, so the hook payload "
                "contract has changed. The guard fails closed rather than silently stop guarding. "
                "Re-probe the payload shape after the CLI upgrade and update GUARDED_AGENTS in "
                "scripts/readonly-guard.py."
            )
        _allow()

    is_ps = tool_name == "PowerShell"
    reason = explain_powershell(command) if is_ps else explain(command)
    if reason is None and agent in _PRINCIPAL_ENGINEER_AGENTS:
        reason = _principal_engineer_reason(command, powershell=is_ps)
    if reason is not None:
        guidance = _PRINCIPAL_ENGINEER_GUIDANCE if agent in _PRINCIPAL_ENGINEER_AGENTS else _GUIDANCE
        _deny(f"Blocked by the read-only agent allowlist guard: {reason}. {guidance}")
    _allow()


if __name__ == "__main__":
    main()
