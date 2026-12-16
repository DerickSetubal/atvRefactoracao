package main

import "errors"

const (
	DefaultSnapshotInterval uint64 = 60
	EngineSnapshotVersion   uint32 = 1
	snapshotHistorySize            = 8
)

type WorldState struct {
	Count                          int32
	HitstopRem                     float32
	AnimClock                      float32
	PrevInput                      uint32
	AscendTarget                   float32
	OnGround                       bool
	XP, Potions, Talk, Near, Combo int32
	Chain, Hurt, Buffer            float32
	Cine                           float32
	Menu, Won                      bool
	Gifts                          uint32
	LastHit                        [MaxEntities]int32
	Swing                          int32

	X, Y, Z  [MaxEntities]float32
	VX, VY   [MaxEntities]float32
	State    [MaxEntities]uint32
	Flags    [MaxEntities]uint32
	HP       [MaxEntities]int32
	Timer    [MaxEntities]float32
	Cooldown [MaxEntities]float32
}

type EngineSystems struct {
	Movement MovementSystem
	Combat   CombatSystem
	Story    StorySystem
}

type MovementSystem interface {
	StepPlayer(*WorldState, *CombatState, CombatSystem, uint32, uint32, float32)
	StepEnemies(*WorldState, *CombatState, CombatSystem, StorySystem, float32)
}

type CombatSystem interface {
	Begin(*WorldState, *CombatState, uint32)
	Input(*WorldState, *CombatState, uint32, uint32, float32) bool
	Bits(*WorldState, *CombatState, int32) uint32
	Hit(*WorldState, *CombatState, int32, float32, float32) bool
}

type StorySystem interface {
	Life(*WorldState) int32
	Step(*WorldState, float32)
}

var ErrMissingSystems = errors.New("all simulation systems must be provided")

type Engine struct {
	state             WorldState
	combat            CombatState
	systems           EngineSystems
	seed              uint64
	tick              uint64
	snapshotInterval  uint64
	pending       map[uint64]map[string]Command
	processed     map[commandKey]uint32
	snapshots     [snapshotHistorySize]EngineSnapshot
	snapshotCount uint8
	nextSnapshot  uint8
}

type EngineSnapshot struct {
	Version          uint32
	Seed             uint64
	Tick             uint64
	SnapshotInterval uint64
	State            WorldState
	Combat           CombatSnapshot
	Pending               []Command
	Processed             []Command
	Checksum              [32]byte
	CommandLedgerChecksum [32]byte
}

type CombatSnapshot struct {
	Move, Tap, Queued                                             uint32
	TapTime, DashCD, Evade, Guard, Jump, Coyote, Inv, Dir, Recoil float32
	AirUsed                                                       bool
	Pressure                                                      [MaxEntities]float32
}

func NewEngine(seed uint64) *Engine {
	engine, err := NewEngineWithSystems(seed, DefaultSnapshotInterval, EngineSystems{
		Movement: DefaultMovementSystem{},
		Combat:   DefaultCombatSystem{},
		Story:    DefaultStorySystem{},
	})
	if err != nil {
		panic(err)
	}
	return engine
}

func NewEngineWithSystems(seed, snapshotInterval uint64, systems EngineSystems) (*Engine, error) {
	if snapshotInterval == 0 {
		return nil, errors.New("snapshot interval must be greater than zero")
	}
	if systems.Movement == nil || systems.Combat == nil || systems.Story == nil {
		return nil, ErrMissingSystems
	}
	engine := &Engine{
		seed:             seed,
		snapshotInterval: snapshotInterval,
		systems:          systems,
		pending:          make(map[uint64]map[string]Command),
		processed:        make(map[commandKey]uint32),
	}
	engine.resetWorld()
	engine.storeSnapshot()
	return engine, nil
}

func (e *Engine) Tick() uint64 {
	return e.tick
}

func (e *Engine) Seed() uint64 {
	return e.seed
}

func (e *Engine) resetWorld() {
	e.state = WorldState{Count: TotalEnts, OnGround: true}
	e.combat = CombatState{}
	world := &e.state

	world.Potions = 3
	for i := int32(0); i < 10; i++ {
		world.X[i], world.Y[i], world.Z[i] = float32(i)*445+50, 175+float32(i%3)*54, 145
		world.VX[i], world.VY[i] = 240, 300
		world.State[i], world.Flags[i] = 12, FlagActive
	}
	plats := [][4]float32{{0, 580, 6400, 170}, {240, 410, 305, 35}, {565, 290, 240, 30}, {1050, 440, 280, 34},
		{1390, 335, 245, 36}, {1680, 225, 310, 35}, {1990, 430, 220, 36}, {2440, 425, 360, 42}, {2820, 300, 260, 35}, {3220, 425, 335, 37}, {3660, 330, 255, 35}, {4020, 430, 300, 35}, {4480, 420, 320, 38}, {4840, 300, 250, 35}, {5160, 200, 220, 36}, {5430, 430, 235, 38}, {5860, 355, 330, 35}}
	for j, r := range plats {
		i := int32(j) + PlatStart
		if i >= PlatEnd {
			i += 12
		}
		world.X[i], world.Y[i], world.VX[i], world.VY[i] = r[0], r[1], r[2], r[3]
		world.State[i], world.Flags[i] = StatePlatform, FlagActive
		if i == 12 || i == 27 || i == 30 || i == 32 || i == 36 || i == 38 {
			world.HP[i] = 1
		}
	}
	for j, px := range []float32{740, 1280, 2040, 2660, 3450, 4090, 5090, 5930} {
		i := int32(j) + 14
		if i >= 16 {
			i++
		}
		world.X[i], world.Y[i] = px, 526
		world.HP[i], world.Flags[i] = maxHP(i), FlagActive|FlagIsEnemy
	}
	for i := int32(23); i <= 24; i++ {
		world.Y[i] = 532
		world.Flags[i] = FlagActive | 16
		world.X[i] = home(i)
	}
	world.X[PlayerIdx], world.Y[PlayerIdx], world.Z[PlayerIdx] = 140, 532, 0
	world.HP[PlayerIdx] = 100
	world.Flags[PlayerIdx] = FlagActive | FlagFacingRight
}
