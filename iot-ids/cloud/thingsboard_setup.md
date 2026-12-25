# ThingsBoard Cloud setup

1. Create an account at https://eu.thingsboard.cloud
2. Entities -> Devices -> "+" -> Name: `esp32_ids_01` -> Add
3. Open the device -> Copy access token (keep it private)
4. Paste the token into `TB_TOKEN` in `esp32_firmware/ids_node/ids_node.ino`

## MQTT
- Host: eu.thingsboard.cloud, port 1883
- Username: device access token, password: empty
- Telemetry topic: `v1/devices/me/telemetry`
- Alert attribute topic (later stage): `v1/devices/me/attributes`

## Payload (Stage 2)
{"rssi":-58,"uptime_s":123,"heap_free":218000,"wifi_reconnects":0}
