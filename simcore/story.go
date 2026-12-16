package main

import "math"

type DefaultStorySystem struct{}

func abs(a float32) float32 {
	if a < 0 {
		return -a
	}
	return a
}

func (DefaultStorySystem) Life(world *WorldState) int32 {
	return 100 + world.XP/80*15
}

func maxHP(i int32) int32 {
	if i == 22 {
		return 300
	}
	return 70 + (i-14)*12
}

func home(i int32) float32 {
	if i == 23 {
		return 280
	}
	return 3070
}

func (DefaultStorySystem) Step(world *WorldState, dt float32) {
	world.Near = 0
	for i := PlatStart; i < TotalEnts; i++ {
		if world.State[i] == StatePlatform && world.HP[i] == 1 && abs(world.X[16]+14-world.X[i]-world.VX[i]*.5) < 34 && abs(world.Y[16]+48-world.Y[i]) < 24 {
			world.HP[i] = 0
			world.Potions++
		}
	}
	for i := int32(23); i <= 24; i++ {
		phase := float64(world.AnimClock)*.42 + float64(i-23)*2
		x := home(i) + float32(math.Sin(phase))*85
		if abs(world.X[i]-world.X[16]) < 100 && abs(world.Y[16]-532) < 55 {
			world.Near = i - 22
			x = world.X[i]
		}
		v := max(-46, min(46, (x-world.X[i])*3))
		world.X[i] += v * dt
		world.State[i] = StateIdle
		if abs(v) > 8 {
			world.State[i] = StateRun
		}
		if v > 0 || (v == 0 && world.X[16] > x) {
			world.Flags[i] |= 1
		} else {
			world.Flags[i] &^= 1
		}
	}
	world.Flags[16] &^= 2
	if world.Hurt > .7 {
		world.Flags[16] |= 2
	}
	if world.XP == 320 && world.X[16] > 6150 {
		world.Won = true
	}
}
