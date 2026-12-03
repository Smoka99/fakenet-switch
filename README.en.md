# FakeNet Switch

[🇮🇹 Italiano](README.md) · 🇬🇧 English

A tiny PC-side server (pure Python, no dependencies) that makes a **Nintendo Switch** believe it is online on a network **without internet**, so you can talk to the console over LAN (for example to send payloads to a homebrew loader) using a regular wifi router instead of an ESP32 bridge.

> Intended for local use with homebrew on your **own** console. It forwards no traffic and contacts no Nintendo server.

## What it does

`fakenet.py` opens two services **only on the PC IP you choose** (the one on the Switch's wifi network):

1. **DNS (port 53)**
   - Nintendo connectivity-test domains (`conntest...`, `ctest...`) → PC IP
   - every other domain → `127.0.0.1` (the Switch is refused immediately instead of waiting for timeouts)
   - IPv6 (AAAA) queries → empty answer
2. **HTTP (port 80)**
   - answers the connectivity test like Nintendo's servers (`200`, `X-Organization: Nintendo`)

`send_payload.py` sends a file to the Switch over TCP (connect, send, half-close, read response), like the ESP32 bridge did.

## Requirements

- Python 3.8+
- PC and Switch on the same network (client isolation off)
- Optional: PC on internet via Ethernet while wifi is only for the Switch

## Usage

```
python fakenet.py 192.168.50.137      # PC IP on the Switch's wifi network
```

On the Switch: Settings → Internet → your network → Change settings → DNS settings → **Manual** → primary DNS = PC IP, then run **Test connection**.

Send a payload:

```
python send_payload.py file.bin <switch_ip> <port>
```

On Windows with Ethernet (internet) + wifi (no internet), give Ethernet priority:

```
netsh interface ipv4 set interface "Wi-Fi" metric=100
netsh interface ipv4 set interface "Ethernet" metric=10
```

FakeNet Switch answers the DNS queries it receives. DNS alone does not isolate the console from the internet: connections to IP addresses or through other resolvers can still reach the internet if the network has an upstream route.

To isolate the Switch, use a LAN with no WAN connection or configure the router or firewall to block the console’s outbound internet traffic over IPv4 and IPv6 while allowing LAN access to the PC. If the PC has internet access over Ethernet, disable internet connection sharing and forwarding between interfaces. The metrics above only change the PC’s interface priority.

## Troubleshooting

- `WinError 10049`: the IP you passed is no longer the PC's; check `ipconfig`.
- No `DNS` lines: DNS not saved on the Switch, wrong IP, Windows network set to Public, or firewall blocking Python.
- `DNS` but no `HTTP`: port 80 blocked or in use.
- PC cannot reach the Switch: disable AP/client isolation on the router.
- `dauth` every ~40 s: expected, the Switch tries Nintendo auth over HTTPS and gets refused.

## Status

- ✅ Switch connection test passes (`200` on `ctest` domains)
- ⚠️ Payload sending / homebrew launch depends on your loader and should be verified on your setup

## Credits

Connectivity-test behavior is inspired by [90DNS](https://github.com/meganukebmp/Switch_90DNS_tester) and `fernando-granco/switch2-homebrew`. Not affiliated with or endorsed by Nintendo.

## License

[MIT](LICENSE)
