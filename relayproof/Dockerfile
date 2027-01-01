FROM node:24-bookworm-slim AS web
WORKDIR /app
COPY web ./web
COPY scripts/compile-web.mjs ./scripts/compile-web.mjs
RUN node scripts/compile-web.mjs
FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends gcc g++ && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY relayproof ./relayproof
COPY web ./web
COPY native ./native
COPY java ./java
COPY --from=web /app/build/app.js ./build/app.js
COPY --from=web /app/build/release.js ./build/release.js
RUN cc -std=c11 -O2 -fPIC -shared native/crc.c -o build/librelay_crc.so \
 && cc -std=c11 -O2 -c native/crc.c -o build/crc.o \
 && c++ -std=c++17 -O2 native/inspect.cpp build/crc.o -o build/trace-inspect
RUN useradd --system --create-home relay && mkdir -p /data && chown relay /data
USER relay
ENV RELAY_DB=/data/relayproof.db
EXPOSE 8000
CMD ["uvicorn","relayproof.api:create_app","--factory","--host","0.0.0.0","--port","8000"]
