package main

import "testing"

func tickCombat(t *testing.T, engine *Engine, mask uint32) Snapshot {
	var b [MaxEntities]Snapshot
	mustStep(t, engine, mask, 1./60, b[:])
	return b[16]
}
func TestComboAirAndCoyote(t *testing.T) {
	engine := NewEngine(0)
	tickCombat(t, engine, 0)
	seen := uint32(0)
	for i := 0; i < 60; i++ {
		s := tickCombat(t, engine, InputAttack)
		seen |= 1 << ((s.Flags >> 10) & 7)
	}
	if seen&14 != 14 {
		t.Fatal(seen)
	}
	engine = NewEngine(0)
	tickCombat(t, engine, 0)
	engine.state.OnGround = false
	engine.state.Y[16] -= 4
	s := tickCombat(t, engine, InputJump|InputAttack)
	if s.VY >= 0 || s.Flags>>10&7 != aerial {
		t.Fatal(s)
	}
}
func TestEvadeCancel(t *testing.T) {
	engine := NewEngine(0)
	tickCombat(t, engine, 0)
	tickCombat(t, engine, InputRight|InputAttack)
	for i := 0; i < 8; i++ {
		tickCombat(t, engine, 0)
	}
	engine.state.X[14] = engine.state.X[16] + 38
	engine.state.State[14] = StateEnemyStrike
	engine.state.Timer[14] = .2
	s := tickCombat(t, engine, InputRight)
	if s.HP != 100 || s.Flags>>10&7 != dash || s.Flags&(1<<13) == 0 {
		t.Fatal(s)
	}
}
func TestGuardBufferAndCounter(t *testing.T) {
	engine := NewEngine(0)
	tickCombat(t, engine, 0)
	tickCombat(t, engine, InputAttack)
	for i := 0; i < 8; i++ {
		tickCombat(t, engine, 0)
	}
	engine.state.HitstopRem = .01
	tickCombat(t, engine, InputParry)
	engine.state.X[14] = engine.state.X[16] + 38
	engine.state.State[14] = StateEnemyStrike
	engine.state.Timer[14] = .2
	s := tickCombat(t, engine, 0)
	if s.Flags>>10&7 != counter || engine.combat.pressure[14] != 100 {
		t.Fatal(s)
	}
	for i := 0; i < 15; i++ {
		tickCombat(t, engine, 0)
	}
	if engine.state.HP[14] >= 70 || engine.state.VX[14] <= 0 {
		t.Fatal("counter")
	}
}
func TestPressureAndLaunch(t *testing.T) {
	engine := NewEngine(0)
	tickCombat(t, engine, 0)
	engine.state.X[14] = engine.state.X[16] + 40
	engine.state.HP[14] = 600
	for i := 0; i < 100; i++ {
		tickCombat(t, engine, InputAttack|InputRight)
		if engine.state.State[14] == StateStunned && engine.state.VX[14] > 400 {
			return
		}
	}
	t.Fatal("stagger")
}
