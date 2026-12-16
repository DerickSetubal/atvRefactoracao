# Simcore engine and replay

`Engine` owns one simulation instance. Create it with `NewEngine(seed)` or inject
movement, combat, and story systems with `NewEngineWithSystems`. The seed is
recorded in checksums and snapshots; the current simulation has no random
behavior, so it does not change initial world state.

Use `SubmitCommand` to queue commands identified by `(CommandID, TickTarget)`.
Submitting an identical command again is a no-op; reusing the key with a
different input mask returns `ErrCommandConflict`. `Advance` accepts only the
next sequential tick and returns its deterministic SHA-256 state checksum.
Retrying an already advanced tick does not advance the engine again. `Replay`
validates its command batch before enqueuing it, then advances and returns one
checksum result per tick.

`Snapshot` returns a restorable state, including pending and processed command
ledgers. `Snapshots` exposes a bounded history (eight entries by default), with
an initial snapshot and periodic snapshots at the configured interval.
`RestoreEngine` verifies the version and checksums before restoring the state
and ledgers; injected systems are supplied again by the caller.

`Step` is the direct, sequential stepping API and returns an error for invalid
delta time or an exhausted tick counter. The legacy `SimInit`/`SimStep` C ABI
remains an adapter around a mutex-protected engine instance in `sim_cgo.go`.
