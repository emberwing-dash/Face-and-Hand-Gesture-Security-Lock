#include <Wire.h>
#include <LiquidCrystal_I2C.h>

LiquidCrystal_I2C lcd(0x27, 16, 2); // Change 0x27 if your LCD uses a different address

void setup() {
  Serial.begin(9600);
  lcd.init();
  lcd.backlight();
  lcd.clear();
  lcd.setCursor(0, 0);
  lcd.print("Waiting...");
}

void loop() {
  if (Serial.available()) {
    String msg = Serial.readStringUntil('\n'); // read message from Python

    lcd.clear();
    lcd.setCursor(0, 0);

    // If message is longer than 16 chars, split on second line
    if (msg.length() > 16) {
      String line1 = msg.substring(0, 16);
      String line2 = msg.substring(16);
      lcd.print(line1);
      lcd.setCursor(0, 1);
      lcd.print(line2);
    } else {
      lcd.print(msg);
    }

    // Optional: small delay to allow message to be readable
    delay(100);
  }
}
