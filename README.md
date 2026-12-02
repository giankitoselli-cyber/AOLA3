# AOLA — Arduino Oscilloscope Laser Analyser (v3.0)

Sistema integrato hardware/software per il controllo temporizzato di sorgenti laser e l'acquisizione ad alta velocità di segnali piezoelettrici tramite microcontrollore **Arduino** e convertitore analogico-digitale a 16 bit **ADS1115**.

Sviluppato per la caratterizzazione elettromeccanica di attuatori polimerici fotoresponsivi sia in regime impulsivo (*attuazione semplice*) sia in regime oscillatorio continuo (*attuazione complessa*).

---

## Architettura del sistema

Il progetto si compone di due moduli che comunicano via seriale a **1 000 000 baud**:

1. **Firmware Arduino (`AOLA_firmware/`):** gestisce la modulazione PWM del laser con cicli programmabili (`INIT_DELAY`, `TIME_ON`, `TIME_OFF`), pilota il convertitore ADS1115 in modalità differenziale continua con interrupt hardware su pin `ALRT/RDY` e trasmette in tempo reale le coppie `Tempo_ms;Valore_RAW`.
2. **Interfaccia Desktop (`AOLA3.py`):** applicazione multi-thread realizzata in `customtkinter` che offre controllo di puntamento laser con blocco di sicurezza al 50% di potenza, oscilloscopio grafico in tempo reale, modalità *Live Stream* senza salvataggio ed esportazione automatica in fogli Excel multi-sessione (`.xlsx`) o file `.csv`/`.txt`.

---

## Collegamenti Hardware

| Segnale / Modulo | Pin Arduino | Note tecniche |
| :--- | :--- | :--- |
| **Controllo Laser (PWM)** | `D9` | Modulazione potenza 0–100% (0–255 PWM) |
| **Uscita DAC / Rampa** | `D10` | Segnale analogico proporzionale all'avanzamento temporale |
| **Interrupt ADS1115 (`ALRT/RDY`)** | `D2` | Trigger hardware su fronte di discesa (`FALLING`) a conversione completata |
| **Bus I2C (`SDA` / `SCL`)** | `A4` / `A5` | Indirizzo ADS1115 `0x48` |
| **Ingresso Segnale Piezoelettrico** | `A0` – `A3` (ADS1115) | Lettura differenziale (`MUX_DIFF_0_3`) |

### Librerie Firmware richieste (Arduino IDE)
- `Wire.h` (integrata)
- `Adafruit_ADS1X15` (installabile dal Library Manager di Arduino IDE)

---

## Protocollo Seriale (`1000000 baud`)

L'interfaccia sincronizza i parametri sperimentali inviando comandi ASCII terminati da `\n`:

| Comando | Parametro | Descrizione |
| :--- | :--- | :--- |
| `V` | — | Handshake di verifica connessione (risposta attesa: `READY`) |
| `L<0-255>` | PWM | Accensione immediata laser in modalità puntamento/mira |
| `p<0-100>` | `%` | Potenza laser durante l'acquisizione |
| `m<ms>` | $\text{ms}$ | Durata impulso laser ON (`TIME_ON`) |
| `e<ms>` | $\text{ms}$ | Durata pausa laser OFF (`TIME_OFF`) |
| `d<ms>` | $\text{ms}$ | Ritardo iniziale prima del primo impulso (`INIT_DELAY`) |
| `g<0-5>` | Indice | Guadagno PGA ADS1115 (`0`: ±6.144 V, `1`: ±4.096 V, `2`: ±2.048 V, `3`: ±1.024 V, `4`: ±0.512 V, `5`: ±0.256 V) |
| `f<SPS>` | $\text{SPS}$ | Frequenza di campionamento (`860`, `475`, `250`, `128`, `64`, `32`, `16`, `8`) |
| `t<ms>` | $\text{ms}$ | Durata totale dell'acquisizione |
| `s` / `q` | — | Avvio acquisizione (`s`) / Interruzione immediata (`q`) |

---

## Installazione ed Esecuzione

### Avvio da sorgente Python
```bash
git clone [https://github.com/giankitoselli-cyber/AOLA.git](https://github.com/giankitoselli-cyber/AOLA.git)
cd AOLA
pip install -r requirements.txt
python AOLA3.py
```

### Generazione pacchetto standalone (macOS)
```bash
pyinstaller AOLA3.spec
```

*(Nota: la modalità sviluppatore `DEV MODE`, che sblocca il terminale seriale diretto e rimuove i vincoli tra durata e frequenza di campionamento, è protetta dal codice predefinito `AOLA2026` modificabile in `AOLA3.py`).*

---

## Licenza

Distribuito sotto licenza **MIT**.