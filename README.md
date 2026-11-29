# Cooper & Hunter AC ESPHome Controller

Local control for a Cooper & Hunter mini-split using ESPHome and a BSS138-based UART level shifter. This setup replaces the original YD6800 WiFi module and exposes the indoor unit as a Home Assistant climate entity.

This project is provided as-is, without warranty. Use it at your own risk.

## What It Does

- Local Home Assistant control, no cloud dependency
- UART-based control through a custom ESPHome external component
- Power, mode, target temperature, fan speed, swing control
- Sleep preset, health/ionizer toggle, front-panel display on/off
- Off-timer and on-timer support (0-1440 min, 1-minute resolution)
- Timer remaining and room temperature exposed in Home Assistant
- Optional onboard OLED display (IP, mode, temperatures) on the ESP32-C3 example
- ESPHome web interface for local access
- Boot button toggles power (restores last active mode or OFF)

## Hardware

Tested boards (one example config each):

| Board | Config | Framework | UART TX | UART RX | Boot button |
|---|---|---|---|---|---|
| ESP32-C3 with 72x40 OLED (Lolin C3 mini style) | `esp32-c3-cooperhunter.yaml` | arduino | GPIO3 | GPIO4 | GPIO9 |
| ESP32-C6 (no OLED) | `esp32-c6-cooperhunter.yaml` | esp-idf (Arduino core does not support C6) | GPIO3 | GPIO4 | GPIO9 |
| Classic ESP32 DevKit (ESP32-WROOM-32, 30-pin) | `esp32-devkit-cooperhunter.yaml` | esp-idf | GPIO17 (TX2) | GPIO16 (RX2) | GPIO0 (BOOT) |

Also needed:

- BSS138 4-channel bidirectional level shifter (no regulator on board: `LV` and `HV` are inputs)
- Cooper & Hunter indoor unit using the original WiFi module connector

The component itself is board-independent; only the pins and the `esp32:` block differ.
On a classic ESP32 never use GPIO6-11 (wired to the flash chip; GPIO9 would crash it),
which is why that config uses GPIO0 for the boot button.

## Wiring

The AC connector supplies 5V and has two 5V-level UART lines. The level shifter only
converts the two data lines; it does not power anything.

### Power

