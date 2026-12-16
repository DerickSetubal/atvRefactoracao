package main

import (
	"crypto/sha256"
	"errors"
	"math"
	"sort"
)

var (
	ErrInvalidCommand       = errors.New("command ID and target tick are required")
	ErrCommandConflict      = errors.New("command ID and target tick already have a different payload")
	ErrCommandTargetPassed  = errors.New("command targets an already completed tick")
	ErrTickOutOfSequence    = errors.New("tick target must be the next simulation tick")
	ErrTickOverflow         = errors.New("simulation tick counter is exhausted")
	ErrInvalidDelta         = errors.New("delta time must be finite and greater than zero")
	ErrInvalidSnapshot      = errors.New("snapshot version or checksum is invalid")
	ErrInvalidSnapshotQueue = errors.New("snapshot contains an invalid pending command")
)

type Command struct {
	CommandID  string
	TickTarget uint64
	InputMask  uint32
}

type commandKey struct {
	tick uint64
	id   string
}

type TickResult struct {
	Tick      uint64
	Checksum  [32]byte
	Advanced  bool
	Duplicate bool
}

func (e *Engine) Step(inputMask uint32, dt float32, out []Snapshot) (int32, error) {
	if !validDelta(dt) {
		return 0, ErrInvalidDelta
	}
	if e.tick == maxTick {
		return 0, ErrTickOverflow
	}
	target := e.tick + 1
	inputMask |= e.commandsForTick(target)
	e.tick = target
	return e.completeTick(inputMask, dt, out), nil
}

func (e *Engine) SubmitCommand(command Command) (bool, error) {
	if command.CommandID == "" || command.TickTarget == 0 {
		return false, ErrInvalidCommand
	}
	if command.TickTarget <= e.tick {
		if previous, ok := e.processed[commandKey{tick: command.TickTarget, id: command.CommandID}]; ok {
			if previous != command.InputMask {
				return false, ErrCommandConflict
			}
			return false, nil
		}
		return false, ErrCommandTargetPassed
	}
	byID := e.pending[command.TickTarget]
	if previous, ok := byID[command.CommandID]; ok {
		if previous.InputMask != command.InputMask {
			return false, ErrCommandConflict
		}
		return false, nil
	}
	if byID == nil {
		byID = make(map[string]Command)
		e.pending[command.TickTarget] = byID
	}
	byID[command.CommandID] = command
	return true, nil
}

func (e *Engine) Advance(target uint64, dt float32, out []Snapshot) (TickResult, error) {
	if target == 0 {
		return TickResult{}, ErrTickOutOfSequence
	}
	if target <= e.tick {
		return TickResult{Tick: e.tick, Checksum: e.Checksum(), Duplicate: true}, nil
	}
	if e.tick == maxTick || target != e.tick+1 {
		return TickResult{}, ErrTickOutOfSequence
	}
	if !validDelta(dt) {
		return TickResult{}, ErrInvalidDelta
	}

	inputMask := e.commandsForTick(target)
	e.tick = target
	e.completeTick(inputMask, dt, out)
	result := TickResult{Tick: e.tick, Checksum: e.Checksum(), Advanced: true}
	return result, nil
}

func (e *Engine) completeTick(inputMask uint32, dt float32, out []Snapshot) int32 {
	n := e.step(inputMask, dt, out)
	e.capturePeriodicSnapshot()
	return n
}

func (e *Engine) commandsForTick(target uint64) uint32 {
	commands := e.pending[target]
	if len(commands) == 0 {
		return 0
	}
	ids := make([]string, 0, len(commands))
	for id := range commands {
		ids = append(ids, id)
	}
	sort.Strings(ids)
	var inputMask uint32
	for _, id := range ids {
		command := commands[id]
		inputMask |= command.InputMask
		e.processed[commandKey{tick: target, id: id}] = command.InputMask
	}
	delete(e.pending, target)
	return inputMask
}

