#!/usr/bin/env python3
"""
send_payload.py - invia un payload direttamente alla Switch via TCP
(stessa logica di relayPayload dell'ESP32: connessione, invio, half-close, lettura risposta)

Uso:
    py send_payload.py <file> <ip_switch> <porta>
Esempio:
    py send_payload.py gioco.bin 192.168.50.23 1234
"""
import socket
import sys
import time

if len(sys.argv) != 4:
    sys.exit("Uso: py send_payload.py <file> <ip_switch> <porta>")

path, ip, port = sys.argv[1], sys.argv[2], int(sys.argv[3])
data = open(path, "rb").read()
print(f"[RELAY] Connessione a {ip}:{port} ({len(data)} byte)...")

try:
    s = socket.create_connection((ip, port), timeout=8)
except OSError as e:
    sys.exit(f"[RELAY] ERRORE connessione: {e}")

s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
s.sendall(data)
s.shutdown(socket.SHUT_WR)  # half-close: "payload completo, eseguilo"
print("[RELAY] Inviato. Leggo la risposta...")

s.settimeout(1)
deadline = time.time() + 120
got = False
while time.time() < deadline:
    try:
        chunk = s.recv(4096)
    except socket.timeout:
        continue
    except OSError:
        break
    if not chunk:
        break
    got = True
    deadline = time.time() + 5
    sys.stdout.write(chunk.decode(errors="replace"))
    sys.stdout.flush()

s.close()
if not got:
    print("[RELAY] (nessuna risposta)")
print("\nEND")
