package main

import "math"

type DefaultMovementSystem struct{}

func (DefaultMovementSystem) StepPlayer(world *WorldState, combat *CombatState, combatSystem CombatSystem, mask, justPressed uint32, dt float32) {
	const pw, ph float32 = 28, 48
	p := PlayerIdx

	world.Hurt -= dt
	world.Chain -= dt
	world.Buffer -= dt
	if world.Chain <= 0 {
		world.Combo = 0
	}
	if justPressed&InputAttack != 0 {
		world.Buffer = .15
	}
	if world.Cooldown[p] > 0 {
		world.Cooldown[p] -= dt
	}
	if world.Timer[p] > 0 {
		world.Timer[p] -= dt
		if world.Timer[p] <= 0 {
			if world.State[p] == StateAscend {
				world.Y[p] = world.AscendTarget
				world.VY[p] = 0
			}
			world.State[p] = StateIdle
		}
	}

	if world.State[p] == StateAscend {
		world.Y[p] += (world.AscendTarget - world.Y[p]) * 0.28
		return
	}

	if world.Timer[p] <= 0 && world.OnGround && (justPressed&InputAscend != 0) {
		if targetY, ok := findAscendTarget(world, world.X[p], world.Y[p], pw, ph); ok {
			combat.move = 0
			world.AscendTarget = targetY
			world.State[p] = StateAscend
			world.Timer[p] = 0.30
			world.VX[p], world.VY[p] = 0, 0
			return
		}
	}

	isAction := combatSystem.Input(world, combat, mask, justPressed, dt)
	world.VY[p] += Gravity * dt
	if world.VY[p] > 900 {
		world.VY[p] = 900
	}

	oldX := world.X[p]
	world.X[p] += world.VX[p] * dt
	for i := EnemyStart; i < EnemyEnd; i++ {
		if combat.move == dash || i == p || world.HP[i] <= 0 || abs(world.Y[p]-world.Y[i]) > 46 {
			continue
		}
		if oldX <= world.X[i]-32 && world.X[p] > world.X[i]-32 {
			world.X[p] = world.X[i] - 32
		}
		if oldX >= world.X[i]+32 && world.X[p] < world.X[i]+32 {
			world.X[p] = world.X[i] + 32
		}
	}
	if world.X[p] < 0 {
		world.X[p] = 0
	} else if world.X[p] > 6372 {
		world.X[p] = 6372
	}

	world.Y[p] += world.VY[p] * dt
	world.OnGround = false
	for i := PlatStart; i < TotalEnts; i++ {
		if world.State[i] != StatePlatform {
			continue
		}
		px, py, platW, platH := world.X[i], world.Y[i], world.VX[i], world.VY[i]
		if aabb(world.X[p], world.Y[p], pw, ph, px, py, platW, platH) {
			if world.VY[p] > 0 && world.Y[p]+ph-world.VY[p]*dt <= py+.1 {
				world.Y[p] = py - ph
				world.VY[p] = 0
				world.OnGround = true

			}
		}
	}

	if !isAction {
		if !world.OnGround {
			if world.VY[p] < 0 {
				world.State[p] = StateJump
			} else {
				world.State[p] = StateFall
			}
		} else if world.VX[p] != 0 {
			world.State[p] = StateRun
		} else {
			world.State[p] = StateIdle
		}
	}
}