func (e *Engine) Replay(commands []Command, throughTick uint64, dt float32) ([]TickResult, error) {
	if throughTick < e.tick {
		return nil, ErrTickOutOfSequence
	}
	if throughTick > e.tick && !validDelta(dt) {
		return nil, ErrInvalidDelta
	}
	seen := make(map[commandKey]uint32, len(commands))
	for _, command := range commands {
		if command.CommandID == "" || command.TickTarget == 0 {
			return nil, ErrInvalidCommand
		}
		key := commandKey{tick: command.TickTarget, id: command.CommandID}
		if previous, ok := seen[key]; ok {
			if previous != command.InputMask {
				return nil, ErrCommandConflict
			}
			continue
		}
		seen[key] = command.InputMask

		if command.TickTarget <= e.tick {
			if previous, ok := e.processed[key]; !ok {
				return nil, ErrCommandTargetPassed
			} else if previous != command.InputMask {
				return nil, ErrCommandConflict
			}
			continue
		}
		if previous, ok := e.pending[command.TickTarget][command.CommandID]; ok && previous.InputMask != command.InputMask {
			return nil, ErrCommandConflict
		}
	}
	for _, command := range commands {
		if _, err := e.SubmitCommand(command); err != nil {
			return nil, err
		}
	}
	if throughTick == e.tick {
		return []TickResult{}, nil
	}
	results := make([]TickResult, 0)
	for target := e.tick + 1; target <= throughTick; target++ {
		result, err := e.Advance(target, dt, nil)
		if err != nil {
			return nil, err
		}
		results = append(results, result)
		if target == maxTick {
			break
		}
	}
	return results, nil
}

func (e *Engine) Checksum() [32]byte {
	return checksumState(e.seed, e.tick, e.state, e.combat)
}

func validDelta(dt float32) bool {
	return dt > 0 && !math.IsNaN(float64(dt)) && !math.IsInf(float64(dt), 0)
}

const maxTick uint64 = ^uint64(0)

func (e *Engine) Snapshot() EngineSnapshot {
	return e.makeSnapshot()
}

func (e *Engine) Snapshots() []EngineSnapshot {
	result := make([]EngineSnapshot, 0, e.snapshotCount)
	start := (int(e.nextSnapshot) - int(e.snapshotCount) + snapshotHistorySize) % snapshotHistorySize
	for i := 0; i < int(e.snapshotCount); i++ {
		result = append(result, cloneSnapshot(e.snapshots[(start+i)%snapshotHistorySize]))
	}
	return result
}

func RestoreEngine(snapshot EngineSnapshot, systems EngineSystems) (*Engine, error) {
	if snapshot.Version != EngineSnapshotVersion ||
		snapshot.Checksum != checksumState(snapshot.Seed, snapshot.Tick, snapshot.State, snapshot.Combat.state()) ||
		snapshot.CommandLedgerChecksum != checksumCommandLedger(snapshot.Pending, snapshot.Processed) {
		return nil, ErrInvalidSnapshot
	}
	engine, err := NewEngineWithSystems(snapshot.Seed, snapshot.SnapshotInterval, systems)
	if err != nil {
		return nil, err
	}
	engine.tick = snapshot.Tick
	engine.state = snapshot.State
	engine.combat = snapshot.Combat.state()
	for _, command := range snapshot.Pending {
		if command.CommandID == "" || command.TickTarget <= snapshot.Tick {
			return nil, ErrInvalidSnapshotQueue
		}
		byID := engine.pending[command.TickTarget]
		if byID == nil {
			byID = make(map[string]Command)
			engine.pending[command.TickTarget] = byID
		}
		if _, exists := byID[command.CommandID]; exists {
			return nil, ErrInvalidSnapshotQueue
		}
		byID[command.CommandID] = command
	}
	for _, command := range snapshot.Processed {
		if command.CommandID == "" || command.TickTarget == 0 || command.TickTarget > snapshot.Tick {
			return nil, ErrInvalidSnapshotQueue
		}
		key := commandKey{tick: command.TickTarget, id: command.CommandID}
		if _, exists := engine.processed[key]; exists {
			return nil, ErrInvalidSnapshotQueue
		}
		engine.processed[key] = command.InputMask
	}
	engine.snapshots = [snapshotHistorySize]EngineSnapshot{}
	engine.snapshotCount = 0
	engine.nextSnapshot = 0
	engine.storeSnapshot()
	return engine, nil
}

