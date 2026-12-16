UNAME_S := $(shell uname -s)
ifeq ($(UNAME_S),Darwin)
	LIB_EXT := dylib
else
	LIB_EXT := so
endif

.PHONY: all build-go test-go build-rust run clean

all: test-go build-go build-rust

build-go:
	mkdir -p build
	cd simcore && CGO_ENABLED=1 go build \
		-buildmode=c-shared -trimpath -ldflags="-s -w" \
		-o ../build/libsimcore.$(LIB_EXT) .

test-go:
	cd simcore && go test -v -race -bench=. -benchmem -count=3 ./...

build-rust: build-go
	cd host_renderer && cargo build --release

run: build-rust
	GODEBUG=cgocheck=1,gctrace=1 ./host_renderer/target/release/host_renderer

clean:
	rm -rf build host_renderer/target
