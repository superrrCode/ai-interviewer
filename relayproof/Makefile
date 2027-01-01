.PHONY: build test serve worker go-test clean
build:
	mkdir -p build
	cc -std=c11 -O2 -Wall -Wextra -Werror -fPIC -shared native/crc.c -o build/librelay_crc.so
	cc -std=c11 -O2 -Wall -Wextra -Werror -c native/crc.c -o build/crc.o
	c++ -std=c++17 -O2 -Wall -Wextra -Werror native/inspect.cpp build/crc.o -o build/trace-inspect
	node scripts/compile-web.mjs
	node --check build/app.js
	node --check build/release.js
test: build
	python3 -m unittest discover -s tests -v
serve: build
	python3 -m relayproof.api
worker:
	python3 -m relayproof.worker
go-test:
	cd worker && go test -race ./...
clean:
	rm -rf build
