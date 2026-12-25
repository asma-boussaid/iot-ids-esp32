# Wiring

| Component   | ESP32 pin | Path |
|-------------|-----------|------|
| Green LED   | D18 | D18 -> 220 ohm -> LED long leg (+); short leg (-) -> GND |
| Yellow LED  | D19 | D19 -> 220 ohm -> LED long leg (+); short leg (-) -> GND |
| Red LED     | D5  | D5  -> 220 ohm -> LED long leg (+); short leg (-) -> GND |
| Buzzer S    | D15 | signal |
| Buzzer +    | 3V3 | power |
| Buzzer -    | GND | ground |

Each LED must be in 3 separate breadboard rows:
row A: GPIO jumper + resistor leg 1
row B: resistor leg 2 + LED long leg (+)
row C: LED short leg (-) + GND jumper
