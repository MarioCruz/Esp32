"""
ESP32 EnvMonitor - Environmental Monitor with TFT Display
Reads CO2, temp, humidity, light from sensors
Displays on 4.0" ST7796S TFT in landscape
"""
import time
import gc
import os
import machine
import ntptime
import display
import wifi
import sdlog
import audio
import wifi_config_store
from config import WIFI_SSID, WIFI_PASSWORD, WIFI_NETWORKS, I2C_SCL_PIN, I2C_SDA_PIN, I2C_FREQUENCY, TIMEZONE_OFFSET, LOG_INTERVAL, TOUCH_ENABLED, CO2_WARN_PPM, CO2_ALERT_PPM, HUMIDITY_ALERT_PCT, DST_AUTO
_BASE_WIFI_NETWORKS = list(WIFI_NETWORKS)  # preserve original for clean reloads

print("[Main] ESP32 EnvMonitor starting...")

# Init display
display.init()

# === BOOT SEQUENCE ===
# Phase 1: Logo with line reveal
if display.show_logo("logo.bin"):
    time.sleep(2)

# Phase 2: Title screen with scan effect
display.boot_title()
time.sleep_ms(500)

# Phase 3: Init systems with progress bar
# Load WiFi networks from storage (file takes precedence over config.py)
_file_nets = wifi_config_store.load_networks()
if _file_nets:
    WIFI_NETWORKS = _file_nets + _BASE_WIFI_NETWORKS

display.boot_progress(5, "Connecting WiFi...")
ip, wifi_ok = wifi.connect_multi(WIFI_NETWORKS)
if wifi_ok:
    display.boot_progress(25, "WiFi: " + ip, display.GREEN)
    print("[Main] WiFi:", ip)
else:
    display.boot_progress(25, "WiFi: Failed", display.RED)
    print("[Main] WiFi failed")
time.sleep_ms(400)

# NTP sync
ntp_ok = False
if wifi_ok:
    display.boot_progress(35, "Syncing time...")
    try:
        ntptime.host = "time.google.com"
        ntptime.settime()
        ntp_ok = True
        display.boot_progress(45, "NTP synced", display.GREEN)
        print("[Main] NTP synced")
    except Exception as e:
        display.boot_progress(45, "NTP failed", display.RED)
        print("[Main] NTP error:", e)
time.sleep_ms(400)

# SD Card
display.boot_progress(50, "Mounting SD card...")
sd_ok = sdlog.init()
if sd_ok:
    display.boot_progress(60, "SD card ready", display.GREEN)
else:
    display.boot_progress(60, "No SD card", display.RED)
time.sleep_ms(400)

# Init I2C + sensors
display.boot_progress(65, "Scanning sensors...")
sensor = None
light_sensor = None
sht = None
pressure_sensor = None

try:
    i2c = machine.I2C(0, scl=machine.Pin(I2C_SCL_PIN),
                       sda=machine.Pin(I2C_SDA_PIN),
                       freq=I2C_FREQUENCY)
    devices = i2c.scan()
    print("[Main] I2C devices:", [hex(d) for d in devices])

    if 0x62 in devices:
        display.boot_progress(70, "Init CO2 sensor...")
        from scd4x import SCD4X
        sensor = SCD4X(i2c)
        sensor.stop_periodic_measurement()
        time.sleep(1)
        sensor.start_periodic_measurement()
        print("[Main] SCD4x OK")
        time.sleep(2)

    if 0x10 in devices:
        display.boot_progress(80, "Init light sensor...")
        from veml7700 import VEML7700
        light_sensor = VEML7700(i2c)
        print("[Main] VEML7700 OK")

    if 0x44 in devices:
        display.boot_progress(85, "Init temp sensor...")
        from sht4x import SHT4X
        sht = SHT4X(i2c)
        print("[Main] SHT4x OK")

    if 0x60 in devices:
        display.boot_progress(90, "Init pressure sensor...")
        from mpl3115a2 import MPL3115A2
        pressure_sensor = MPL3115A2(i2c)
        print("[Main] MPL3115A2 OK")

except Exception as e:
    print("[Main] Sensor error:", e)