func (e *Engine) capturePeriodicSnapshot() {
	if e.tick%e.snapshotInterval == 0 {
		e.storeSnapshot()
	}
}

func (e *Engine) storeSnapshot() {
	e.snapshots[e.nextSnapshot] = e.makeSnapshot()
	e.nextSnapshot = (e.nextSnapshot + 1) % snapshotHistorySize
	if e.snapshotCount < snapshotHistorySize {
		e.snapshotCount++
	}
}

func (e *Engine) makeSnapshot() EngineSnapshot {
	snapshot := EngineSnapshot{
		Version:          EngineSnapshotVersion,
		Seed:             e.seed,
		Tick:             e.tick,
		SnapshotInterval: e.snapshotInterval,
		State:            e.state,
		Combat:           combatSnapshot(e.combat),
		Checksum:         e.Checksum(),
	}
	for _, byID := range e.pending {
		for _, command := range byID {
			snapshot.Pending = append(snapshot.Pending, command)
		}
	}
	for key, inputMask := range e.processed {
		snapshot.Processed = append(snapshot.Processed, Command{
			CommandID:  key.id,
			TickTarget: key.tick,
			InputMask:  inputMask,
		})
	}
	sortCommands(snapshot.Pending)
	sortCommands(snapshot.Processed)
	snapshot.CommandLedgerChecksum = checksumCommandLedger(snapshot.Pending, snapshot.Processed)
	return snapshot
}

func combatSnapshot(combat CombatState) CombatSnapshot {
	return CombatSnapshot{
		Move:     combat.move,
		Tap:      combat.tap,
		Queued:   combat.queued,
		TapTime:  combat.tapTime,
		DashCD:   combat.dashCD,
		Evade:    combat.evade,
		Guard:    combat.guard,
		Jump:     combat.jump,
		Coyote:   combat.coyote,
		Inv:      combat.inv,
		Dir:      combat.dir,
		Recoil:   combat.recoil,
		AirUsed:  combat.airUsed,
		Pressure: combat.pressure,
	}
}

func (snapshot CombatSnapshot) state() CombatState {
	return CombatState{
		move:     snapshot.Move,
		tap:      snapshot.Tap,
		queued:   snapshot.Queued,
		tapTime:  snapshot.TapTime,
		dashCD:   snapshot.DashCD,
		evade:    snapshot.Evade,
		guard:    snapshot.Guard,
		jump:     snapshot.Jump,
		coyote:   snapshot.Coyote,
		inv:      snapshot.Inv,
		dir:      snapshot.Dir,
		recoil:   snapshot.Recoil,
		airUsed:  snapshot.AirUsed,
		pressure: snapshot.Pressure,
	}
}

func cloneSnapshot(snapshot EngineSnapshot) EngineSnapshot {
	if len(snapshot.Pending) != 0 {
		snapshot.Pending = append([]Command(nil), snapshot.Pending...)
	}
	if len(snapshot.Processed) != 0 {
		snapshot.Processed = append([]Command(nil), snapshot.Processed...)
	}
	return snapshot
}

type checksumEncoder struct {
	data [16384]byte
	size int
}

