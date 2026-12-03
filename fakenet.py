#!/usr/bin/env python3
"""
fakenet.py - sostituto dell'ESP32 per la Switch (rete locale senza internet)

Sulla scheda di rete che scegli (quella del WiFi della Switch):
  1. DNS: i domini del test connessione Nintendo -> IP del PC
          tutti gli altri domini            -> 127.0.0.1 (la Switch rifiuta subito, niente attese)
  2. HTTP (porta 80): imita le risposte dei server Nintendo del test connessione

Uso:
    python fakenet.py                  -> ti fa scegliere l'IP
    python fakenet.py 192.168.50.137   -> usa quell'IP
    python fakenet.py 192.168.50.137 -q   -> meno log

Sulla Switch: Impostazioni > Internet > la rete > DNS manuale = IP del PC
"""
import os
import socket
import struct
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

QUIET = "-q" in sys.argv
ARGS = [a for a in sys.argv[1:] if not a.startswith("-")]

CONNTEST = "conntest.nintendowifi.net"
CTEST = {
    "ctest.cdn.nintendo.net",
    "ctest.p01.ctest.srv.nintendo.net",
    "ctest-dl-lp1.cdn.nintendo.net",
    "ctest-ul-lp1.cdn.nintendo.net",
    "api.p01.lp1.ctest.srv.nintendo.net",
    "api-ipv6.p01.lp1.ctest.srv.nintendo.net",
}


def is_conntest(name):
    n = name.lower()
    return n == CONNTEST or n in CTEST or (n.endswith(".nintendo.net") and "ctest" in n)


# ---------------------------------------------------------------- scelta IP
def local_ips():
    ips = set()
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            ips.add(ip)
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    return sorted(i for i in ips if not i.startswith(("127.", "169.254.")))


def choose_ip():
    if ARGS:
        return ARGS[0]
    ips = local_ips()
    if not ips:
        sys.exit("Nessun IP locale trovato. Passalo a mano: python fakenet.py 192.168.50.137")
    if len(ips) == 1:
        return ips[0]
    print("Il PC ha piu' reti. Scegli quella a cui e' collegata la Switch:")
    for n, ip in enumerate(ips, 1):
        print(f"  {n}) {ip}")
    while True:
        s = input("Numero: ").strip()
        if s.isdigit() and 1 <= int(s) <= len(ips):
            return ips[int(s) - 1]


IP = choose_ip()
IPB = socket.inet_aton(IP)
LOCALB = socket.inet_aton("127.0.0.1")


def log(*a):
    if not QUIET:
        print(time.strftime("%H:%M:%S"), *a, flush=True)


# ---------------------------------------------------------------- DNS
def parse_name(q):
    labels, i = [], 12
    while i < len(q) and q[i] != 0:
        n = q[i]
        if n & 0xC0:
            return None, None
        labels.append(q[i + 1:i + 1 + n].decode(errors="ignore"))
        i += n + 1
    return ".".join(labels), i


def target_ip(name):
    """Test connessione -> PC. Tutto il resto -> 127.0.0.1 (rifiuto immediato)."""
    return IPB if is_conntest(name) else LOCALB


def build_reply(q):
    if len(q) < 17:
        return None
    name, i = parse_name(q)
    if name is None or i + 5 > len(q):
        return None
    qtype = struct.unpack(">H", q[i + 1:i + 3])[0]
    question = q[12:i + 5]
    rd = q[2] & 0x01
    flags = 0x8180 if rd else 0x8080
    if qtype == 1:  # A
        head = q[:2] + struct.pack(">HHHHH", flags, 1, 1, 0, 0)
        ans = b"\xc0\x0c" + struct.pack(">HHIH", 1, 1, 30, 4) + target_ip(name)
        return name, qtype, head + question + ans
    # AAAA e altri tipi: risposta vuota (NOERROR) cosi' la Switch usa IPv4
    head = q[:2] + struct.pack(">HHHHH", flags, 1, 0, 0, 0)
    return name, qtype, head + question


def dns_udp():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind((IP, 53))
    except OSError as e:
        print(f"[ERRORE] Impossibile usare {IP}:53 -> {e}")
        print("Controlla che l'IP sia quello attuale del PC (ipconfig) e che la porta 53 sia libera.")
        os._exit(1)
    if sys.platform == "win32":
        try:
            s.ioctl(socket.SIO_UDP_CONNRESET, False)
        except Exception:
            pass
    log(f"DNS UDP in ascolto su {IP}:53")
    while True:
        try:
            q, addr = s.recvfrom(1024)
            r = build_reply(q)
            if r:
                name, qtype, data = r
                dest = "PC" if is_conntest(name) else "127.0.0.1"
                log(f"DNS  {addr[0]:15} {name} (tipo {qtype}) -> {dest if qtype == 1 else 'vuota'}")
                s.sendto(data, addr)
        except Exception as e:
            log("DNS errore:", e)


def dns_tcp():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind((IP, 53))
    except OSError:
        return
    s.listen(8)

    def handle(c):
        try:
            c.settimeout(3)
            ln = c.recv(2)
            if len(ln) < 2:
                return
            q = c.recv(struct.unpack(">H", ln)[0])
            r = build_reply(q)
            if r:
                c.sendall(struct.pack(">H", len(r[2])) + r[2])
        except Exception:
            pass
        finally:
            c.close()

    while True:
        c, _ = s.accept()
        threading.Thread(target=handle, args=(c,), daemon=True).start()


# ---------------------------------------------------------------- HTTP
HTML = (b"<html><head><title>HTML Page</title></head>"
        b"<body>This is test.html page</body></html>")


class Handler(BaseHTTPRequestHandler):
    server_version = "nginx"
    sys_version = ""

    def _reply(self, send_body=True):
        host = (self.headers.get("Host") or "").split(":")[0].lower()
        if host == CONNTEST:
            code, ctype, body = 200, "text/html", HTML
        elif is_conntest(host):
            code, ctype, body = 200, "text/plain", b"ok"
        else:
            code, ctype, body = 404, "text/plain", b""
        log(f"HTTP {self.client_address[0]:15} {self.command} {host}{self.path} -> {code}")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Organization", "Nintendo")
        self.send_header("Connection", "close")
        self.end_headers()
        if send_body:
            self.wfile.write(body)

    def do_GET(self):
        self._reply()

    def do_HEAD(self):
        self._reply(False)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n:
            self.rfile.read(n)
        self._reply()

    do_PUT = do_POST

    def log_message(self, *a):
        pass


def http():
    try:
        srv = ThreadingHTTPServer((IP, 80), Handler)
    except OSError as e:
        print(f"[ERRORE] Impossibile usare {IP}:80 -> {e}")
        print("Controlla l'IP (ipconfig) e chiudi eventuali programmi sulla porta 80 (IIS, Skype, XAMPP).")
        os._exit(1)
    log(f"HTTP in ascolto su {IP}:80")
    srv.serve_forever()


# ---------------------------------------------------------------- main
if __name__ == "__main__":
    print("=" * 56)
    print("  FakeNet per Switch  -  DNS + test connessione Nintendo")
    print(f"  IP PC (DNS da mettere sulla Switch): {IP}")
    print("=" * 56)
    threading.Thread(target=dns_udp, daemon=True).start()
    threading.Thread(target=dns_tcp, daemon=True).start()
    time.sleep(0.3)
    try:
        http()
    except KeyboardInterrupt:
        print("\nChiuso.")
