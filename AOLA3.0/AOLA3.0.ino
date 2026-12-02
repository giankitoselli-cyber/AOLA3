#include <Wire.h>
#include <Adafruit_ADS1X15.h>

Adafruit_ADS1115 ads;

// --- CONFIGURAZIONE HARDWARE ---
const int pinLaser = 9;   
const int pinDAC   = 10;  
const int pinReady = 2;   

// --- PARAMETRI DI ANALISI ---
unsigned long pPercent = 27;   
unsigned long mOn = 500;       // Tempo Laser ON (ms)
unsigned long eOff = 2500;     // Tempo Laser OFF (ms)
unsigned long dDelay = 4000;   // Ritardo iniziale (ms)
unsigned long tTotale = 30000; // MODIFICATO: Rimossa la costante 'const', ora è dinamica (default 30s)
int gGainIndex = 5;            

volatile bool nuovoDato = false;
void onDatoPronto() { nuovoDato = true; }

void setup() {
  Serial.begin(1000000); 
  pinMode(pinLaser, OUTPUT);
  pinMode(pinDAC, OUTPUT);
  analogWrite(pinLaser, 0);
  analogWrite(pinDAC, 0);
  
  if (!ads.begin()) {
    Serial.println("ERRORE_ADS_NON_TROVATO");
  } else {
    ads.setGain(GAIN_ONE); 
    ads.setDataRate(RATE_ADS1115_860SPS);
    ads.startADCReading(ADS1X15_REG_CONFIG_MUX_DIFF_0_3, true);
    
    // Attivazione Pin RDY
    Wire.beginTransmission(0x48);
    Wire.write(0x02); Wire.write(0x00); Wire.write(0x00);
    Wire.endTransmission();
    Wire.beginTransmission(0x48);
    Wire.write(0x03); Wire.write(0x80); Wire.write(0x00);
    Wire.endTransmission();
  }
  
  pinMode(pinReady, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(pinReady), onDatoPronto, FALLING);
  Serial.println("SISTEMA AOLA PRONTO");
}

void loop() {
  if (Serial.available()) {
    char c = Serial.read();
    if (c == 'L') { analogWrite(pinLaser, Serial.parseInt()); }
    if (c == 'p') { pPercent = Serial.parseInt(); }
    if (c == 'm') { mOn = Serial.parseInt(); }
    if (c == 'e') { eOff = Serial.parseInt(); }
    if (c == 'd') { dDelay = Serial.parseInt(); }
    if (c == 'g') {
      gGainIndex = Serial.parseInt();
      aggiornaGuadagno(gGainIndex);
    }
    if (c == 'f') {
      int rate = Serial.parseInt(); 
      aggiornamentoFreq(rate);
    }
    // NUOVO: Parsing della durata totale dell'acquisizione (in millisecondi)
    if (c == 't') {
      tTotale = Serial.parseInt();
    }
    if (c == 's') eseguiAnalisi();
    if (c == 'V') Serial.println("READY");
  }
}

void aggiornamentoFreq(int rate) {
  switch(rate) {
        case 860: ads.setDataRate(RATE_ADS1115_860SPS); break;
        case 475: ads.setDataRate(RATE_ADS1115_475SPS); break;
        case 250: ads.setDataRate(RATE_ADS1115_250SPS); break;
        case 128: ads.setDataRate(RATE_ADS1115_128SPS); break;
        case 64:  ads.setDataRate(RATE_ADS1115_64SPS); break;
        case 32:  ads.setDataRate(RATE_ADS1115_32SPS); break;
        case 16:  ads.setDataRate(RATE_ADS1115_16SPS); break;
        case 8:   ads.setDataRate(RATE_ADS1115_8SPS); break;
        default:  ads.setDataRate(RATE_ADS1115_860SPS); break;
    }
    ads.startADCReading(ADS1X15_REG_CONFIG_MUX_DIFF_0_3, true);
}

void aggiornaGuadagno(int idx) {
  switch (idx) {
    case 0: ads.setGain(GAIN_TWOTHIRDS); break;
    case 1: ads.setGain(GAIN_ONE); break;
    case 2: ads.setGain(GAIN_TWO); break;
    case 3: ads.setGain(GAIN_FOUR); break;
    case 4: ads.setGain(GAIN_EIGHT); break;
    case 5: ads.setGain(GAIN_SIXTEEN); break;
  }
  ads.startADCReading(ADS1X15_REG_CONFIG_MUX_DIFF_0_3, true);
}

void eseguiAnalisi() {
  while(Serial.available() > 0) Serial.read();

  unsigned long tInizio = millis();
  int laserPWM = map(pPercent, 0, 100, 0, 255);
  
  Serial.println("--- START ---");

  while (millis() - tInizio < tTotale) {
    unsigned long tAttuale = millis() - tInizio;
    
    if (Serial.available() && Serial.read() == 'q') break;

    if (tAttuale >= dDelay) {
      unsigned long tCiclo = (tAttuale - dDelay) % (mOn + eOff);
      if (tCiclo < mOn) {
        analogWrite(pinLaser, laserPWM);
      } else {
        analogWrite(pinLaser, 0);
      }
    } else {
      analogWrite(pinLaser, 0);
    }

    // Nota: map() si adatta automaticamente perché usa tTotale dinamico
    analogWrite(pinDAC, map(tAttuale, 0, tTotale, 0, 255));

    if (nuovoDato) {
      nuovoDato = false;
      int16_t res = ads.getLastConversionResults();
      Serial.print(tAttuale);
      Serial.print(";");
      Serial.println(res); 
    }
  }

  analogWrite(pinLaser, 0);
  analogWrite(pinDAC, 0);
  Serial.println("--- DONE ---");
}