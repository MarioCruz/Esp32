"""WiFi connection manager for ESP32"""
import network
import time

wlan = network.WLAN(network.STA_IF)


def scan():
    """Scan for available WiFi networks. Returns list of (ssid, rssi, security) tuples."""
    wlan.active(True)
    print("Scanning for WiFi networks...")
    networks = wlan.scan()
    
    # Convert to list of (ssid, rssi, security) tuples
    result = []
    seen_ssids = set()
    
    for net in networks:
        ssid = net[0].decode('utf-8') if isinstance(net[0], bytes) else net[0]
        rssi = net[3]
        authmode = net[4]
        
        # Skip duplicates and empty SSIDs
        if ssid and ssid not in seen_ssids:
            seen_ssids.add(ssid)
            # authmode: 0=open, 1=WEP, 2=WPA-PSK, 3=WPA2-PSK, 4=WPA/WPA2-PSK
            security = "Open" if authmode == 0 else "Secure"
            result.append((ssid, rssi, security))
    
    # Sort by signal strength (strongest first)
    result.sort(key=lambda x: x[1], reverse=True)
    print("Found {} networks".format(len(result)))
    return result


def connect(ssid, password, timeout=20):
    """Connect to WiFi. Returns (ip_address, True) or (error_msg, False)"""
    wlan.active(True)

    if wlan.isconnected():
        return wlan.ifconfig()[0], True

    print("Connecting to WiFi:", ssid)
    wlan.connect(ssid, password)

    start = time.time()
    while not wlan.isconnected():
        if time.time() - start > timeout:
            print("WiFi timeout, status:", wlan.status())
            wlan.disconnect()
            return "Timeout", False
        time.sleep(0.5)

    ip = wlan.ifconfig()[0]
    print("Connected:", ip)
    return ip, True


def connect_multi(networks, timeout=15):
    """Try multiple networks in order. Returns (ip, True) or (error, False)"""
    wlan.active(True)
    if wlan.isconnected():
        return wlan.ifconfig()[0], True
    for ssid, pw in networks:
        print("Trying WiFi:", ssid)
        ip, ok = connect(ssid, pw, timeout)
        if ok:
            return ip, True
    return "No network", False


def is_connected():
    return wlan.active() and wlan.isconnected()


def get_ip():
    if wlan.isconnected():
        return wlan.ifconfig()[0]
    return None


def disconnect():
    wlan.disconnect()
    wlan.active(False)
