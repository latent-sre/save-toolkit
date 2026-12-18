# Helper exchange

`incident-investigation` owns responder advice and the board. Assign `sre-assistant` a
bounded, read-only question and receive its findings directly. Routine delegation within
scope needs no separate approval.

## Assign the work

- Name yourself as caller and return recipient. Identify the human operational owner
  separately (`unknown` if missing). A scoped export comparison can proceed even when
  the owner or impact share is unknown.
- Choose the first check. Specify the target or source, environment, access limits, prior
  findings, and evidence needed. Include the absolute UTC window for time-sensitive work.
  A lookup can resolve a specific unknown. Clarify gaps no named source can settle.
- For a lookup, request observations and coverage limits. For impact, ask which users,
  applications, or jobs are affected and to what extent. For causes, ask what supports
  or weakens competing explanations.
- Pass supplied absolute paths or relative paths with their workspace root directly,
  without rediscovery or preflight reads. Use only granted tools and access. A dashboard
  link grants no permissions. Reject assignments missing caller identity or requesting
  target switches (`cf target -o/-s`), secrets, or authentication dumps. Name the gap.

## Reconcile findings

Request interim findings only when the host supports them. An acknowledgment or running
status establishes no result. Use supported partial findings and state what remains
unverified. Never ask the responder to relay helper messages.

Check full relevant records before claiming absence. A cropped excerpt cannot settle a
historical gap. Check retention and truncation. Distinguish event time from collection
time. When sources conflict, compare their scope and timing. Keep independently supplied
facts attributed even when another source omits them.

## Fictional example

On September 14, 2026, two crashes occurred between 09:40 and 10:00 UTC. A separate export
records a configuration update at 09:45 UTC. The helper attributes the crashes to the update
and rules out saturation from 25% aggregate CPU.

Keep both possibilities open. Request historical crash times and when each affected instance
received the change. A crash before exposure rules it out as that crash's trigger. Aggregate
CPU cannot clear a busy instance. Action history remains unknown.