func checksumState(seed, tick uint64, state WorldState, combat CombatState) [32]byte {
	var encoder checksumEncoder
	encoder.u64(seed)
	encoder.u64(tick)
	encoder.i32(state.Count)
	encoder.f32(state.HitstopRem)
	encoder.f32(state.AnimClock)
	encoder.u32(state.PrevInput)
	encoder.f32(state.AscendTarget)
	encoder.boolean(state.OnGround)
	encoder.i32(state.XP)
	encoder.i32(state.Potions)
	encoder.i32(state.Talk)
	encoder.i32(state.Near)
	encoder.i32(state.Combo)
	encoder.f32(state.Chain)
	encoder.f32(state.Hurt)
	encoder.f32(state.Buffer)
	encoder.f32(state.Cine)
	encoder.boolean(state.Menu)
	encoder.boolean(state.Won)
	encoder.u32(state.Gifts)
	for _, value := range state.LastHit {
		encoder.i32(value)
	}
	encoder.i32(state.Swing)
	for i := 0; i < MaxEntities; i++ {
		encoder.f32(state.X[i])
		encoder.f32(state.Y[i])
		encoder.f32(state.Z[i])
		encoder.f32(state.VX[i])
		encoder.f32(state.VY[i])
		encoder.u32(state.State[i])
		encoder.u32(state.Flags[i])
		encoder.i32(state.HP[i])
		encoder.f32(state.Timer[i])
		encoder.f32(state.Cooldown[i])
	}
	encoder.u32(combat.move)
	encoder.u32(combat.tap)
	encoder.u32(combat.queued)
	encoder.f32(combat.tapTime)
	encoder.f32(combat.dashCD)
	encoder.f32(combat.evade)
	encoder.f32(combat.guard)
	encoder.f32(combat.jump)
	encoder.f32(combat.coyote)
	encoder.f32(combat.inv)
	encoder.f32(combat.dir)
	encoder.f32(combat.recoil)
	encoder.boolean(combat.airUsed)
	for _, value := range combat.pressure {
		encoder.f32(value)
	}
	return sha256Sum(encoder.data[:encoder.size])
}

func (e *checksumEncoder) u32(value uint32) {
	e.data[e.size] = byte(value)
	e.data[e.size+1] = byte(value >> 8)
	e.data[e.size+2] = byte(value >> 16)
	e.data[e.size+3] = byte(value >> 24)
	e.size += 4
}

func (e *checksumEncoder) i32(value int32) {
	e.u32(uint32(value))
}

func (e *checksumEncoder) u64(value uint64) {
	e.u32(uint32(value))
	e.u32(uint32(value >> 32))
}

func (e *checksumEncoder) f32(value float32) {
	e.u32(math.Float32bits(value))
}

func (e *checksumEncoder) boolean(value bool) {
	if value {
		e.data[e.size] = 1
	} else {
		e.data[e.size] = 0
	}
	e.size++
}

func sortCommands(commands []Command) {
	if len(commands) < 2 {
		return
	}
	sort.Slice(commands, func(i, j int) bool {
		if commands[i].TickTarget == commands[j].TickTarget {
			return commands[i].CommandID < commands[j].CommandID
		}
		return commands[i].TickTarget < commands[j].TickTarget
	})
}

func checksumCommandLedger(pending, processed []Command) [32]byte {
	if len(pending) == 0 && len(processed) == 0 {
		return sha256.Sum256(nil)
	}
	data := make([]byte, 0, (len(pending)+len(processed))*28)
	data = appendCommandGroup(data, pending)
	data = appendCommandGroup(data, processed)
	return sha256.Sum256(data)
}

func appendCommandGroup(data []byte, commands []Command) []byte {
	length := uint64(len(commands))
	for i := 0; i < 8; i++ {
		data = append(data, byte(length>>(8*i)))
	}
	for _, command := range commands {
		var encoded [20]byte
		for i := 0; i < 8; i++ {
			encoded[i] = byte(command.TickTarget >> (8 * i))
		}
		for i := 0; i < 4; i++ {
			encoded[8+i] = byte(command.InputMask >> (8 * i))
		}
		length := uint64(len(command.CommandID))
		for i := 0; i < 8; i++ {
			encoded[12+i] = byte(length >> (8 * i))
		}
		data = append(data, encoded[:]...)
		data = append(data, command.CommandID...)
	}
	return data
}

func sha256Sum(data []byte) [32]byte {
	return sha256.Sum256(data)
}