func (DefaultMovementSystem) StepEnemies(world *WorldState, combat *CombatState, combatSystem CombatSystem, storySystem StorySystem, dt float32) {

	p := PlayerIdx

	for i := EnemyStart; i < EnemyEnd; i++ {
		if i == PlayerIdx {
			continue
		}
		if world.HP[i] <= 0 {
			world.Flags[i] &^= FlagActive
			continue
		}
		if world.Cooldown[i] > 0 {
			world.Cooldown[i] -= dt
			if world.Cooldown[i] > .24 {
				world.Flags[i] |= FlagHitFlash
			} else {
				world.Flags[i] &^= FlagHitFlash
			}
		} else {
			world.Flags[i] &^= FlagHitFlash
		}

		world.X[i] = max(0, min(6366, world.X[i]+world.VX[i]*dt))
		world.VX[i] *= max(0, 1-8*dt)
		world.VY[i] += Gravity * dt
		world.Y[i] += world.VY[i] * dt
		if world.Y[i] >= 526 {
			world.Y[i] = 526
			world.VY[i] = 0
		}
		if world.State[i] != StateStunned && world.Cooldown[i] <= 0 {
			combat.pressure[i] = max(0, combat.pressure[i]-dt*8)
		}
		dx := world.X[p] - world.X[i]
		dy := abs(world.Y[p] - world.Y[i])
		if combatSystem.Hit(world, combat, i, dx, dy) {
			if world.HP[i] <= 0 {
				world.HP[i] = 0
				world.Flags[i] &^= FlagActive
				world.XP += 40
				if world.XP%80 == 0 {
					world.Potions++
					world.HP[p] = min(storySystem.Life(world), world.HP[p]+25)
				}
				world.HitstopRem = .10
				continue
			}
		}
		switch world.State[i] {
		case StateStunned:
			world.Timer[i] -= dt
			if world.Timer[i] <= 0 {
				world.State[i] = StateIdle
				combat.pressure[i] = 0
			}
		case StateIdle:
			if dx > 0 {
				world.Flags[i] |= 1
			} else {
				world.Flags[i] &^= 1
			}
			if abs(dx) < 345 && abs(dx) > 50 && dy < 65 {
				world.X[i] += float32(math.Copysign(float64(72+i*2), float64(dx))) * dt
			}
			if abs(dx) < 60 && dy < 48 {
				world.State[i] = StateEnemyTelegraph
				world.Timer[i] = .52 - float32(i-14)*.022
			}
		case StateEnemyTelegraph:
			world.Timer[i] -= dt
			if world.Timer[i] <= 0 {
				world.State[i] = StateEnemyStrike
				world.Timer[i] = 0.20
				if i == 22 {
					world.Timer[i] = .33
				}
			}
		case StateEnemyStrike:
			world.Timer[i] -= dt
			if (abs(dx) < 70 || (i == 22 && abs(dx) < 108)) && dy < 48 {
				if world.State[p] == StateParry {
					world.State[i] = StateStunned
					world.Timer[i] = 1.80
					combat.pressure[i] = 100
					combat.inv = .23
					if dx < 0 {
						world.Flags[p] |= 1
					} else {
						world.Flags[p] &^= 1
					}
					combatSystem.Begin(world, combat, counter)
					world.HitstopRem = .133
					continue
				}
				if world.Hurt <= 0 && combat.inv <= 0 {
					combat.recoil = -240
					if dx > 0 {
						combat.recoil = 240
					}
					world.HP[p] = max(0, world.HP[p]-12-(i-14)*2)
					world.Hurt = .85
					world.HitstopRem = HitstopDur
				}
			}
			if world.Timer[i] <= 0 {
				world.State[i] = StateIdle
			}
		}

	}
}

func findAscendTarget(world *WorldState, px, py, pw, ph float32) (float32, bool) {
	cx := px + pw*0.5
	const maxReach float32 = 240
	var bestY float32 = -1
	found := false

	for i := PlatStart; i < TotalEnts; i++ {
		if world.State[i] != StatePlatform {
			continue
		}
		platX, platY, platW, platH := world.X[i], world.Y[i], world.VX[i], world.VY[i]
		if cx >= platX+8 && cx <= platX+platW-8 {
			dist := py - (platY + platH)
			if dist >= 0 && dist <= maxReach {
				targetY := platY - ph
				if !found || targetY > bestY {
					bestY = targetY
					found = true
				}
			}
		}
	}
	return bestY, found
}

