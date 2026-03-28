"""
On-Screen Keyboard for ESP32 EnvMonitor
Simple QWERTY layout optimized for 480x320 touchscreen
"""
import display
import time


class Keyboard:
    def __init__(self):
        """Initialize keyboard state"""
        self.input_buffer = ""
        self.shift_active = False
        
        # Simple 4-row layout
        self.keys = [
            # Row 0: Numbers
            ['1', '2', '3', '4', '5', '6', '7', '8', '9', '0'],
            # Row 1: QWERTYUIOP
            ['q', 'w', 'e', 'r', 't', 'y', 'u', 'i', 'o', 'p'],
            # Row 2: ASDFGHJKL
            ['a', 's', 'd', 'f', 'g', 'h', 'j', 'k', 'l'],
            # Row 3: ZXCVBNM + special
            ['z', 'x', 'c', 'v', 'b', 'n', 'm', '.', '-', '@'],
        ]
        
        # Fixed key size
        self.key_size = 38
        self.key_gap = 2
        
        # Keyboard position
        self.kb_y = 80
        
        # Input field
        self.input_y = 50
        self.input_h = 24
        
        # Prompt
        self.prompt_y = 25
    
    def show(self, prompt="", initial_text=""):
        """Display keyboard and collect input"""
        self.input_buffer = initial_text
        self.shift_active = False
        
        display.fill_screen(display.BLACK)
        self._draw_prompt(prompt)
        self._draw_input_field()
        self._draw_keyboard()
        self._draw_controls()
        
        try:
            import touch
        except ImportError:
            # Touch not available
            _show_status("Touch not available", display.RED, 2000)
            return ("", False)
        
        touch_prev = False
        
        while True:
            try:
                pos = touch.read()
            except:
                pos = None
            
            if pos is not None and not touch_prev:
                x, y = pos
                result = self._handle_touch(x, y)
                if result is not None:
                    return result
                touch_prev = True
            elif pos is None:
                touch_prev = False
            
            time.sleep_ms(20)
    
    def _draw_prompt(self, prompt):
        """Draw prompt text"""
        if prompt:
            px = 10
            display.draw_text(prompt, px, self.prompt_y, display.CYAN, display.BLACK, 1)
    
    def _draw_input_field(self):
        """Draw input field"""
        display.fill_rect(5, self.input_y, 470, self.input_h, display.DKGRAY)
        display.round_rect(5, self.input_y, 470, self.input_h, display.CYAN, 2)
        
        if self.input_buffer:
            text_w = display.text_px(self.input_buffer, 1)
            if text_w > 450:
                offset = text_w - 450
                display.draw_text(self.input_buffer, 12 - offset, self.input_y + 6, 
                                display.WHITE, display.DKGRAY, 1)
            else:
                display.draw_text(self.input_buffer, 12, self.input_y + 6, 
                                display.WHITE, display.DKGRAY, 1)
    
    def _draw_keyboard(self):
        """Draw all keys"""
        y = self.kb_y
        
        for row in self.keys:
            # Calculate row width and center it
            row_w = len(row) * self.key_size + (len(row) - 1) * self.key_gap
            x = (display.W - row_w) // 2
            
            for key in row:
                self._draw_key(key, x, y)
                x += self.key_size + self.key_gap
            
            y += self.key_size + self.key_gap
    
    def _draw_key(self, key, x, y, highlight=False):
        """Draw a single key"""
        bg = display.YELLOW if highlight else display.CARD_BG
        display.fill_rect(x, y, self.key_size, self.key_size, bg)
        display.round_rect(x, y, self.key_size, self.key_size, display.CARD_BRD, 1)
        
        # Show uppercase if shift active
        label = key.upper() if self.shift_active and key.isalpha() else key
        lw = display.text_px(label, 1)
        lx = x + (self.key_size - lw) // 2
        ly = y + (self.key_size - 16) // 2
        
        fg = display.BLACK if highlight else display.WHITE
        display.draw_text(label, lx, ly, fg, bg, 1)
    
    def _draw_controls(self):
        """Draw control buttons at bottom"""
        y = self.kb_y + 4 * (self.key_size + self.key_gap)
        
        # Backspace
        self._draw_button('<', 20, y, 70, 32, display.ORANGE)
        # Space
        self._draw_button('Space', 100, y, 120, 32, display.CARD_BG)
        # Shift - show "CAP" when off, green background when on
        if self.shift_active:
            self._draw_button('CAP', 230, y, 50, 32, display.GREEN)
        else:
            self._draw_button('CAP', 230, y, 50, 32, display.CARD_BG)
        # OK
        self._draw_button('OK', 290, y, 50, 32, display.GREEN)
        # Cancel
        self._draw_button('X', 350, y, 50, 32, display.RED)
    
    def _draw_button(self, label, x, y, w, h, color):
        """Draw a control button"""
        display.fill_rect(x, y, w, h, color)
        display.round_rect(x, y, w, h, display.WHITE, 2)
        lw = display.text_px(label, 1)
        lx = x + (w - lw) // 2
        ly = y + (h - 16) // 2
        display.draw_text(label, lx, ly, display.WHITE, color, 1)
    
    def _handle_touch(self, x, y):
        """Handle touch input"""
        # Check control buttons first
        ctrl_y = self.kb_y + 4 * (self.key_size + self.key_gap)
        
        if ctrl_y <= y <= ctrl_y + 32:
            # Backspace
            if 20 <= x <= 90:
                if self.input_buffer:
                    self.input_buffer = self.input_buffer[:-1]
                    self._draw_input_field()
                return None
            # Space
            elif 100 <= x <= 220:
                if len(self.input_buffer) < 80:
                    self.input_buffer += ' '
                    self._draw_input_field()
                return None
            # Shift
            elif 230 <= x <= 280:
                self.shift_active = not self.shift_active
                self._draw_keyboard()
                self._draw_controls()
                return None
            # OK
            elif 290 <= x <= 340:
                return (self.input_buffer, True)
            # Cancel
            elif 350 <= x <= 400:
                return (self.input_buffer, False)
        
        # Check keyboard keys
        if self.kb_y <= y < self.kb_y + 4 * (self.key_size + self.key_gap):
            row_idx = (y - self.kb_y) // (self.key_size + self.key_gap)
            if row_idx < len(self.keys):
                row = self.keys[row_idx]
                row_w = len(row) * self.key_size + (len(row) - 1) * self.key_gap
                row_x = (display.W - row_w) // 2
                
                if row_x <= x < row_x + row_w:
                    key_idx = (x - row_x) // (self.key_size + self.key_gap)
                    if key_idx < len(row):
                        key_x = row_x + key_idx * (self.key_size + self.key_gap)
                        if x < key_x + self.key_size:
                            key = row[key_idx]
                            # Update buffer immediately so input feels instant
                            if len(self.input_buffer) < 80:
                                char = key.upper() if self.shift_active and key.isalpha() else key
                                self.input_buffer += char
                                self._draw_input_field()
                            # Brief key flash as visual confirmation
                            key_row_y = self.kb_y + row_idx * (self.key_size + self.key_gap)
                            self._draw_key(key, key_x, key_row_y, True)
                            time.sleep_ms(20)
                            self._draw_key(key, key_x, key_row_y, False)
        
        return None