| AC wire | Goes to |
|---|---|
| Red `5V` | ESP `5V` / `VIN` pin (the board's own regulator makes 3.3V) |
| Black `GND` | Level shifter `GND` (HV side) |

| ESP pin | Level shifter |
|---|---|
| `3V3` | `LV` |
| `GND` | `GND` (LV side) |

Shifter `HV` can stay unconnected: the AC already pulls its data lines up to 5V.
Connecting `HV` to 5V as well does no harm.

Never feed the AC's 5V into the ESP's `3V3` pin. On a DevKit, use `VIN`, not the
`VN` sensor pin next to `D34`.

### Data (verified on hardware)

| ESP pin | Shifter LV | Shifter HV | AC wire |
|---|---|---|---|
| UART TX | `LV2` | `HV2` | Yellow (AC receives commands) |
| UART RX | `LV1` | `HV1` | Blue (AC sends status) |

Any shifter channel works as long as each LV pin and its HV pin are the same channel.
What matters is that the ESP's TX reaches the AC's RX and vice versa.

Wire colours can differ between units and harnesses. If the room temperature stays
`NA`/`nan` and the log shows no `ch_ac` status lines (the component queries the AC every
5 s and logs every reply, even a bad one), **swap the two data wires**. That was the fix
on the tested unit, where the colours were the opposite of what was first assumed.

Quick multimeter check before connecting the ESP (AC powered, black probe on Black):
Red, Blue and Yellow should all read about 5V.

OLED pins used by the ESP32-C3 sample config:

- `GPIO5` = `SDA`
- `GPIO6` = `SCL`

## Repository Layout

```text
.
├── esp32-c3-cooperhunter.yaml      # ESP32-C3 + OLED (arduino)
├── esp32-c6-cooperhunter.yaml      # ESP32-C6 (esp-idf)
├── esp32-devkit-cooperhunter.yaml  # classic ESP32 DevKit (esp-idf)
├── secrets.example.yaml
├── init_secrets.py
├── LICENSE
├── components/
│   └── cooper_hunter_ac/
│       ├── __init__.py
│       ├── climate.py
│       └── cooper_hunter_ac.h
└── zigbee/                         # ESP32-C6 over Zigbee (ZHA), no Wi-Fi
    ├── esp32-c6-cooperhunter-zigbee.yaml
    ├── partitions_zb.csv
    └── cooperhunter_zha_quirk.py   # ZHA quirk for the extras
```

## Setup

1. Generate `secrets.yaml` automatically:

```python
python3 init_secrets.py
```

2. Edit `secrets.yaml` and set your Wi-Fi credentials.
3. Flash the device with the config for your board:

### Example for macOS; adjust --device for your system
```zsh
esphome run esp32-devkit-cooperhunter.yaml --device /dev/cu.usbserial-0001
```

4. After the first flash, use OTA or `esphome logs <config>.yaml` to find the IP.
   Add a `manual_ip:` block under `wifi:` if you want a static address.
5. Open the ESPHome web UI or adopt the device from Home Assistant.

The generated secrets include:

- `cooper_hunter_api_key`: ESPHome API encryption key (the C6 and DevKit configs also use it for encrypted OTA)
- `cooper_hunter_ota_password`: OTA password (C3 config)
- `web_user`: defaults to `admin`
- `web_pass`: random web password

## Home Assistant

The device exposes (entity IDs depend on the device name and area HA assigns):

| Entity | Type | Description |
|--------|------|-------------|
| `climate.cooper_hunter_ac` | Climate | Mode, temp, fan, swing, sleep preset |
| `switch.cooper_hunter_display` | Switch | AC front panel display on/off |
| `switch.cooper_hunter_health` | Switch | Health/ionizer on/off |
| `switch.cooper_hunter_on_timer` | Switch | Selects on-timer vs off-timer mode |
| `switch.cooper_hunter_debug_raw` | Switch | Logs raw status packets |
| `number.cooper_hunter_timer` | Number | Timer duration (0-1440 min) |
| `sensor.cooper_hunter_timer_remaining` | Sensor | Live timer countdown |
| `sensor.cooper_hunter_room_temperature` | Sensor | Indoor unit's room temperature (C6 and DevKit configs) |
| `sensor.cooper_hunter_wifi_signal` | Sensor | Wi-Fi signal strength |
| `binary_sensor.cooper_hunter_boot_button` | Binary sensor | Onboard boot button power toggle |

If you replace a board and want to keep the old entity IDs, flash the new board with the
same `name:` and API key. If HA already adopted it under another name, rename the entity
IDs in HA.

## Zigbee option (ESP32-C6, Home Assistant ZHA)

For an indoor unit where Wi-Fi is too weak (for example a board inside the unit's casing),
`zigbee/` runs the same component on an ESP32-C6 as a Zigbee router, using
[luar123/zigbee_esphome](https://github.com/luar123/zigbee_esphome) (pinned commit, ESPHome
2026.6+). Same wiring as the C6 Wi-Fi config (TX GPIO3, RX GPIO4). Fits a 4 MB C6 with the
included `partitions_zb.csv`.

What Home Assistant gets:

| Feature | How |
|---|---|
| Power, Off/Auto/Cool/Heat, setpoint, fan speed, room temperature | Standard Thermostat + Fan Control clusters: a normal ZHA climate entity, no quirk needed |
| Display, Health, Sleep, Timer, Timer on-mode, Swing | Custom cluster `0xFC00`: needs the quirk |
| Dry and Fan only | ZHA's climate entity only offers off/heat_cool/cool/heat, so the quirk adds an "AC mode" select |

Setup:

1. `esphome run zigbee/esp32-c6-cooperhunter-zigbee.yaml --device <port>` (erase the flash
   first if the board ran other firmware).
2. Copy `zigbee/cooperhunter_zha_quirk.py` to `/config/custom_zha_quirks/` and add this to
   `configuration.yaml` (directly under `zha:`, not under `zigpy_config:`), then restart HA:

   ```yaml
   zha:
     custom_quirks_path: /config/custom_zha_quirks
   ```
3. ZHA > Add device, then hold the board's BOOT button for 6-8 s (LED red, then green when joined).

Things learned the hard way:

- The quirk sets `is_manufacturer_specific=False` on the `0xFC00` attributes: zigpy otherwise
  adds a manufacturer code that zigbee_esphome does not use, and every read/write fails.
- The AC has one setpoint, the Thermostat cluster two, and the stack rejects a cooling setpoint
  below the heating setpoint (`INVALID_VALUE`). The config parks the unused one (heat mode: cool
  = 30 C, other modes: heat = 16 C), so any 16-30 C setpoint is accepted.
- Reflashing keeps the pairing unless the `zigbee:` block changes; then it starts in
  factory-reset mode and needs BOOT held again with pairing open. There is no OTA over Zigbee.
- `esphome logs` over USB resets the C6 (it may end up in download mode). The config logs to
  UART0 (GPIO16/17).

## Notes

- The component builds with both `arduino` (C3) and `esp-idf` (C6, classic ESP32).
- Protocol is `9600 8N1` UART with `AA AA 12` framing.
- Target temperature is encoded as `setpoint_c - 16` in the low 5 bits of the temperature byte (rounded to the nearest degree).
- Timer resolution is 1 minute (confirmed by hardware test).
- Off-timer and on-timer use different minute byte ordering in the packets; the component handles this when parsing and sending timer values.
- Control calls are ignored until the first status packet arrives and for 15 s after it (boot grace period), so a reboot does not change the AC state.
- Only the features listed above are implemented; things like turbo/eco/quiet or extra vane presets would need extra reverse-engineering.
- Placement: the indoor unit is often at the edge of Wi-Fi range. Below about -80 dBm the
  connection becomes unreliable; a DevKit's PCB antenna did noticeably better than a small
  C6 board in the same spot.

## Safety

This is an unofficial project and not affiliated with Cooper & Hunter. Double-check wiring (especially 5V and UART lines) before powering the unit.
