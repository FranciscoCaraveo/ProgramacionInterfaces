const int PIN_DEL_SENSOR = A0;         
const int PIN_DEL_BUZZER = 8;           
const int ESPERA_ENTRE_LECTURAS = 100;  

const int SONAR = HIGH;
const int SILENCIO = LOW;

void setup() {
  Serial.begin(9600);

  pinMode(PIN_DEL_BUZZER, OUTPUT);
  digitalWrite(PIN_DEL_BUZZER, SILENCIO);
}

void pitar(int duracion, int pausa) {
  digitalWrite(PIN_DEL_BUZZER, SONAR);
  delay(duracion);
  digitalWrite(PIN_DEL_BUZZER, SILENCIO);
  delay(pausa);
}

void sonarAprobada() {
  pitar(150, 150);   
  pitar(150, 150);
}

void sonarReprobada() {
  pitar(400, 200);
  pitar(400, 200);
  pitar(400, 200);
}

void loop() {
  int lectura = analogRead(PIN_DEL_SENSOR);
  Serial.println(lectura);

  if (Serial.available() > 0) {
    char orden = Serial.read();

    if (orden == 'A') {
      sonarAprobada();
      Serial.println("LISTO");
    }
    if (orden == 'R') {
      sonarReprobada();
      Serial.println("LISTO");
    }
  }

  delay(ESPERA_ENTRE_LECTURAS);
}
