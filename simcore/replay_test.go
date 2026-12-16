package main

import (
	"errors"
	"fmt"
	"testing"
)

func mustStep(t testing.TB, engine *Engine, inputMask uint32, dt float32, out []Snapshot) int32 {
	t.Helper()
	n, err := engine.Step(inputMask, dt, out)
	if err != nil {
		t.Fatal(err)
	}
	return n
}

func replayCommands(ticks uint64) []Command {
	commands := make([]Command, 0, ticks+ticks/12)
	for tick := uint64(1); tick <= ticks; tick++ {
		var mask uint32
		if tick <= 80 {
			mask |= InputRight
		}
		if tick%18 < 9 {
			mask |= InputAttack
		}
		if tick == 31 {
			mask |= InputJump
		}
		commands = append(commands, Command{
			CommandID:  fmt.Sprintf("input-%03d", tick),
			TickTarget: tick,
			InputMask:  mask,
		})
		if tick%12 == 0 {
			commands = append(commands, Command{
				CommandID:  fmt.Sprintf("parry-%03d", tick),
				TickTarget: tick,
				InputMask:  InputParry,
			})
		}
	}
	return commands
}

func TestCommandDeduplicationAndTickRetry(t *testing.T) {
	engine := NewEngine(17)
	command := Command{CommandID: "move-1", TickTarget: 1, InputMask: InputRight}
	accepted, err := engine.SubmitCommand(command)
	if err != nil || !accepted {
		t.Fatalf("first command: accepted=%v err=%v", accepted, err)
	}
	accepted, err = engine.SubmitCommand(command)
	if err != nil || accepted {
		t.Fatalf("duplicate command: accepted=%v err=%v", accepted, err)
	}
	if _, err := engine.SubmitCommand(Command{CommandID: command.CommandID, TickTarget: 1, InputMask: InputLeft}); !errors.Is(err, ErrCommandConflict) {
		t.Fatalf("conflicting duplicate error = %v", err)
	}

	result, err := engine.Advance(1, 1./60, nil)
	if err != nil || !result.Advanced || result.Duplicate {
		t.Fatalf("advance: result=%+v err=%v", result, err)
	}
	checksum := engine.Checksum()
	retry, err := engine.Advance(1, 1./60, nil)
	if err != nil || !retry.Duplicate || retry.Advanced || engine.Tick() != 1 || engine.Checksum() != checksum {
		t.Fatalf("tick retry changed state: result=%+v err=%v", retry, err)
	}
	if accepted, err := engine.SubmitCommand(command); err != nil || accepted {
		t.Fatalf("processed command retry: accepted=%v err=%v", accepted, err)
	}
	if _, err := engine.SubmitCommand(Command{CommandID: "late", TickTarget: 1}); !errors.Is(err, ErrCommandTargetPassed) {
		t.Fatalf("unknown late command error = %v", err)
	}
}

func TestReplayChecksumsAreStableAcrossCommandOrder(t *testing.T) {
	commands := replayCommands(120)
	first := NewEngine(2026)
	firstResults, err := first.Replay(commands, 120, 1./60)
	if err != nil {
		t.Fatal(err)
	}

	reversed := append([]Command(nil), commands...)
	for left, right := 0, len(reversed)-1; left < right; left, right = left+1, right-1 {
		reversed[left], reversed[right] = reversed[right], reversed[left]
	}
	second := NewEngine(2026)
	secondResults, err := second.Replay(reversed, 120, 1./60)
	if err != nil {
		t.Fatal(err)
	}
	if len(firstResults) != len(secondResults) {
		t.Fatalf("result counts differ: %d != %d", len(firstResults), len(secondResults))
	}
	for i := range firstResults {
		if firstResults[i].Tick != secondResults[i].Tick || firstResults[i].Checksum != secondResults[i].Checksum {
			t.Fatalf("tick %d checksum differs", i+1)
		}
	}
}

