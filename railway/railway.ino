#include <Servo.h>

const byte TRIG1 = 2, ECHO1 = 3;
const byte TRIG2 = 4, ECHO2 = 5;
const byte RED_LED = 6, GREEN_LED = 7;
const byte BUZZER = 8, SERVO_PIN = 9;
const int THRESHOLD = 50;
const int HYSTERESIS = 5;
const int OPEN_ANGLE = 0, CLOSED_ANGLE = 90;

const bool USE_BUZZER = true;
const bool ACTIVE_BUZZER = false; 

Servo barrier;
int sensor1 = -1, sensor2 = -1;
bool near1 = false, near2 = false;
bool fault = true, occupied = true;
bool manualMode = false, manualClosed = true, manualAlarm = true;
bool alarm = true;
int angle = CLOSED_ANGLE;
byte phase = 0, freeCount = 0;
unsigned long lastSample = 0;

int readDistance(byte trig, byte echo) {
  digitalWrite(trig, LOW);
  delayMicroseconds(2);
  digitalWrite(trig, HIGH);
  delayMicroseconds(10);
  digitalWrite(trig, LOW);
  unsigned long duration = pulseIn(echo, HIGH, 30000UL);
  if (duration == 0) return -1;
  int cm = duration / 58UL;
  return (cm >= 2 && cm <= 400) ? cm : -1;
}

bool detectObject(int cm, bool previous) {
  if (cm <= THRESHOLD) return true;
  if (cm >= THRESHOLD + HYSTERESIS) return false;
  return previous;
}

void updateState() {
  fault = (sensor1 < 0 || sensor2 < 0);
  if (fault) {
    occupied = true;
    freeCount = 0;
    return;
  }

  near1 = detectObject(sensor1, near1);
  near2 = detectObject(sensor2, near2);

  if (near2) phase = 3;
  else if (near1 && phase != 3) phase = 1;
  else if (!near1 && phase == 1) phase = 2;

  if (phase == 3 && !near1 && !near2) {
    if (++freeCount >= 3) {
      phase = 0;
      freeCount = 0;
    }
  } else {
    freeCount = 0;
  }

  occupied = (phase != 0 || near1 || near2);
}

void applyOutputs() {
  bool closed = occupied || (manualMode && manualClosed);
  alarm = occupied || (manualMode && manualAlarm);
  angle = closed ? CLOSED_ANGLE : OPEN_ANGLE;

  barrier.write(angle);
  digitalWrite(RED_LED, (closed || alarm) ? HIGH : LOW);
  digitalWrite(GREEN_LED, (!closed && !alarm) ? HIGH : LOW);

  if (USE_BUZZER) {
    if (ACTIVE_BUZZER) digitalWrite(BUZZER, alarm ? HIGH : LOW);
    else if (alarm) tone(BUZZER, 2000);
    else noTone(BUZZER);
  }
}

void handleCommand(char command) {
  if (command == '\n' || command == '\r' || command == ' ') return;

  if (command == 'A') {
    manualMode = false;
  } else if (command == 'M') {
    manualClosed = (angle == CLOSED_ANGLE);
    manualAlarm = alarm;
    manualMode = true;
  } else if (command == 'O' || command == 'C' ||
             command == 'S' || command == 'Q') {
    if (!manualMode) {
      Serial.println("ERR;MANUAL_REQUIRED");
      return;
    }
    if ((command == 'O' || command == 'Q') && occupied) {
      Serial.println("ERR;OCCUPIED_OR_FAULT");
      return;
    }
    if (command == 'O') manualClosed = false;
    if (command == 'C') manualClosed = true;
    if (command == 'S') manualAlarm = true;
    if (command == 'Q') manualAlarm = false;
  } else {
    Serial.println("ERR;UNKNOWN_COMMAND");
    return;
  }

  applyOutputs();
  Serial.print("OK;");
  Serial.println(command);
}

void sendData() {
  Serial.print("DATA;");
  Serial.print(sensor1); Serial.print(';');
  Serial.print(sensor2); Serial.print(';');
  Serial.print(occupied ? 1 : 0); Serial.print(';');
  Serial.print(angle); Serial.print(';');
  Serial.print(alarm ? 1 : 0); Serial.print(';');
  Serial.print(manualMode ? 1 : 0); Serial.print(';');
  Serial.print(phase); Serial.print(';');
  Serial.println(fault ? 1 : 0);
}

void setup() {
  Serial.begin(9600);
  pinMode(TRIG1, OUTPUT); pinMode(ECHO1, INPUT);
  pinMode(TRIG2, OUTPUT); pinMode(ECHO2, INPUT);
  digitalWrite(TRIG1, LOW); digitalWrite(TRIG2, LOW);
  pinMode(RED_LED, OUTPUT); pinMode(GREEN_LED, OUTPUT);
  pinMode(BUZZER, OUTPUT);
  digitalWrite(BUZZER, LOW);
  barrier.write(CLOSED_ANGLE);
  barrier.attach(SERVO_PIN);
  applyOutputs();
  Serial.println("READY;RAILWAY;1");
}

void loop() {
  if (millis() - lastSample >= 250UL) {
    lastSample = millis();
    sensor1 = readDistance(TRIG1, ECHO1);
    delay(70);
    sensor2 = readDistance(TRIG2, ECHO2);
    updateState();
    applyOutputs();
    sendData();
  }

  while (Serial.available() > 0) {
    handleCommand((char)Serial.read());
  }
}
