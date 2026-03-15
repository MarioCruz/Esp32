"""
Graph viewer for EnvMonitor - reads SD card CSV logs and draws line graphs.
480x320 landscape display (ST7796S).

Usage:
    import graph
    graph.draw('co2')            # draw CO2 history full-screen
    graph.draw('temp_c', True)   # draw temp in Fahrenheit
    vals = graph.read_data('humidity')

Supported fields: 'co2', 'temp_c', 'humidity', 'lux', 'pressure'
Returns True on success. Caller should wait for a touch then redraw dashboard.
"""
import os
import display

# field -> (csv_column_index, short_label, unit, color)
_FIELDS = {
    'co2':      (1, 'CO2',   'ppm', display.CYAN),
    'temp_c':   (2, 'TEMP',  '',    display.ORANGE),  # unit set at draw time
    'humidity': (3, 'HUMID', '%',   display.GREEN),
    'lux':      (4, 'LIGHT', 'lux', display.YELLOW),
    'pressure': (5, 'PRESS', 'hPa', display.WHITE),
}

# Layout constants
_ML = 8   # left margin
_MR = 8   # right margin
_MT = 52  # top margin (title 34px + stats 18px)
_MB = 20  # bottom margin (x-axis labels)


def read_data(field, max_pts=200):
    """
    Read last max_pts values for the given field from all SD card CSV logs.
    Files are read in chronological order (oldest → newest by filename YYMMDD).
    Returns (values, timestamps) tuple, where both lists are the same length.
    values is a list of floats; timestamps is a list of raw timestamp strings.
    Returns ([], []) if SD unavailable or field unknown.
    """
    cfg = _FIELDS.get(field)
    if not cfg:
        return [], []
    col = cfg[0]
    try:
        files = sorted([f for f in os.listdir('/sd')
                        if f.startswith('envlog_') and f.endswith('.csv')],
                       reverse=True)  # newest first so we can stop early
    except Exception:
        return [], []
    vals = []
    timestamps = []
    for fname in files:
        if len(vals) >= max_pts:
            break
        chunk_v = []
        chunk_t = []
        try:
            with open('/sd/' + fname) as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith('timestamp'):
                        continue
                    parts = line.split(',')
                    if len(parts) > col:
                        try:
                            chunk_v.append(float(parts[col]))
                            chunk_t.append(parts[0])
                        except Exception:
                            pass
        except Exception:
            continue
        # Prepend this (older) file's rows before what we already have
        vals = chunk_v + vals
        timestamps = chunk_t + timestamps
    if len(vals) > max_pts:
        return vals[-max_pts:], timestamps[-max_pts:]
    return vals, timestamps


def _ts_label(ts, show_date=False):
    """
    Format a raw CSV timestamp into a compact label.
    "3-15-26 3:37 PM"  →  "3:37p"  (or "3/15 3:37p" if show_date)
    """
    try:
        parts = ts.split(' ')          # ["3-15-26", "3:37", "PM"]
        t = parts[1] + parts[2][0].lower()   # "3:37p"
        if show_date:
            dp = parts[0].split('-')   # ["3", "15", "26"]
            return dp[0] + '/' + dp[1] + ' ' + t   # "3/15 3:37p"
        return t
    except:
        return ''


def _fmt(v, is_int):
    """Format a value for display labels."""
    return str(int(v)) if is_int else '{:.1f}'.format(v)


def _line(x0, y0, x1, y1, color):
    """Draw a line segment using Bresenham's algorithm with 2x2 pixel dots."""
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    while True:
        display.fill_rect(x0, y0, 2, 2, color)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x0 += sx
        if e2 < dx:
            err += dx
            y0 += sy


