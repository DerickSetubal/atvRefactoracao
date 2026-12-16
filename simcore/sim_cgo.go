package main

/*
#include <stdint.h>

typedef struct {
	float x;
	float y;
	float z;
	float vx;
	float vy;
	uint32_t state;
	uint32_t flags;
	int32_t hp;
} EntitySnapshot;
*/
import "C"
import (
	"sync"
	"unsafe"
)

var (
	legacyMu     sync.Mutex
	legacyEngine *Engine
)

//export SimInit
func SimInit() {
	if unsafe.Sizeof(Snapshot{}) != unsafe.Sizeof(C.EntitySnapshot{}) {
		panic("ABI mismatch: Snapshot != C.EntitySnapshot")
	}
	legacyMu.Lock()
	legacyEngine = NewEngine(0)
	legacyMu.Unlock()
}

//export SimStep
func SimStep(inputMask C.uint32_t, dt C.float, outBuf *C.EntitySnapshot, maxCount C.int32_t) C.int32_t {
	if outBuf == nil || maxCount <= 0 {
		return 0
	}
	dst := unsafe.Slice((*Snapshot)(unsafe.Pointer(outBuf)), int(maxCount))
	legacyMu.Lock()
	defer legacyMu.Unlock()
	if legacyEngine == nil {
		return 0
	}
	n, err := legacyEngine.Step(uint32(inputMask), float32(dt), dst)
	if err != nil {
		return 0
	}
	return C.int32_t(n)
}

func main() {}
