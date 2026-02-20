# Build your own Redis

A minimal Redis-compatible server in Python: bind on port 6379, PING, ECHO, SET, GET, and SET with PX expiry.

## Run

```bash
./run.sh
```

Then connect with `redis-cli` or any RESP client:

- `PING` → `PONG`
- `ECHO <msg>` → `<msg>`
- `SET key value` → `OK`
- `SET key value PX <ms>` → `OK` (expiry in milliseconds)
- `GET key` → value or nil

## Requirements

- Python 3.9+
