package main

import "testing"

func TestCompleteJourney(t *testing.T) {
	engine := NewEngine(0)
	var buf [MaxEntities]Snapshot
	for i := 0; i < 4000 && !engine.state.Won; i++ {
		cmd := InputRight | InputAttack
		if engine.state.HP[16] < 62 && i%2 == 0 {
			cmd |= 256
		}
		mustStep(t, engine, cmd, 1./60, buf[:])
	}
	if !engine.state.Won || engine.state.XP != 320 || engine.systems.Story.Life(&engine.state) != 160 {
		t.Fatalf("incomplete %d XP, %d HP, x %.1f", engine.state.XP, engine.state.HP[16], engine.state.X[16])
	}
	mustStep(t, engine, 1024, 1./60, buf[:])
	if engine.state.Won || engine.state.XP != 0 {
		t.Fatal("restart")
	}
}
func TestPauseAndGifts(t *testing.T) {
	engine := NewEngine(0)
	var buf [MaxEntities]Snapshot
	tick := func(cmd uint32) { mustStep(t, engine, cmd, 1./60, buf[:]) }
	engine.state.X[16] = 280
	tick(0)
	tick(64)
	tick(0)
	if engine.state.Talk != 1 || engine.state.Potions != 4 {
		t.Fatal("caelum")
	}
	tick(64)
	tick(0)
	tick(64)
	if engine.state.Potions != 4 {
		t.Fatal("duplicate gift")
	}
	tick(0)
	tick(64)
	tick(128)
	engine.state.HP[16] = 50
	tick(256)
	if engine.state.HP[16] != 95 || engine.state.Potions != 3 {
		t.Fatal("heal")
	}
	x := engine.state.X[16]
	tick(InputRight)
	if x != engine.state.X[16] {
		t.Fatal("menu pause")
	}
	tick(128)
	tick(512)
	tick(InputRight)
	if x != engine.state.X[16] || buf[25].State != 6 {
		t.Fatal("cutscene")
	}
}
func TestEnemyKillsAndRestart(t *testing.T) {
	engine := NewEngine(0)
	var buf [MaxEntities]Snapshot
	engine.state.X[16] = 700
	for i := 0; i < 1500; i++ {
		mustStep(t, engine, 0, 1./60, buf[:])
	}
	if buf[25].State != 4 {
		t.Fatal("death")
	}
	mustStep(t, engine, 1024, 1./60, buf[:])
	if engine.state.HP[16] != 100 {
		t.Fatal("respawn")
	}
}
func TestElixirOnce(t *testing.T) {
	engine := NewEngine(0)
	var buf [MaxEntities]Snapshot
	engine.state.X[16] = engine.state.X[12] + engine.state.VX[12]*.5 - 14
	engine.state.Y[16] = engine.state.Y[12] - 48
	for i := 0; i < 90; i++ {
		mustStep(t, engine, 0, 1./60, buf[:])
	}
	if engine.state.Potions != 4 || engine.state.HP[12] != 0 {
		t.Fatal("elixir")
	}
}
