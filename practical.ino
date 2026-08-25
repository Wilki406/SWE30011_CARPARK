#include <Arduino.h>
#include <Servo.h>

// PINS
const int redLED    = 2;
const int greenLED  = 3;
const int yellowLED = 4;
const int trigPin   = 5;
const int echoPin   = 6;
const int buttonPin = 7;
const int lightPin  = A0;
const int servoPin  = 9;

// SERVO
Servo gateServo;
int closedPos = 0;
int openPos   = 90;

// VARIABLES
long duration;
int distance;
int ldrValue;

int openDistance  = 15;
int closeDistance = 10;
int lightlevel    = 100;

bool motorbusy = false;
bool gateOpen  = false;

// TIMER
unsigned long openTime = 0;
const unsigned long autoCloseDelay = 3000;
bool manualOpenWhileClose = false;

// ULTRASONIC
int getDistance()
{
  digitalWrite(trigPin, LOW);
  delayMicroseconds(5);
  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);

  duration = pulseIn(echoPin, HIGH, 30000);
  if (duration == 0) return -1;
  return duration * 0.034 / 2;
}

// SETUP
void setup() {
  pinMode(redLED,    OUTPUT);
  pinMode(greenLED,  OUTPUT);
  pinMode(yellowLED, OUTPUT);
  pinMode(trigPin,   OUTPUT);
  pinMode(echoPin,   INPUT);
  pinMode(buttonPin, INPUT_PULLUP);

  Serial.begin(9600);

  gateServo.attach(servoPin);
  gateServo.write(closedPos);
}

// LOOP
void loop() {

  // Listen for commands from Python edge server
  if (Serial.available() > 0) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();

    if (cmd == "OPEN" && !motorbusy && !gateOpen) {
      motorbusy = true;
      gateServo.write(openPos);
      delay(2000);
      gateOpen = true;
      openTime = millis();
      Serial.println("STATUS:OPEN");
      motorbusy = false;

    } else if (cmd == "CLOSE" && !motorbusy && gateOpen) {
      motorbusy = true;
      gateServo.write(closedPos);
      delay(2000);
      gateOpen = false;
      manualOpenWhileClose = false;
      Serial.println("STATUS:CLOSED");
      motorbusy = false;
    }
  }

  // READ SENSORS
  distance  = getDistance();
  ldrValue  = analogRead(lightPin);
  int buttonState = digitalRead(buttonPin);

  Serial.print("Distance: ");
  Serial.print(distance);
  Serial.print(" cm | Light: ");
  Serial.println(ldrValue);

  if (distance == -1) return;

  static bool wasInOpenZone  = false;
  static bool wasInCloseZone = false;

  bool inOpenZone  = (distance < openDistance);
  bool inCloseZone = (distance < closeDistance);

  // LED LOGIC
  if (inOpenZone) {
    digitalWrite(redLED,   HIGH);
    digitalWrite(greenLED, LOW);
    if (ldrValue < lightlevel) digitalWrite(yellowLED, HIGH);
    else                        digitalWrite(yellowLED, LOW);
  } else {
    digitalWrite(redLED,    LOW);
    digitalWrite(greenLED,  HIGH);
    digitalWrite(yellowLED, LOW);
  }

  // AUTO OPEN
  if (!wasInOpenZone && inOpenZone && !gateOpen && !motorbusy) {
    motorbusy = true;
    gateServo.write(openPos);
    delay(2000);
    gateOpen = true;
    openTime = millis();
    manualOpenWhileClose = false;
    Serial.println("STATUS:OPEN");
    motorbusy = false;
  }

  // AUTO CLOSE
  if (!wasInCloseZone && inCloseZone && gateOpen && !motorbusy) {
    motorbusy = true;
    gateServo.write(closedPos);
    delay(2000);
    gateOpen = false;
    manualOpenWhileClose = false;
    Serial.println("STATUS:CLOSED");
    motorbusy = false;
  }

  // BUTTON CONTROL
  static bool lastButtonState = HIGH;

  if (lastButtonState == HIGH && buttonState == LOW && !motorbusy) {
    motorbusy = true;

    if (gateOpen) {
      gateServo.write(closedPos);
      gateOpen = false;
      manualOpenWhileClose = false;
      Serial.println("STATUS:CLOSED");

    } else {
      gateServo.write(openPos);
      gateOpen = true;
      openTime = millis();
      if (inCloseZone) manualOpenWhileClose = true;
      Serial.println("STATUS:OPEN");
    }

    delay(500);
    motorbusy = false;
  }

  lastButtonState = buttonState;

  // AUTO CLOSE TIMER
  if (gateOpen && manualOpenWhileClose && !motorbusy) {
    if (millis() - openTime > autoCloseDelay) {
      motorbusy = true;
      gateServo.write(closedPos);
      delay(2000);
      gateOpen = false;
      manualOpenWhileClose = false;
      Serial.println("STATUS:CLOSED");
      motorbusy = false;
    }
  }

  wasInOpenZone  = inOpenZone;
  wasInCloseZone = inCloseZone;

  delay(100);
}