def draw(field, show_f=False):
    """
    Draw a full-screen history graph for the given field.

    field:  'co2' | 'temp_c' | 'humidity' | 'lux' | 'pressure'
    show_f: if True and field is 'temp_c', display in Fahrenheit

    Returns True on success, False if field is unknown.
    Caller should wait for user touch then redraw the dashboard.
    """
    cfg = _FIELDS.get(field)
    if not cfg:
        return False
    _, label, unit, color = cfg

    vals, timestamps = read_data(field)

    # Temperature unit conversion
    if field == 'temp_c':
        unit = 'F' if show_f else 'C'
        if show_f:
            vals = [v * 9.0 / 5.0 + 32.0 for v in vals]

    is_int = field in ('co2', 'lux')
    W = display.W   # 480
    H = display.H   # 320
    px = _ML
    py = _MT
    pw = W - _ML - _MR   # plot width  (464)
    ph = H - _MT - _MB   # plot height (248)

    # Clear screen
    display.fill_screen(display.BLACK)

    # --- Title bar ---
    display.fill_rect(0, 0, W, 34, display.DKBLUE)
    ttl = label + ' HISTORY'
    display.draw_text(ttl, 6, 9, display.CYAN, display.DKBLUE, 1)
    n = len(vals)
    if n:
        pts_str = str(n) + ' pts'
        display.draw_text(pts_str,
                          6 + display.text_px(ttl, 1) + 6, 9,
                          display.LTGRAY, display.DKBLUE, 1)
    exit_str = 'tap to exit'
    display.draw_text(exit_str,
                      W - display.text_px(exit_str, 1) - 6, 9,
                      display.GRAY, display.DKBLUE, 1)

    # No data case
    if not vals:
        msg = 'NO DATA'
        display.draw_text(msg,
                          (W - display.text_px(msg, 2)) // 2, 120,
                          display.WHITE, display.BLACK, 2)
        sub = 'No SD logs found'
        display.draw_text(sub,
                          (W - display.text_px(sub, 1)) // 2, 168,
                          display.GRAY, display.BLACK, 1)
        return True

    vmin = min(vals)
    vmax = max(vals)
    if vmin == vmax:
        vmin -= 1
        vmax += 1
    vr = vmax - vmin
    cur = vals[-1]

    # --- Stats bar (below title) ---
    # Left-aligned so long values (e.g. pressure) truncate on the right,
    # always showing min and max which matter most.
    stats = ('min:' + _fmt(vmin, is_int) +
             ' max:' + _fmt(vmax, is_int) +
             ' now:' + _fmt(cur, is_int) +
             ' ' + unit)
    sx = max(8, (W - display.text_px(stats, 1)) // 2)
    display.draw_text(stats, sx, 36, display.WHITE, display.BLACK, 1)

    # --- Horizontal grid lines at 25 / 50 / 75 percent ---
    for frac in (0.25, 0.5, 0.75):
        gy = py + int(ph * (1.0 - frac))
        display.hline(px, gy, pw, display.DKGRAY)
        # Y-axis value label inside plot (left side)
        gv = vmin + vr * frac
        glbl = _fmt(gv, is_int)
        display.draw_text(glbl, px + 4, gy - 14, display.DKGRAY, display.BLACK, 1)

    # --- Axes ---
    display.vline(px, py, ph + 1, display.GRAY)
    display.hline(px, py + ph, pw, display.GRAY)

    # Define pixel mapping here so both x-axis labels and plot can use it
    def _to_pix(i, v):
        xp = px + (int(pw * i / (n - 1)) if n > 1 else pw // 2)
        yp = py + ph - int(ph * (v - vmin) / vr)
        return xp, max(py, min(py + ph - 2, yp))

    # --- X-axis time labels (first / middle / last data point) ---
    ty = py + ph + 3
    if timestamps:
        # Show date on first label only if data spans multiple days
        first_date = timestamps[0].split(' ')[0] if timestamps else ''
        last_date  = timestamps[-1].split(' ')[0] if timestamps else ''
        multi_day  = first_date != last_date

        # First label — left-aligned at first data point
        lbl0 = _ts_label(timestamps[0], show_date=multi_day)
        display.draw_text(lbl0, px + 2, ty, display.GRAY, display.BLACK, 1)

        # Middle label — centered at midpoint
        mid = n // 2
        lbl1 = _ts_label(timestamps[mid])
        lbl1_w = display.text_px(lbl1, 1)
        mid_x, _ = _to_pix(mid, vals[mid])
        display.draw_text(lbl1, mid_x - lbl1_w // 2, ty,
                          display.GRAY, display.BLACK, 1)

        # Last label — right-aligned at last data point
        lbl2 = _ts_label(timestamps[-1])
        lbl2_w = display.text_px(lbl2, 1)
        display.draw_text(lbl2, px + pw - lbl2_w - 2, ty,
                          display.GRAY, display.BLACK, 1)

    # --- Plot data line ---
    if n == 1:
        xp, yp = _to_pix(0, vals[0])
        display.fill_rect(xp - 2, yp - 2, 5, 5, color)
    else:
        x0, y0 = _to_pix(0, vals[0])
        for i in range(1, n):
            x1, y1 = _to_pix(i, vals[i])
            _line(x0, y0, x1, y1, color)
            x0, y0 = x1, y1

    return True
