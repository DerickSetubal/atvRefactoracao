package main

const (
	slash uint32 = iota + 1
	rising
	finisher
	aerial
	counter
	dash
)

type strike struct {
	duration, start, end, reach, height, push, lift, stop, pressure float32
	damage                                                          int32
}

type CombatState struct {
	move, tap, queued                                             uint32
	tapTime, dashCD, evade, guard, jump, coyote, inv, dir, recoil float32
	airUsed                                                       bool
	pressure                                                      [MaxEntities]float32
}

type DefaultCombatSystem struct{}

func moveSpec(id uint32) strike {
	switch id {
	case slash:
		return strike{.22, .04, .12, 74, 48, 60, 0, .033, 28, 22}
	case rising:
		return strike{.30, .075, .18, 79, 82, 90, 260, .05, 34, 26}
	case finisher:
		return strike{.46, .15, .29, 103, 88, 510, 185, .10, 45, 44}
	case aerial:
		return strike{.32, .05, .21, 81, 102, 220, 0, .06, 38, 31}
	case counter:
		return strike{.31, .025, .17, 125, 88, 320, 160, .075, 100, 50}
	default:
		return strike{}
	}
}

func (DefaultCombatSystem) Begin(world *WorldState, combat *CombatState, id uint32) {
	world.Swing++
	combat.move = id
	world.Buffer = 0
	world.State[PlayerIdx] = StateAttack
	world.Timer[PlayerIdx] = moveSpec(id).duration
}

func (system DefaultCombatSystem) Input(world *WorldState, combat *CombatState, mask, press uint32, dt float32) bool {
	const p = PlayerIdx
	combat.tapTime -= dt
	combat.dashCD -= dt
	combat.evade -= dt
	combat.guard -= dt
	combat.jump -= dt
	combat.inv -= dt
	combat.coyote -= dt
	if world.OnGround {
		combat.coyote = .1
		combat.airUsed = false
	}
	if press&InputJump != 0 {
		combat.jump = .13
	}
	if press&InputParry != 0 {
		combat.guard = .15
	}
	if key := press & (InputLeft | InputRight); key == InputLeft || key == InputRight {
		if key == combat.tap && combat.tapTime > 0 {
			combat.evade = .16
			combat.dir = 1
			if key == InputLeft {
				combat.dir = -1
			}
			combat.tapTime = 0
		} else {
			combat.tap = key
			combat.tapTime = .22
		}
	}
	if world.Timer[p] <= 0 {
		combat.move = 0
	}
	attacking := world.State[p] == StateAttack
	free := !attacking && world.State[p] != StateParry && combat.move != dash
	cancel := free || attacking && world.Timer[p] <= moveSpec(combat.move).duration-moveSpec(combat.move).end
	world.VX[p] = 0
	if free && combat.jump > 0 && combat.coyote > 0 {
		world.VY[p] = -690
		world.OnGround = false
		combat.jump = 0
		combat.coyote = 0
	}
	if cancel && combat.evade > 0 && combat.dashCD <= 0 {
		combat.evade = 0
		combat.move = dash
		combat.inv = .15
		combat.dashCD = .46
		world.State[p] = StateRun
		world.Timer[p] = .19
		if combat.dir > 0 {
			world.Flags[p] |= 1
		} else {
			world.Flags[p] &^= 1
		}
	} else if cancel && combat.guard > 0 && world.Cooldown[p] <= 0 {
		combat.guard = 0
		combat.move = 0
		world.State[p] = StateParry
		world.Timer[p] = ParryWindow
		world.Cooldown[p] = .45
	} else if free {
		if mask&InputLeft != 0 {
			world.VX[p] = -260
			world.Flags[p] &^= 1
		}
		if mask&InputRight != 0 {
			world.VX[p] = 260
			world.Flags[p] |= 1
		}
		if world.Buffer > 0 || mask&InputAttack != 0 {
			if world.OnGround {
				world.Combo = world.Combo%3 + 1
				world.Chain = .75
				system.Begin(world, combat, uint32(world.Combo))
			} else if !combat.airUsed {
				combat.airUsed = true
				system.Begin(world, combat, aerial)
			}
		}
	}
	if combat.move == dash {
		world.VX[p] = combat.dir * 710
	} else if world.State[p] == StateAttack {
		world.VX[p] = 0
		if mask&(InputLeft|InputRight) != 0 {
			world.VX[p] = 175
			if world.Flags[p]&1 == 0 {
				world.VX[p] *= -1
			}
		}
	}
	world.VX[p] += combat.recoil
	combat.recoil *= max(0, 1-10*dt)
	return world.State[p] == StateAttack || world.State[p] == StateParry || combat.move == dash
}

func (DefaultCombatSystem) Bits(world *WorldState, combat *CombatState, i int32) uint32 {
	if i == PlayerIdx {
		value := combat.move << 10
		if combat.inv > 0 || world.Hurt > 0 {
			value |= 1 << 13
		}
		if world.State[i] == StateAttack {
			move := moveSpec(combat.move)
			t := move.duration - world.Timer[i]
			phase := uint32(1)
			if t >= move.start {
				phase = 2
			}
			if t >= move.end {
				phase = 3
			}
			value |= phase << 14
		}
		return value
	}
	if world.Flags[i]&FlagIsEnemy != 0 {
		return uint32(combat.pressure[i]) << 16
	}
	return 0
}

func (DefaultCombatSystem) Hit(world *WorldState, combat *CombatState, i int32, dx, dy float32) bool {
	if world.State[PlayerIdx] != StateAttack || world.LastHit[i] == world.Swing {
		return false
	}
	move := moveSpec(combat.move)
	t := move.duration - world.Timer[PlayerIdx]
	if t < move.start || t >= move.end || abs(dx) > move.reach || dy > move.height {
		return false
	}
	if combat.move != finisher && ((world.Flags[PlayerIdx]&1 != 0 && dx > 10) || (world.Flags[PlayerIdx]&1 == 0 && dx < -10)) {
		return false
	}
	world.LastHit[i] = world.Swing
	damage := move.damage + world.XP/80*5
	if world.State[i] == StateStunned {
		damage += damage / 2
	} else {
		combat.pressure[i] = min(100, combat.pressure[i]+move.pressure)
		if combat.pressure[i] >= 100 {
			world.State[i] = StateStunned
			world.Timer[i] = 1.8
		}
	}
	world.HP[i] -= damage
	world.Cooldown[i] = .32
	world.Flags[i] |= FlagHitFlash
	world.VX[i] = move.push
	if dx > 0 {
		world.VX[i] *= -1
	}
	world.VY[i] = -move.lift
	world.HitstopRem = max(world.HitstopRem, move.stop)
	return true
}
