"""SD Card CSV Logger for EnvMonitor"""
import machine
import os
import time

_sd = None
_mounted = False
_LOG_FILE = "/sd/envlog.csv"
_LOG_DIR = "/sd"


def init():
    """Mount SD card. Returns True if successful. Retries up to 3 times."""
    global _sd, _mounted
    import sdcard

    # Unmount cleanly if previously mounted
    try:
        os.umount("/sd")
    except:
        pass
    _sd = None
    _mounted = False

    # Create hardware objects once — reused across retry attempts
    cs = machine.Pin(5, machine.Pin.OUT, value=1)
    spi2 = machine.SPI(2, baudrate=1000000,
                       sck=machine.Pin(18),
                       mosi=machine.Pin(23),
                       miso=machine.Pin(19))

    for attempt in range(3):
        try:
            time.sleep_ms(200 + attempt * 300)  # 200ms, 500ms, 800ms
            _sd = sdcard.SDCard(spi2, cs)
            os.mount(_sd, "/sd")
            _mounted = True
            print("[SD] Mounted OK (attempt {})".format(attempt + 1))
            return True
        except Exception as e:
            print("[SD] Attempt {} error: {}".format(attempt + 1, e))
            _sd = None
            try:
                os.umount("/sd")
            except:
                pass

    print("[SD] Failed after 3 attempts")
    return False


def _log_filename(t):
    """Get log filename for given localtime tuple: envlog_YYMMDD.csv"""
    return "{}/envlog_{:02d}{:02d}{:02d}.csv".format(
        _LOG_DIR, t[0] % 100, t[1], t[2])


def log(timestamp, co2, temp_c, humidity, lux, pressure, localtime=None):
    """Append one row to CSV, rotating file daily"""
    if not _mounted:
        return False
    try:
        fname = _log_filename(localtime) if localtime else _LOG_FILE
        try:
            is_new = os.stat(fname)[6] == 0
        except OSError:
            is_new = True
        with open(fname, "a") as f:
            if is_new:
                f.write("timestamp,co2,temp_c,humidity,lux,pressure_hpa\n")
            f.write("{},{},{:.1f},{:.1f},{},{:.0f}\n".format(
                timestamp, co2, temp_c, humidity, int(lux), pressure))
        return True
    except Exception as e:
        print("[SD] Write error:", e)
        return False


def is_mounted():
    return _mounted


def free_space():
    """Return SD usage as percentage string"""
    if not _mounted:
        return "--"
    try:
        stat = os.statvfs("/sd")
        total = stat[0] * stat[2]
        free = stat[0] * stat[3]
        used_pct = int(100 * (total - free) / total) if total > 0 else 0
        return "{}%".format(used_pct)
    except:
        return "?"
