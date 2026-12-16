package main

const (
	MaxEntities = 256
	Gravity     = 1850.0 // px/s²
	ParryWindow = 0.183  // 11 frames @ 60 Hz
	HitstopDur  = 0.050  // 3 frames @ 60 Hz
	AttackDur   = 0.300  // 18 frames @ 60 Hz

	// Bitmask de entrada
	InputLeft   uint32 = 1 << 0
	InputRight  uint32 = 1 << 1
	InputJump   uint32 = 1 << 2
	InputParry  uint32 = 1 << 3
	InputAscend uint32 = 1 << 4
	InputAttack uint32 = 1 << 5

	// Estados (<10 dinâmicos, >=10 geometria estática 2.5D)
	StateIdle           uint32 = 0
	StateAttack         uint32 = 1
	StateParry          uint32 = 2
	StateAscend         uint32 = 3
	StateStunned        uint32 = 4
	StateEnemyTelegraph uint32 = 5
	StateEnemyStrike    uint32 = 6
	StateRun            uint32 = 7
	StateJump           uint32 = 8
	StateFall           uint32 = 9
	StatePlatform       uint32 = 10
	StatePillar         uint32 = 11
	StateTower          uint32 = 12

	// Flags (bits 8..9 armazenam o índice de animação 0..3)
	FlagFacingRight uint32 = 1 << 0
	FlagHitFlash    uint32 = 1 << 1
	FlagActive      uint32 = 1 << 2
	FlagIsEnemy     uint32 = 1 << 3
	AnimFrameShift  uint32 = 8
	AnimFrameMask   uint32 = 0x3 << AnimFrameShift

	// Particionamento estático back-to-front (1 draw call instanciado sem sort)
	PlatStart  int32 = 10
	PlatEnd    int32 = 14
	EnemyStart int32 = 14
	EnemyEnd   int32 = 23
	PlayerIdx  int32 = 16
	TotalEnts  int32 = 39
)

// Snapshot possui layout binário idêntico a C.EntitySnapshot e Rust EntitySnapshot (32 bytes).
type Snapshot struct {
	X     float32 // offset 0
	Y     float32 // offset 4
	Z     float32 // offset 8
	VX    float32 // offset 12 (para state >= 10: Width)
	VY    float32 // offset 16 (para state >= 10: Height)
	State uint32  // offset 20
	Flags uint32  // offset 24
	HP    int32   // offset 28
}

func (e *Engine) step(inputMask uint32, dt float32, out []Snapshot) int32 {
	world := &e.state
	justPressed := inputMask &^ world.PrevInput
	world.PrevInput = inputMask

	if justPressed&1024 != 0 && (world.HP[PlayerIdx] <= 0 || world.Won) {
		e.resetWorld()
		world = &e.state
		world.PrevInput = inputMask
	}
	if justPressed&512 != 0 && !world.Menu && world.Talk == 0 && world.HP[16] > 0 && !world.Won {
		if world.Cine == 0 {
			world.Cine = .001
		} else {
			world.Cine = 0
		}
	}
	if world.Cine > 0 {
		world.Cine += dt
		if world.Cine >= 18 {
			world.Cine = 0
		}
		justPressed = 0
	}
	if justPressed&128 != 0 && world.Talk == 0 {
		world.Menu = !world.Menu
	}
	if justPressed&64 != 0 && !world.Menu {
		if world.Talk != 0 {
			world.Talk = 0
		} else if world.Near != 0 {
			world.Talk = world.Near
			bit := uint32(1) << world.Near
			if world.Gifts&bit == 0 {
				world.Gifts |= bit
				world.Potions++
			}
		}
	}
	if justPressed&256 != 0 && world.Potions > 0 && world.HP[16] > 0 && world.HP[16] < e.systems.Story.Life(world) {
		world.HP[16] = min(e.systems.Story.Life(world), world.HP[16]+45)
		world.Potions--
	}
	if world.Cine > 0 || world.Menu || world.Talk != 0 || world.HP[16] <= 0 || world.Won {
	} else if world.HitstopRem > 0 {
		e.combat.queued |= justPressed
		world.HitstopRem -= dt
		if world.HitstopRem < 0 {
			world.HitstopRem = 0
		}
	} else {
		world.AnimClock += dt
		e.systems.Movement.StepPlayer(world, &e.combat, e.systems.Combat, inputMask, justPressed|e.combat.queued, dt)
		e.combat.queued = 0
		e.systems.Movement.StepEnemies(world, &e.combat, e.systems.Combat, e.systems.Story, dt)
		e.systems.Story.Step(world, dt)
	}

	n := world.Count
	if int(n) > len(out) {
		n = int32(len(out))
	}
	for i := int32(0); i < n; i++ {
		frame := e.computeAnimFrame(i)
		packedFlags := (world.Flags[i] &^ AnimFrameMask) | ((frame & 0x3) << AnimFrameShift)
		out[i] = Snapshot{
			X:     world.X[i],
			Y:     world.Y[i],
			Z:     world.Z[i],
			VX:    world.VX[i],
			VY:    world.VY[i],
			State: world.State[i],
			Flags: packedFlags | e.systems.Combat.Bits(world, &e.combat, i),
			HP:    world.HP[i],
		}
	}
	if n > 25 {
		mode := uint32(0)
		if world.Menu {
			mode = 1
		}
		if world.Talk != 0 {
			mode = uint32(world.Talk) + 1
		}
		if world.HP[16] <= 0 {
			mode = 4
		}
		if world.Won {
			mode = 5
		}
		out[25] = Snapshot{float32(world.XP), float32(world.Potions), float32(world.Near), world.AnimClock, float32(world.Combo), mode, 0, e.systems.Story.Life(world)}
		if world.Cine > 0 {
			out[25].State = 6
			out[25].VX = world.Cine
		}
	}
	return n
}

func (e *Engine) computeAnimFrame(i int32) uint32 {
	world := &e.state
	st := world.State[i]
	if st >= 10 {
		return 0
	}
	if (world.Flags[i] & FlagIsEnemy) != 0 {
		switch st {
		case StateEnemyTelegraph:
			return 1
		case StateEnemyStrike:
			return 2
		case StateStunned:
			return 3
		default:
			return 0
		}
	}
	switch st {
	case StateAttack:
		p := 1.0 - (world.Timer[i] / moveSpec(e.combat.move).duration)
		f := int32(p * 4.0)
		if f < 0 {
			f = 0
		} else if f > 3 {
			f = 3
		}
		return uint32(f)
	case StateParry:
		p := 1.0 - (world.Timer[i] / ParryWindow)
		f := int32(p * 4.0)
		if f < 0 {
			f = 0
		} else if f > 3 {
			f = 3
		}
		return uint32(f)
	case StateAscend:
		return uint32(world.AnimClock*16.0) & 3
	case StateRun:
		return uint32(world.AnimClock*12.0) & 3
	case StateJump:
		if world.VY[i] < -340 {
			return 0
		}
		return 1
	case StateFall:
		if world.VY[i] < 260 {
			return 2
		}
		return 3
	default:
		return uint32(world.AnimClock*4.0) & 3
	}
}

func aabb(ax, ay, aw, ah, bx, by, bw, bh float32) bool {
	return ax < bx+bw && ax+aw > bx && ay < by+bh && ay+ah > by
}
