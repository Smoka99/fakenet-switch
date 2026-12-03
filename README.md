# FakeNet Switch

🇮🇹 Italiano · [🇬🇧 English](README.en.md)

Piccolo server da PC (solo Python, nessuna dipendenza) che fa credere alla **Nintendo Switch** di essere online su una rete **senza internet**, così puoi usare la console in LAN con il PC (per esempio per inviare payload a un loader homebrew) usando un normale router wifi invece di un ESP32.

> Pensato per uso locale con homebrew sulla **propria** console. Non inoltra traffico e non contatta nessun server Nintendo.

---

## A cosa serve

La Switch, appena si connette a una rete wifi, fa un "test di connessione" verso i server Nintendo. Se non riceve le risposte attese, considera la rete offline (o mostra il portale captive) e alcune funzioni di rete non partono.

Questo progetto sostituisce il bridge ESP32 (`Switch2Bridge`) con il PC stesso:

| | ESP32 bridge | FakeNet Switch |
|---|---|---|
| Hardware extra | ESP32 | nessuno |
| Velocità | limitata dalla seriale | velocità della tua LAN/wifi |
| Rete | AP dedicato dell'ESP32 | il tuo router wifi |
| PC con internet | sì (via Ethernet) | sì (via Ethernet) |

## Cosa fa

`fakenet.py` apre due servizi **solo sull'IP del PC che scegli** (quello della rete wifi della Switch):

1. **DNS (porta 53)**
   - domini del test connessione Nintendo (`conntest...`, `ctest...`) → IP del PC;
   - tutti gli altri domini (es. `dauth`, `sun`, `veer`) → `127.0.0.1`, così la Switch viene rifiutata subito e non resta in attesa di timeout;
   - richieste IPv6 (AAAA) → risposta vuota, la Switch usa IPv4.
2. **HTTP (porta 80)**
   - risponde come i server Nintendo al test di connettività (`200`, header `X-Organization: Nintendo`).

`send_payload.py` invia un file alla Switch via TCP (connessione, invio, half-close, lettura della risposta), come faceva il bridge ESP32.

```
 Internet ── cavo ── [PC]  ── wifi ──┐
                      │               ├── [Router wifi]
                      │ DNS + HTTP    │
                      └───────────── [Switch]  (DNS manuale = IP del PC)
```

## Requisiti

- Python 3.8 o successivo (Windows, Linux o macOS)
- PC e Switch sulla **stessa rete** (stesso router wifi, isolamento client disattivato)
- Facoltativo: PC con internet via Ethernet mentre il wifi serve solo per la Switch

## Installazione

```
git clone https://github.com/Smoka99/fakenet-switch.git
cd fakenet-switch
```

Nessuna dipendenza da installare.

## Uso

### 1. Trova l'IP del PC sulla rete wifi

```
ipconfig            (Windows)
ip addr             (Linux)
```

Cerca l'indirizzo IPv4 della scheda collegata al router a cui si collegherà la Switch (es. `192.168.50.137`).

### 2. Avvia il server

```
python fakenet.py 192.168.50.137
```

Senza argomento ti elenca gli IP del PC e ti fa scegliere. Con `-q` stampa meno log.

Se compare il riquadro "FakeNet per Switch" e le righe `DNS UDP in ascolto` e `HTTP in ascolto`, è partito. **Lascia la finestra aperta.**

### 3. Imposta la Switch

Impostazioni → Internet → Impostazioni Internet → la tua rete → *Cambia impostazioni* → *Impostazioni DNS* → **Manuale** → DNS primario = IP del PC (e anche il secondario). Salva e fai **Test connessione**.

Nel terminale devono comparire righe come:

```
13:07:30 DNS  192.168.50.182  ctest.p01.ctest.srv.nintendo.net (tipo 1) -> PC
13:07:30 HTTP 192.168.50.182  GET ctest.p01.ctest.srv.nintendo.net/ -> 200
```

### 4. Invia un payload (opzionale)

```
python send_payload.py file.bin <ip_switch> <porta>
```

L'IP della Switch è quello che ha sul router wifi (es. `192.168.50.182`), la porta è quella del tuo loader.

### PC con internet via Ethernet + wifi senza internet (Windows)

Dai priorità alla scheda cablata (prompt amministratore, adatta i nomi con `netsh interface ipv4 show interfaces`):

```
netsh interface ipv4 set interface "Wi-Fi" metric=100
netsh interface ipv4 set interface "Ethernet" metric=10
```

FakeNet Switch risponde alle richieste DNS che riceve. Il DNS da solo non isola la console da Internet: connessioni a indirizzi IP diretti o tramite altri resolver possono ancora uscire se la rete dispone di una via verso Internet.

Per isolare la Switch, usa una LAN senza collegamento WAN oppure configura il router o il firewall per bloccare il traffico della console verso Internet, sia IPv4 sia IPv6, mantenendo l’accesso LAN al PC. Se il PC è collegato a Internet via Ethernet, disattiva la condivisione della connessione e l’inoltro tra le interfacce. Le metriche qui sopra cambiano soltanto la priorità delle interfacce del PC.

## Problemi comuni

| Problema | Causa / soluzione |
|---|---|
| `WinError 10049` | l'IP passato non è più del PC: controlla `ipconfig` e riavvia con l'IP attuale |
| `py` / `python` non trovato | apri il prompt **non** come amministratore, oppure usa `python` al posto di `py`, o reinstalla Python con "Add to PATH" |
| Nessuna riga `DNS` nel terminale | DNS non salvato sulla Switch, IP sbagliato, rete Windows su "Pubblica" o firewall che blocca Python: imposta la rete su *Privata* e consenti Python |
| Righe `DNS` ma nessuna `HTTP` | porta 80 bloccata o occupata (IIS, Skype, XAMPP) |
| Il PC non vede la Switch | disattiva l'isolamento client (AP isolation) del router wifi |
| `dauth` ogni ~40 s nel log | normale: la Switch tenta l'autenticazione Nintendo su HTTPS, che viene rifiutata a `127.0.0.1` |
| L'IP della Switch cambia | riservalo nel DHCP del router |

## Stato del progetto

- ✅ Test di connessione della Switch superato con il server avviato su un router wifi (risposte `200` ai domini `ctest`)
- ⚠️ L'invio del payload e l'avvio di app homebrew dipendono dal loader usato e vanno verificati sul tuo setup

Segnala problemi aprendo una issue con il log del terminale.

## Limiti

- Niente HTTPS: i servizi Nintendo su 443 non sono emulati (è voluto).
- Pensato per reti locali private: non esporlo su reti non fidate.
- Testato su Windows 11 con Python 3.

## Crediti

Il comportamento di risposta al test di connettività Nintendo si ispira a [90DNS](https://github.com/meganukebmp/Switch_90DNS_tester) e al progetto `fernando-granco/switch2-homebrew`, già usati nel bridge ESP32 originale. Nintendo e Switch sono marchi di Nintendo; il progetto non è affiliato né approvato da Nintendo.

## Licenza

[MIT](LICENSE)
