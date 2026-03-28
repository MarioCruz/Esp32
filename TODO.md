# ESP32 EnvMonitor TODO

## Touch Screen
- [x] XPT2046 touch driver (touch.py) with calibrated coordinates
- [x] TOUCH_ENABLED config flag for E32R40T vs E32N40T
- [x] Tap TEMP card — history graph (C or F)
- [x] Tap CO2 card — history graph
- [x] Tap HUMID card — history graph
- [x] Tap LIGHT card — history graph
- [x] Tap PRESSURE card — history graph
- [x] Tap WIFI card — show IP, gateway, DNS
- [x] Tap TIME card — NTP resync, UTC, timezone, uptime
- [x] Tap SD card — show log file listing with sizes
- [x] Tap status bar — WiFi configuration UI
- [x] Touch calibration test utilities (utils/)
- [x] Tap debounce (opening tap doesn't bleed into dismiss/next action)
- [x] Screen clears to black before every panel and dashboard redraw

## History Graphs (graph.py)
- [x] Full-screen line graphs from SD card CSV data
- [x] Supports co2, temp_c, humidity, lux, pressure
- [x] Stats bar (min / max / current value + unit)
- [x] Grid lines at 25/50/75%
- [x] X-axis time labels (first and last timestamp)
- [x] Memory-safe read: no per-line timestamp accumulation, trim per-file
- [x] In-place temperature conversion (no extra list allocation)
- [x] "tap to exit" dismissal with debounce

## WiFi Configuration UI (wifi_config_ui.py)
- [x] List configured networks
- [x] Scan for available networks with signal strength
- [x] Add network from scan results (prompts for password)
- [x] Add network manually (enter SSID + password)
- [x] Persistent storage via wifi_config_store (JSON on SD)
- [x] On-screen QWERTY keyboard (keyboard.py) for text input

## SD Card
- [x] CSV data logging with daily file rotation (envlog_YYMMDD.csv)
- [x] Write timeout protection in sdcard.py (300 ms max)
- [x] Mount retry with progressive delays (3 attempts)
- [x] Remount on demand if not mounted when graph is opened
- [x] Error logging to /sd/error.log via sdlog.errlog()
- [ ] Reformat SD card from Mac as FAT32 to get full 16GB capacity

## Speaker (JST 1.25mm 2-pin, 8Ω)
- [x] Boot-up melody (retro riff)
- [x] CO2 alert tone when crossing 1500 ppm
- [x] Humidity alert beep at 80%+
- [ ] Configurable alert thresholds in config.py
- [ ] Different tones per alert type (CO2, WiFi lost, etc.)

## Other
- [x] WiFi auto-reconnect (checks every 60s)
- [x] NTP re-sync periodically (resyncs every hour)
- [x] Battery level gauge in dashboard title bar
- [x] Lazy module loading for graph and WiFi config UI (saves boot RAM)
- [ ] Battery level card if running on LiPo (ADC on GPIO34)
- [ ] Configurable alert thresholds in config.py