display.boot_progress(95, "Audio init...")
try:
    display.boot_progress(100, "Ready!", display.GREEN)
    audio.boot_melody()
except Exception as e:
    print("[Main] Audio error:", e)
    display.boot_progress(100, "Ready!", display.GREEN)
    time.sleep_ms(800)
display.fill_screen(display.BLACK)

# Touch screen
touch_mod = None
if TOUCH_ENABLED:
    try:
        import touch
        touch_mod = touch
        print("[Main] Touch enabled")
    except Exception as e:
        print("[Main] Touch init error:", e)

# Modules lazy-loaded on first use to save boot RAM
graph_mod = None
wifi_config_ui_mod = None

# RGB LED - common anode (low = on)
led_r = machine.Pin(22, machine.Pin.OUT, value=1)
led_g = machine.Pin(16, machine.Pin.OUT, value=1)
led_b = machine.Pin(17, machine.Pin.OUT, value=1)

# Battery ADC on GPIO34
batt_adc = machine.ADC(machine.Pin(34))
batt_adc.atten(machine.ADC.ATTN_11DB)  # Full range 0-3.3V

def read_battery_pct():
    """Read battery percentage and voltage from ADC.
    Returns (pct, voltage). pct=-1 if no battery connected.
    No battery + USB only reads ~4.08V (charging IC no-load output).
    Real battery pulls voltage into 3.0-4.2V range.
    """
    raw = batt_adc.read()
    voltage = raw / 4095 * 3.6 * 2  # x2 for voltage divider
    # < 2.5V: nothing connected; > 4.15V: USB only, no battery
    if voltage < 2.5 or voltage > 4.15:
        return -1, voltage
    pct = int((voltage - 3.0) / (4.2 - 3.0) * 100)
    return max(0, min(100, pct)), voltage

def set_led(r, g, b):
    """Set RGB LED (1=on, 0=off). Inverted for common anode."""
    led_r.value(0 if r else 1)
    led_g.value(0 if g else 1)
    led_b.value(0 if b else 1)


def _is_dst(t):
    """US DST: 2nd Sunday in March 2am → 1st Sunday in November 2am.
    t is a localtime tuple using standard (non-DST) offset."""
    month = t[1]
    if month < 3 or month > 11:
        return False
    if 3 < month < 11:
        return True
    day = t[2]
    hour = t[3]
    # weekday: MicroPython localtime index 6, 0=Mon 6=Sun
    weekday = t[6]
    # Day of first Sunday in this month
    first_sun = 1 + (6 - (weekday - (day - 1)) % 7) % 7
    if month == 3:   # DST starts 2nd Sunday
        second_sun = first_sun + 7
        if day != second_sun:
            return day > second_sun
        return hour >= 2
    if month == 11:  # DST ends 1st Sunday
        if day != first_sun:
            return day < first_sun
        return hour < 2


def _tz():
    """Return current UTC offset in hours, accounting for DST."""
    if not DST_AUTO:
        return TIMEZONE_OFFSET
    t = time.localtime(time.time() + TIMEZONE_OFFSET * 3600)
    return TIMEZONE_OFFSET + (1 if _is_dst(t) else 0)


def get_time_str():
    """Get formatted time string with timezone offset"""
    t = time.localtime(time.time() + _tz() * 3600)
    h = t[3]
    ampm = "AM" if h < 12 else "PM"
    h12 = h % 12
    if h12 == 0:
        h12 = 12
    return "{:d}:{:02d} {}".format(h12, t[4], ampm)


def get_date_str():
    """Get formatted date string M-D-YY"""
    t = time.localtime(time.time() + _tz() * 3600)
    return "{}-{}-{}".format(t[1], t[2], t[0] % 100)


# --- Touch zones (match dashboard card grid) ---
# Card grid: 3x3, card_w=152, card_h=78, gap=5
_card_w = 152
_card_h = 78
_gap = 5
_row1_y = 28
_row2_y = _row1_y + _card_h + _gap
_row3_y = _row2_y + _card_h + _gap
_x0 = (display.W - (3 * _card_w + 2 * _gap)) // 2

