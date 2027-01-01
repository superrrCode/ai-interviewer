FROM golang:1.24-bookworm AS build
WORKDIR /src
COPY go.mod main.go ./
RUN CGO_ENABLED=0 go build -trimpath -o /worker .
FROM debian:bookworm-slim
COPY --from=build /worker /worker
USER 65534:65534
ENTRYPOINT ["/worker"]
