# Dreame Vacuum Home Assistant Integration

## Requirements

- Home Assistant 2024.11.0 or newer
- Python 3.12+

## Installation

### Add from Link / HACS Custom Repository (Recommended)

1. Open **Settings → Marketplace** in Home Assistant (HA 2026.11+), choose **Add from link**, and enter:
   `https://github.com/hahaguo/ha-dreame`
2. Download the **Dreame Vacuum** integration.
3. Go to **Settings → Devices & Services → Add Integration** and search for **Dreame Vacuum**.

For older versions, add `https://github.com/hahaguo/ha-dreame` as a HACS custom repository and install from there.

### Manual Installation

Copy `custom_components/dreame` from this repository into your Home Assistant `custom_components/` directory and restart Home Assistant.

Then restart Home Assistant.

## Configuration

### Dreame Account (Recommended)

When adding the integration, choose **Dreame account login**, enter your DreameHome account email/phone and password, select your server/country (for example China), then pick your vacuum from the discovered devices.

### Local Connection

You can alternatively enter the vacuum host and 32-character token manually.

## Getting Token

The Dreame vacuum uses Xiaomi MiIO protocol. You need the device token:

### Using miiocli

```bash
pip install python-miio
miiocli discover
```

This will show all MiIO devices on your network with their tokens.

### Android Method

1. Install Dreame Home app
2. Enable Developer Options on your phone
3. Enable USB debugging
4. Connect phone to computer and run `adb shell`
5. Run `logcat | grep Dreame`
6. Look for the token in the logs

### iOS Method

Use a network proxy (Charles Proxy, mitmproxy) to capture the app's network traffic.

## Usage

After installation:

1. Go to Settings > Devices & Services
2. Add Integration
3. Search for "Dreame Vacuum"
4. Enter your device IP and token
5. Enjoy!

## Features

- Control vacuum (start, pause, stop, dock)
- Fan speed control
- Water level control (for mopping models)
- View battery status
- Monitor consumable life
- View cleaning statistics
- Locate vacuum
- S50 Pro (`dreame.vacuum.r9506`) account mode: full global properties, status sensors, binary sensors, settings (switches/selects/numbers/times), AI detection flags, auto-switch settings, cleaning actions, DND and off-peak charging schedules

## Contributing

Pull requests are welcome!

## License

MIT License