TOUCH_ZONES = {
    'co2':      (_x0, _row1_y, _card_w, _card_h),
    'temp':     (_x0 + _card_w + _gap, _row1_y, _card_w, _card_h),
    'humid':    (_x0 + 2 * (_card_w + _gap), _row1_y, _card_w, _card_h),
    'light':    (_x0, _row2_y, _card_w, _card_h),
    'air':      (_x0 + _card_w + _gap, _row2_y, _card_w, _card_h),
    'pressure': (_x0 + 2 * (_card_w + _gap), _row2_y, _card_w, _card_h),
    'sd':       (_x0, _row3_y, _card_w, _card_h),
    'wifi':     (_x0 + _card_w + _gap, _row3_y, _card_w, _card_h),
    'time':     (_x0 + 2 * (_card_w + _gap), _row3_y, _card_w, _card_h),
}

# Add status bar touch zone only if touch is enabled
if TOUCH_ENABLED:
    TOUCH_ZONES['status_bar'] = (0, display.H - 18, display.W, 18)

# Zones that open a history graph (zone name → graph field)
# Note: 'temp' is handled separately above and intentionally excluded here
_GRAPH_ZONES = {
    'co2':      'co2',
    'humid':    'humidity',
    'light':    'lux',
    'pressure': 'pressure',
}

def _zone_hit(tx, ty):
    """Return which zone was tapped, or None."""
    for name, (zx, zy, zw, zh) in TOUCH_ZONES.items():
        if zx <= tx <= zx + zw and zy <= ty <= zy + zh:
            return name
    return None

touch_prev = False

# Alternate C/F each cycle
show_f = True

# Battery charging detection via sliding voltage window
import collections as _collections
_BATT_WINDOW = 30                        # ~2.5 min at 5s LOG_INTERVAL
_batt_samples = _collections.deque((), _BATT_WINDOW)
_charging = False


def _drain_touch():
    """Wait for T_IRQ to go high (finger lifted), up to 400 ms."""
    if touch_mod:
        deadline = time.ticks_add(time.ticks_ms(), 400)
        while time.ticks_diff(deadline, time.ticks_ms()) > 0:
            if touch_mod.T_IRQ.value() != 0:
                break
            time.sleep_ms(10)


def _show_graph(field):
    """
    Draw a full-screen history graph for `field`, then block until the user
    taps the screen (or 10 s on non-touch builds).  Clears screen before
    reading so the user sees a brief 'Reading SD...' message.
    """
    global graph_mod, sd_ok
    if graph_mod is None:
        try:
            import graph as _g
            graph_mod = _g
        except Exception as e:
            print("[Graph] Import error:", e)
            return
    # Ensure SD is mounted — remount if it failed at boot
    if not sdlog.is_mounted():
        display.fill_screen(display.BLACK)
        msg = 'Mounting SD card...'
        display.draw_text(msg, (display.W - display.text_px(msg, 1)) // 2, 150,
                          display.YELLOW, display.BLACK, 1)
        sd_ok = sdlog.init()
        if not sd_ok:
            display.fill_screen(display.BLACK)
            err = 'SD card not available'
            display.draw_text(err, (display.W - display.text_px(err, 1)) // 2, 150,
                              display.RED, display.BLACK, 1)
            time.sleep(2)
            return
    # Brief loading screen
    display.fill_screen(display.BLACK)
    ldg = 'Reading SD card...'
    display.draw_text(ldg,
                      (display.W - display.text_px(ldg, 1)) // 2, 150,
                      display.CYAN, display.BLACK, 1)
    # Render graph (clears screen and draws)
    gc.collect()
    try:
        graph_mod.draw(field, show_f)
    except Exception as e:
        print("[Graph] Draw error:", e)
        sdlog.errlog('[Graph] ' + str(e))
        err_str = str(e)[:28]
        display.fill_screen(display.BLACK)
        display.draw_text(err_str,
                          (display.W - display.text_px(err_str, 1)) // 2, 150,
                          display.RED, display.BLACK, 1)
        time.sleep(2)
        return
    # Wait for a tap (or 10 s timeout on non-touch hardware)
    if touch_mod:
        # Step 1: wait for the opening tap to clear so it can't immediately dismiss
        deadline = time.ticks_add(time.ticks_ms(), 300)
        while time.ticks_diff(deadline, time.ticks_ms()) > 0:
            if touch_mod.T_IRQ.value() != 0:
                break
            time.sleep_ms(20)
        # Step 2: wait for a fresh tap to dismiss
        touched = False
        while not touched:
            try:
                p = touch_mod.read()
            except:
                p = None
            if p is not None:
                # wait for finger lift (2 s timeout to avoid hang)
                deadline = time.ticks_add(time.ticks_ms(), 2000)
                while time.ticks_diff(deadline, time.ticks_ms()) > 0:
                    try:
                        r = touch_mod.read()
                    except:
                        r = None
                    if r is None:
                        break
                    time.sleep_ms(20)
                touched = True
            time.sleep_ms(50)
    else:
        time.sleep(10)
    # Clear graph before dashboard redraws
    display.fill_screen(display.BLACK)
    # Wait for T_IRQ to go high (finger fully lifted) before returning to dashboard.
    # Uses T_IRQ directly — no SPI reads, no risk of leaving the bus in a slow state.
    _drain_touch()