func TestSnapshotRestoreContinuesReplay(t *testing.T) {
	commands := replayCommands(120)
	systems := EngineSystems{Movement: DefaultMovementSystem{}, Combat: DefaultCombatSystem{}, Story: DefaultStorySystem{}}
	engine, err := NewEngineWithSystems(44, 10, systems)
	if err != nil {
		t.Fatal(err)
	}
	expected, err := engine.Replay(commands, 120, 1./60)
	if err != nil {
		t.Fatal(err)
	}

	var checkpoint EngineSnapshot
	found := false
	for _, snapshot := range engine.Snapshots() {
		if snapshot.Tick == 60 {
			checkpoint, found = snapshot, true
			break
		}
	}
	if !found {
		t.Fatal("periodic snapshot at tick 60 not retained")
	}
	restored, err := RestoreEngine(checkpoint, systems)
	if err != nil {
		t.Fatal(err)
	}
	actual, err := restored.Replay(commands, 120, 1./60)
	if err != nil {
		t.Fatal(err)
	}
	for i := 60; i < 120; i++ {
		if expected[i].Checksum != actual[i-60].Checksum {
			t.Fatalf("restored replay differs at tick %d", i+1)
		}
	}
}

func TestSnapshotPreservesPendingCommandsAndRejectsTampering(t *testing.T) {
	systems := EngineSystems{Movement: DefaultMovementSystem{}, Combat: DefaultCombatSystem{}, Story: DefaultStorySystem{}}
	engine, err := NewEngineWithSystems(9, 1, systems)
	if err != nil {
		t.Fatal(err)
	}
	pending := Command{CommandID: "future", TickTarget: 3, InputMask: InputRight}
	if accepted, err := engine.SubmitCommand(pending); err != nil || !accepted {
		t.Fatalf("submit: accepted=%v err=%v", accepted, err)
	}
	if _, err := engine.Advance(1, 1./60, nil); err != nil {
		t.Fatal(err)
	}
	snapshot := engine.Snapshot()
	restored, err := RestoreEngine(snapshot, systems)
	if err != nil {
		t.Fatal(err)
	}
	if accepted, err := restored.SubmitCommand(pending); err != nil || accepted {
		t.Fatalf("pending duplicate: accepted=%v err=%v", accepted, err)
	}
	if _, err := restored.Advance(2, 1./60, nil); err != nil {
		t.Fatal(err)
	}
	result, err := restored.Advance(3, 1./60, nil)
	if err != nil || !result.Advanced {
		t.Fatalf("advance pending command: result=%+v err=%v", result, err)
	}

	snapshot.State.X[PlayerIdx]++
	if _, err := RestoreEngine(snapshot, systems); !errors.Is(err, ErrInvalidSnapshot) {
		t.Fatalf("tampered snapshot error = %v", err)
	}
}

func TestReplayValidationIsAtomicAndHistorySnapshotsAreIsolated(t *testing.T) {
	engine := NewEngine(5)
	valid := Command{CommandID: "future", TickTarget: 2, InputMask: InputRight}
	invalid := Command{CommandID: "late", TickTarget: 0, InputMask: InputAttack}
	if _, err := engine.Replay([]Command{valid, invalid}, 0, 1./60); !errors.Is(err, ErrInvalidCommand) {
		t.Fatalf("replay validation error = %v", err)
	}
	if len(engine.Snapshot().Pending) != 0 {
		t.Fatal("failed replay left commands queued")
	}

	history := engine.Snapshots()
	history[0].Processed = append(history[0].Processed, Command{CommandID: "tamper", TickTarget: 1})
	history[0].Pending = append(history[0].Pending, Command{CommandID: "tamper", TickTarget: 1})
	if snapshots := engine.Snapshots(); len(snapshots[0].Processed) != 0 || len(snapshots[0].Pending) != 0 {
		t.Fatal("mutating returned history changed the engine's stored snapshots")
	}
}

func TestEngineInstancesAreIsolatedAndRejectInvalidTicks(t *testing.T) {
	first := NewEngine(1)
	second := NewEngine(1)
	secondChecksum := second.Checksum()
	mustStep(t, first, InputRight, 1./60, nil)
	if second.Tick() != 0 || second.Checksum() != secondChecksum {
		t.Fatal("stepping one engine changed another instance")
	}
	if _, err := first.Advance(3, 1./60, nil); !errors.Is(err, ErrTickOutOfSequence) {
		t.Fatalf("out-of-sequence error = %v", err)
	}
	if _, err := first.Advance(2, 0, nil); !errors.Is(err, ErrInvalidDelta) {
		t.Fatalf("invalid delta error = %v", err)
	}
	checksum := first.Checksum()
	if _, err := first.Step(InputAttack, 0, nil); !errors.Is(err, ErrInvalidDelta) || first.Checksum() != checksum {
		t.Fatalf("invalid direct step changed state: err=%v", err)
	}
	first.tick = maxTick
	if _, err := first.Step(0, 1./60, nil); !errors.Is(err, ErrTickOverflow) {
		t.Fatalf("tick overflow error = %v", err)
	}
}
