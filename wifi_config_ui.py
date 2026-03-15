"""
WiFi Configuration UI for ESP32 EnvMonitor
Touchscreen interface for managing WiFi networks
"""
import display
import wifi
import wifi_config_store
from keyboard import Keyboard
import time
import gc


# UI States
STATE_NETWORK_LIST = 0
STATE_INPUT_SSID = 1
STATE_INPUT_PASS = 2
STATE_CONNECTING = 3
STATE_SUCCESS = 4
STATE_ERROR = 5


def show():
    """
    Display WiFi configuration UI and handle user interaction.
    Blocks until user exits back to main dashboard.
    Returns True if networks were modified, False otherwise.
    """
    gc.collect()
    
    networks = wifi_config_store.load_networks()
    modified = False
    scanned_networks = []
    show_scan_list = False
    
    # Import touch module
    import touch
    
    while True:
        if show_scan_list:
            # Show scanned networks
            _draw_scan_list(scanned_networks)
            _draw_back_button()
            
            touch_prev = False
            while True:
                try:
                    pos = touch.read()
                except:
                    pos = None
                
                if pos is not None and not touch_prev:
                    x, y = pos
                    
                    # Check Back button
                    if 360 <= x <= 440 and 3 <= y <= 23:
                        show_scan_list = False
                        break
                    
                    # Check network selection (up to 5 networks)
                    if 20 <= x <= 460 and 40 <= y <= 230:
                        idx = (y - 40) // 38
                        if idx < len(scanned_networks) and idx < 5:
                            ssid = scanned_networks[idx][0]
                            # Add this network
                            result = _handle_add_scanned_network(ssid, networks)
                            if result:
                                modified = True
                            show_scan_list = False
                            break
                    
                    touch_prev = True
                elif pos is None:
                    touch_prev = False
                
                time.sleep_ms(50)
        
        else:
            # Show configured networks
            _draw_network_list(networks)
            _draw_add_button()
            _draw_scan_button()
            _draw_back_button()
            
            touch_prev = False
            while True:
                try:
                    pos = touch.read()
                except:
                    pos = None
                
                if pos is not None and not touch_prev:
                    x, y = pos
                    
                    # Check Back button (top-right)
                    if 360 <= x <= 440 and 3 <= y <= 23:
                        gc.collect()
                        return modified
                    
                    # Check Add Network button (bottom left)
                    if 20 <= x <= 180 and 250 <= y <= 295:
                        result = _handle_add_network(networks)
                        if result:
                            modified = True
                        break
                    
                    # Check Scan button (bottom right)
                    if 200 <= x <= 360 and 250 <= y <= 295:
                        _show_status("Scanning WiFi...", display.CYAN, 0)
                        scanned_networks = wifi.scan()
                        if scanned_networks:
                            show_scan_list = True
                        else:
                            _show_status("No networks found", display.RED, 2000)
                        break
                    
                    touch_prev = True
                elif pos is None:
                    touch_prev = False
                
                time.sleep_ms(50)


def _draw_network_list(networks):
    """Draw list of configured networks"""
    display.fill_screen(display.BLACK)
    
    # Title bar
    display.fill_rect(0, 0, display.W, 26, display.DKBLUE)
    display.draw_text("WiFi Networks", 8, 5, display.CYAN, display.DKBLUE, 1)
    
    # Network items
    y = 40
    if not networks:
        msg = "No networks configured"
        mx = (display.W - display.text_px(msg, 1)) // 2
        display.draw_text(msg, mx, 120, display.LTGRAY, display.BLACK, 1)
    else:
        for ssid, password in networks[:5]:  # Show max 5
            # Network item box
            display.fill_rect(20, y, 440, 36, display.CARD_BG)
            display.round_rect(20, y, 440, 36, display.CARD_BRD, 2)
            
            # SSID text
            ssid_display = ssid if len(ssid) <= 25 else ssid[:22] + "..."
            display.draw_text(ssid_display, 28, y + 10, display.WHITE, display.CARD_BG, 1)
            
            y += 42


def _draw_add_button():
    """Draw 'Add Network' button at bottom left"""
    x, y, w, h = 20, 250, 160, 45
    display.fill_rect(x, y, w, h, display.GREEN)
    display.round_rect(x, y, w, h, display.WHITE, 2)
    
    label = "Manual"
    lx = x + (w - display.text_px(label, 1)) // 2
    ly = y + (h - 16) // 2
    display.draw_text(label, lx, ly, display.BLACK, display.GREEN, 1)


def _draw_scan_button():
    """Draw 'Scan Networks' button at bottom right"""
    x, y, w, h = 200, 250, 160, 45
    display.fill_rect(x, y, w, h, display.CYAN)
    display.round_rect(x, y, w, h, display.WHITE, 2)
    
    label = "Scan"
    lx = x + (w - display.text_px(label, 1)) // 2
    ly = y + (h - 16) // 2
    display.draw_text(label, lx, ly, display.BLACK, display.CYAN, 1)


def _draw_back_button():
    """Draw 'Back' button at top-right"""
    x, y, w, h = 360, 3, 80, 20
    display.fill_rect(x, y, w, h, display.CARD_BG)
    display.round_rect(x, y, w, h, display.CYAN, 2)
    label = "Back"
    lx = x + (w - display.text_px(label, 1)) // 2
    ly = y + (h - 16) // 2
    display.draw_text(label, lx, ly, display.CYAN, display.CARD_BG, 1)