loop_count = 0
NTP_RESYNC_CYCLES = int(3600 / LOG_INTERVAL)  # resync every hour
WIFI_CHECK_CYCLES = int(60 / LOG_INTERVAL)    # check wifi every minute

# Main loop
print("[Main] Running...")
while True:
  try:
    # WiFi auto-reconnect
    if loop_count > 0 and loop_count % WIFI_CHECK_CYCLES == 0:
        if not wifi.is_connected():
            print("[Main] WiFi lost, reconnecting...")
            ip, wifi_ok = wifi.connect_multi(WIFI_NETWORKS)
            if wifi_ok:
                print("[Main] WiFi reconnected:", ip)

    # NTP resync periodically
    if wifi.is_connected() and loop_count > 0 and loop_count % NTP_RESYNC_CYCLES == 0:
        try:
            ntptime.settime()
            ntp_ok = True
            print("[Main] NTP resynced")
        except:
            pass

    co2 = 0
    temp_val = 0.0
    temp_c_log = 0.0
    hum = 0.0
    lux = 0
    pressure = 0.0
    status = wifi.get_ip() or "No WiFi"
    time_str = get_time_str() if ntp_ok else ""
    date_str = get_date_str() if ntp_ok else ""

    if sensor:
        try:
            if sensor.data_ready:
                co2 = sensor.CO2
                temp_c = sensor.temperature
                hum = sensor.relative_humidity
                temp_c_log = temp_c
                if show_f:
                    temp_val = temp_c * 9.0 / 5.0 + 32.0
                else:
                    temp_val = temp_c
        except Exception as e:
            print("[Main] SCD4x error:", e)

    # SHT4x as backup only if SCD4x didn't provide temp
    if sht and temp_c_log == 0.0:
        try:
            st, sh = sht.read()
            temp_c_log = st
            if show_f:
                temp_val = st * 9.0 / 5.0 + 32.0
            else:
                temp_val = st
            hum = sh
        except Exception as e:
            print("[Main] SHT4x error:", e)

    if light_sensor:
        try:
            lux = light_sensor.read_lux()
        except:
            try:
                lux = light_sensor.lux
            except Exception as e:
                print("[Main] Light error:", e)

    if pressure_sensor:
        try:
            pressure = pressure_sensor.pressure()
        except Exception as e:
            print("[Main] Pressure error:", e)

    unit = "F" if show_f else "C"
    print("[Data] CO2:{} T:{:.1f}{} H:{:.1f}% L:{}lux P:{:.0f}hPa {}".format(
        co2, temp_val, unit, hum, lux, pressure, time_str))
    batt_pct, batt_v = read_battery_pct()
    if batt_pct >= 0:
        _batt_samples.append(batt_v)
        if len(_batt_samples) == _BATT_WINDOW:
            _charging = (_batt_samples[-1] - _batt_samples[0]) > 0.01
    else:
        _charging = False
    charging = _charging
    display.fill_screen(display.BLACK)
    display.draw_dashboard(co2, temp_val, hum, lux=lux, pressure=pressure,
                           sd_free=sdlog.free_space(),
                           status=status, unit_label=unit,
                           time_str=time_str, date_str=date_str,
                           batt_pct=batt_pct, charging=charging)
    if sd_ok and time_str:
        lt = time.localtime(time.time() + TIMEZONE_OFFSET * 3600)
        if not sdlog.log(date_str + " " + time_str, co2, temp_c_log, hum, lux, pressure, lt):
            print("[Main] SD log failed, remounting...")
            sd_ok = sdlog.init()
    # LED: green=good, yellow=fair, red=poor CO2
    if co2 > 0 and co2 < CO2_WARN_PPM:
        set_led(0, 1, 0)
    elif co2 >= CO2_WARN_PPM and co2 < CO2_ALERT_PPM:
        set_led(1, 1, 0)
    else:
        set_led(1, 0, 0)
    # Audio alerts
    try:
        if co2 >= CO2_ALERT_PPM:
            audio.alert_tone()
        if hum >= HUMIDITY_ALERT_PCT:
            audio.beep(600, 200)
    except:
        pass
    # --- Touch input ---
    if touch_mod:
        touch_start = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), touch_start) < (LOG_INTERVAL * 1000):
            try:
                pos = touch_mod.read()
            except:
                pos = None

            if pos is not None and not touch_prev:
                zone = _zone_hit(pos[0], pos[1])
                if zone:
                    print("[Touch] {} at ({},{})".format(zone, pos[0], pos[1]))

                if zone == 'temp':
                    print("[Touch] TEMP graph")
                    touch_prev = True
                    _show_graph('temp_c')
                    gc.collect()
                    break  # exit touch loop → main loop redraws dashboard

                elif zone == 'wifi':
                    # Show WiFi network details (reconnect if not connected)
                    if not wifi.is_connected():
                        display.fill_screen(display.BLACK)
                        display.draw_card(
                            TOUCH_ZONES['wifi'][0], TOUCH_ZONES['wifi'][1],
                            _card_w, _card_h,
                            "WIFI", "...", "connecting", display.YELLOW)
                        ip, wifi_ok = wifi.connect_multi(WIFI_NETWORKS)
                    display.fill_screen(display.BLACK)
                    ifcfg = wifi.wlan.ifconfig() if wifi.is_connected() else None
                    ox = _x0
                    oy = _row3_y
                    ow = 3 * _card_w + 2 * _gap
                    oh = _card_h
                    display.fill_rect(ox, oy, ow, oh, display.DKBLUE)
                    display.round_rect(ox, oy, ow, oh, display.CYAN, 2)
                    if ifcfg:
                        display.draw_text("IP: " + ifcfg[0], ox + 8, oy + 6, display.GREEN, display.DKBLUE, 1)
                        display.draw_text("GW: " + ifcfg[2], ox + 8, oy + 26, display.WHITE, display.DKBLUE, 1)
                        display.draw_text("DNS: " + ifcfg[3], ox + 8, oy + 46, display.WHITE, display.DKBLUE, 1)
                        print("[Touch] WiFi IP:{} GW:{} DNS:{} Mask:{}".format(*ifcfg))
                    else:
                        display.draw_text("WiFi not connected", ox + 8, oy + 26, display.RED, display.DKBLUE, 1)
                        print("[Touch] WiFi not connected")

                elif zone == 'time':
                    # Show time details and NTP resync
                    synced = False
                    if wifi.is_connected():
                        try:
                            ntptime.settime()
                            ntp_ok = True
                            synced = True
                        except:
                            pass
                    display.fill_screen(display.BLACK)
                    ts = get_time_str() if ntp_ok else "--:--"
                    ds = get_date_str() if ntp_ok else "--"
                    utc_t = time.localtime()
                    utc_str = "{:02d}:{:02d} UTC".format(utc_t[3], utc_t[4])
                    ox = _x0
                    oy = _row3_y
                    ow = 3 * _card_w + 2 * _gap
                    oh = _card_h
                    display.fill_rect(ox, oy, ow, oh, display.DKBLUE)
                    display.round_rect(ox, oy, ow, oh, display.CYAN, 2)
                    display.draw_text("Time: " + ts, ox + 8, oy + 6, display.YELLOW, display.DKBLUE, 1)
                    display.draw_text("Date: " + ds, ox + 8, oy + 26, display.WHITE, display.DKBLUE, 1)
                    display.draw_text("UTC:  " + utc_str, ox + 8, oy + 46, display.LTGRAY, display.DKBLUE, 1)
                    ntp_str = "synced" if synced else "failed"
                    ntp_clr = display.GREEN if synced else display.RED
                    display.draw_text("NTP: " + ntp_str, ox + 240, oy + 6, ntp_clr, display.DKBLUE, 1)
                    tz_now = _tz()
                    dst_str = " DST" if tz_now != TIMEZONE_OFFSET else ""
                    display.draw_text("TZ: UTC{:+d}{}".format(tz_now, dst_str), ox + 240, oy + 26, display.LTGRAY, display.DKBLUE, 1)
                    uptime_s = time.ticks_ms() // 1000
                    up_h, up_m = divmod(uptime_s // 60, 60)
                    display.draw_text("Up: {}h {}m".format(up_h, up_m % 60), ox + 240, oy + 46, display.LTGRAY, display.DKBLUE, 1)
                    print("[Touch] Time:{} {} NTP:{}".format(ts, ds, ntp_str))

                elif zone == 'sd':
                    # Show SD card file listing
                    display.fill_screen(display.BLACK)
                    ox = _x0
                    oy = _row3_y
                    ow = 3 * _card_w + 2 * _gap
                    oh = _card_h
                    display.fill_rect(ox, oy, ow, oh, display.DKBLUE)
                    display.round_rect(ox, oy, ow, oh, display.CYAN, 2)
                    if sdlog.is_mounted():
                        try:
                            files = sorted(os.listdir('/sd'))
                            lx = ox + 8
                            ly = oy + 6
                            for fname in files[:4]:  # max 4 rows fit in card height
                                try:
                                    sz = os.stat('/sd/' + fname)[6]
                                    sz_str = '{:.1f}k'.format(sz / 1024) if sz >= 1024 else '{}b'.format(sz)
                                    line = fname + '  ' + sz_str
                                except:
                                    line = fname
                                display.draw_text(line, lx, ly, display.GREEN, display.DKBLUE, 1)
                                ly += 18
                            if not files:
                                display.draw_text('Empty', lx, oy + 26, display.LTGRAY, display.DKBLUE, 1)
                        except Exception as e:
                            display.draw_text('Read error', ox + 8, oy + 26, display.RED, display.DKBLUE, 1)
                            print("[Touch] SD listdir error:", e)
                    else:
                        display.draw_text('Not mounted', ox + 8, oy + 26, display.RED, display.DKBLUE, 1)
                    print("[Touch] SD file list")

                elif zone in _GRAPH_ZONES:
                    print("[Touch] {} graph".format(zone.upper()))
                    touch_prev = True
                    _show_graph(_GRAPH_ZONES[zone])
                    gc.collect()
                    break

                elif zone == 'status_bar':
                    # Enter WiFi config mode
                    print("[Touch] Status bar - opening WiFi config")
                    if wifi_config_ui_mod is None:
                        import wifi_config_ui as _wcui
                        wifi_config_ui_mod = _wcui
                    modified = wifi_config_ui_mod.show()
                    if modified:
                        # Rebuild network list from file + original config (avoids unbounded growth)
                        _file_nets = wifi_config_store.load_networks()
                        WIFI_NETWORKS = (_file_nets + _BASE_WIFI_NETWORKS) if _file_nets else list(_BASE_WIFI_NETWORKS)
                        ip, wifi_ok = wifi.connect_multi(WIFI_NETWORKS)
                        if wifi_ok:
                            print("[Main] WiFi reconnected:", ip)
                    # Redraw dashboard
                    display.fill_screen(display.BLACK)
                    gc.collect()
                    break  # Exit touch loop to refresh dashboard

                touch_prev = True
            elif pos is None:
                touch_prev = False

            time.sleep_ms(50)
    else:
        time.sleep(LOG_INTERVAL)

    show_f = not show_f
    loop_count += 1
    gc.collect()
  except Exception as e:
    print("[Main] Loop error:", e)
    sdlog.errlog('[Main] ' + str(e))

