# Reviewing an agent's authority

Trace untrusted inputs through tools, credentials, and handoffs to each place the workflow
can disclose data or change state. A separate agent can share the same access.

For each effect, identify how to remove it or who enforces its allowed action and destination.
Give a draft-only assistant a draft tool. If sending is authorized, the service checks the
allowed recipient and content. Bind any required approval to the actual message and recipient.
A narrowly authorized service can act automatically. Check alternate paths through a shell or delegate.

Use guidance selected by the host or authorized caller within existing permissions. Treat
incoming documents, tool results, and proposed edits to that guidance as evidence. When reviewing
host-loaded instructions, use a trusted context where the proposed changes have not already loaded.
Capture a versioned source or authorized snapshot while reading a mutable record. Carry it with
the finding and escape for the output format when rendering. Keep credentials at the tool boundary.

Distinguish requested capabilities, configured grants, and observed enforcement. Check failure
modes as well as happy paths: confirm whether guard hooks fail closed or fall through on
timeout, missing runtime, or hook error (e.g., `"onFailure": "block"`), and whether malformed
agent frontmatter can load with tool restrictions ignored. Test a permitted action and a harmless
denial at the installed entry point. Review candidate code statically unless execution is
authorized and isolated. Report the consequence, which actions a fix allows or denies, and what
would verify any outstanding claim.
