#!/usr/bin/env python3
"""Minimal Redis server: bind, PING, ECHO, SET, GET, SET with PX expiry."""

import socket
import threading
import time

# In-memory store: key -> (value, expiry_timestamp_ms or None)
store = {}
store_lock = threading.Lock()


def resp_simple(s: str) -> bytes:
    return f"+{s}\r\n".encode()


def resp_bulk(s: str | None) -> bytes:
    if s is None:
        return b"$-1\r\n"
    return f"${len(s)}\r\n{s}\r\n".encode()


def resp_error(msg: str) -> bytes:
    return f"-ERR {msg}\r\n".encode()


def parse_resp_array(buf: bytes) -> tuple[list[str] | None, int]:
    """Parse one RESP array from buf. Returns (args, bytes_consumed) or (None, 0) if incomplete."""
    if len(buf) < 4 or buf[:1] != b"*":
        return None, 0
    crlf = buf.find(b"\r\n")
    if crlf == -1:
        return None, 0
    try:
        n = int(buf[1:crlf].decode())
    except ValueError:
        return None, 0
    pos = crlf + 2
    args = []
    for _ in range(n):
        if pos >= len(buf) or buf[pos : pos + 1] != b"$":
            return None, 0
        crlf2 = buf.find(b"\r\n", pos)
        if crlf2 == -1:
            return None, 0
        try:
            size = int(buf[pos + 1 : crlf2].decode())
        except ValueError:
            return None, 0
        pos = crlf2 + 2
        if pos + size + 2 > len(buf):
            return None, 0
        args.append(buf[pos : pos + size].decode())
        pos += size + 2
    return args, pos


def handle_client(conn: socket.socket):
    buf = b""
    try:
        while True:
            data = conn.recv(1024)
            if not data:
                break
            buf += data
            parts, consumed = parse_resp_array(buf)
            if parts is None:
                continue
            buf = buf[consumed:]
            cmd = parts[0].upper() if parts else ""
            args = parts[1:] if len(parts) > 1 else []

            if cmd == "PING":
                conn.sendall(resp_simple("PONG"))
            elif cmd == "ECHO":
                if args:
                    conn.sendall(resp_bulk(args[0]))
                else:
                    conn.sendall(resp_error("wrong number of arguments for 'echo'"))
            elif cmd == "SET":
                if len(args) < 2:
                    conn.sendall(resp_error("wrong number of arguments for 'set'"))
                else:
                    key, value = args[0], args[1]
                    px_ms = None
                    i = 2
                    while i < len(args) - 1:
                        if args[i].upper() == "PX" and i + 1 < len(args):
                            try:
                                px_ms = int(args[i + 1])
                            except ValueError:
                                pass
                            i += 2
                        else:
                            i += 1
                    with store_lock:
                        expiry = (int(time.time() * 1000) + px_ms) if px_ms is not None else None
                        store[key] = (value, expiry)
                    conn.sendall(resp_simple("OK"))
            elif cmd == "GET":
                if not args:
                    conn.sendall(resp_error("wrong number of arguments for 'get'"))
                else:
                    with store_lock:
                        entry = store.get(args[0])
                        if entry is None:
                            conn.sendall(resp_bulk(None))
                        else:
                            value, expiry = entry
                            if expiry is not None and int(time.time() * 1000) > expiry:
                                del store[args[0]]
                                conn.sendall(resp_bulk(None))
                            else:
                                conn.sendall(resp_bulk(value))
            else:
                conn.sendall(resp_error(f"unknown command '{cmd}'"))
    finally:
        conn.close()


def main():
    server_socket = socket.create_server(("localhost", 6379), reuse_port=True)
    while True:
        connection, _ = server_socket.accept()
        t = threading.Thread(target=handle_client, args=(connection,))
        t.daemon = True
        t.start()


if __name__ == "__main__":
    main()