def _draw_scan_list(scanned_networks):
    """Draw list of scanned WiFi networks"""
    display.fill_screen(display.BLACK)
    
    # Title bar
    display.fill_rect(0, 0, display.W, 26, display.DKBLUE)
    display.draw_text("Available Networks", 8, 5, display.CYAN, display.DKBLUE, 1)
    
    # Network items
    y = 40
    if not scanned_networks:
        msg = "No networks found"
        mx = (display.W - display.text_px(msg, 1)) // 2
        display.draw_text(msg, mx, 120, display.LTGRAY, display.BLACK, 1)
    else:
        for ssid, rssi, security in scanned_networks[:5]:  # Show max 5
            # Network item box
            display.fill_rect(20, y, 440, 36, display.CARD_BG)
            display.round_rect(20, y, 440, 36, display.CARD_BRD, 2)
            
            # SSID text
            ssid_display = ssid if len(ssid) <= 20 else ssid[:17] + "..."
            display.draw_text(ssid_display, 28, y + 10, display.WHITE, display.CARD_BG, 1)
            
            # Signal strength indicator
            bars = 4 if rssi > -60 else (3 if rssi > -70 else (2 if rssi > -80 else 1))
            signal_color = display.GREEN if bars >= 3 else (display.YELLOW if bars == 2 else display.RED)
            for i in range(bars):
                display.fill_rect(400 + i * 8, y + 20 - i * 4, 6, 12 + i * 4, signal_color)
            
            # Security indicator
            if security != "Open":
                display.draw_text("*", 380, y + 10, display.YELLOW, display.CARD_BG, 1)
            
            y += 38


def _handle_add_scanned_network(ssid, networks):
    """
    Handle adding a scanned network.
    Prompts for password and adds to network list.
    Returns True if network added, False otherwise.
    """
    # Check for duplicate
    for existing_ssid, _ in networks:
        if existing_ssid == ssid:
            _show_status("Network already configured", display.ORANGE, 2000)
            return False
    
    # Get password
    kb = Keyboard()
    password, confirmed = kb.show(prompt="Password for " + ssid, initial_text="")
    if not confirmed:
        return False
    
    # Validate password
    password = password.strip()
    if password and len(password) < 8:
        _show_status("Password must be 8+ chars or empty", display.RED, 2000)
        return False
    
    # Test connection
    _show_status("Connecting to " + ssid + "...", display.YELLOW, 0)
    
    ip, success = wifi.connect(ssid, password, timeout=15)
    
    if success:
        # Add to network list
        networks.append((ssid, password))
        
        # Save to storage
        if wifi_config_store.save_networks(networks):
            _show_status("Connected! IP: " + ip, display.GREEN, 2000)
            return True
        else:
            _show_status("Saved but storage error", display.ORANGE, 2000)
            return True
    else:
        # Connection failed but still save
        networks.append((ssid, password))
        wifi_config_store.save_networks(networks)
        _show_status("Connection failed: " + ip, display.RED, 2000)
        return True


def _handle_add_network(networks):
    """
    Handle add network workflow:
    1. Get SSID via keyboard
    2. Get password via keyboard
    3. Validate inputs
    4. Test connection
    5. Save to config if successful
    Returns True if network added, False otherwise
    """
    kb = Keyboard()
    
    # Get SSID
    ssid, confirmed = kb.show(prompt="Enter WiFi SSID", initial_text="")
    if not confirmed:
        return False
    
    # Validate SSID
    ssid = ssid.strip()
    if not ssid:
        _show_status("SSID cannot be empty", display.RED, 2000)
        return False
    
    # Check for duplicate
    for existing_ssid, _ in networks:
        if existing_ssid == ssid:
            _show_status("Network already configured", display.ORANGE, 2000)
            return False
    
    # Get password
    password, confirmed = kb.show(prompt="Enter Password (8+ chars)", initial_text="")
    if not confirmed:
        return False
    
    # Validate password
    password = password.strip()
    if password and len(password) < 8:
        _show_status("Password must be 8+ chars or empty", display.RED, 2000)
        return False
    
    # Test connection
    _show_status("Connecting to " + ssid + "...", display.YELLOW, 0)
    
    ip, success = wifi.connect(ssid, password, timeout=15)
    
    if success:
        # Add to network list
        networks.append((ssid, password))
        
        # Save to storage
        if wifi_config_store.save_networks(networks):
            _show_status("Connected! IP: " + ip, display.GREEN, 2000)
            return True
        else:
            _show_status("Saved but storage error", display.ORANGE, 2000)
            return True
    else:
        # Connection failed but still save
        networks.append((ssid, password))
        wifi_config_store.save_networks(networks)
        _show_status("Connection failed: " + ip, display.RED, 2000)
        return True


def _show_status(message, color, duration_ms):
    """Display temporary status message"""
    display.fill_screen(display.BLACK)
    
    # Center message
    lines = []
    words = message.split()
    line = ""
    for word in words:
        test_line = line + " " + word if line else word
        if display.text_px(test_line, 1) > display.W - 40:
            lines.append(line)
            line = word
        else:
            line = test_line
    if line:
        lines.append(line)
    
    y = (display.H - len(lines) * 20) // 2
    for line in lines:
        x = (display.W - display.text_px(line, 1)) // 2
        display.draw_text(line, x, y, color, display.BLACK, 1)
        y += 20
    
    if duration_ms > 0:
        time.sleep_ms(duration_ms)
