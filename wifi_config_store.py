"""
WiFi Configuration Storage Module
Handles persistent storage of WiFi network credentials in JSON format
"""
import json

CONFIG_FILE = "/wifi_networks.json"


def load_networks():
    """
    Load networks from wifi_networks.json.
    Returns list of (ssid, password) tuples.
    Returns empty list if file doesn't exist or is corrupted.
    """
    try:
        with open(CONFIG_FILE, 'r') as f:
            data = json.load(f)
        
        # Validate JSON structure
        if not isinstance(data, list):
            print("[WiFiConfig] Invalid JSON: not a list")
            return []
        
        networks = []
        for item in data:
            if not isinstance(item, dict):
                print("[WiFiConfig] Invalid JSON: item not a dict")
                continue
            if 'ssid' not in item or 'password' not in item:
                print("[WiFiConfig] Invalid JSON: missing keys")
                continue
            if not isinstance(item['ssid'], str) or not isinstance(item['password'], str):
                print("[WiFiConfig] Invalid JSON: wrong types")
                continue
            networks.append((item['ssid'], item['password']))
        
        print("[WiFiConfig] Loaded {} networks".format(len(networks)))
        return networks
    
    except OSError:
        # File doesn't exist - not an error
        print("[WiFiConfig] No config file, starting with empty list")
        return []
    except ValueError as e:
        # JSON parse error
        print("[WiFiConfig] Corrupted JSON:", e)
        return []
    except Exception as e:
        print("[WiFiConfig] Load error:", e)
        return []


def save_networks(networks):
    """
    Save networks to wifi_networks.json.
    Args:
        networks: list of (ssid, password) tuples
    Returns:
        True if successful, False on error
    """
    try:
        # Convert to JSON structure
        data = []
        for ssid, password in networks:
            data.append({"ssid": ssid, "password": password})
        
        # Write to file
        with open(CONFIG_FILE, 'w') as f:
            json.dump(data, f)
        
        print("[WiFiConfig] Saved {} networks".format(len(networks)))
        return True
    
    except OSError as e:
        print("[WiFiConfig] Storage error:", e)
        return False
    except Exception as e:
        print("[WiFiConfig] Save error:", e)
        return False
