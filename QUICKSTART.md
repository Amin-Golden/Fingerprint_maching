# Quick Start Guide

Get your fingerprint system running in 5 minutes!

## Step 1: Install Dependencies (1 minute)

```bash
pip install -r requirements.txt
```

## Step 2: Configure ESP32 (2 minutes)

1. Open `Image_Upload_UDP.ino` in Arduino IDE
2. Update WiFi settings:
   ```cpp
   const char* ssid = "YOUR_WIFI_NAME";
   const char* password = "YOUR_WIFI_PASSWORD";
   ```

3. Find your PC's IP address:
   - **Windows**: Run `ipconfig` in PowerShell
   - **Mac/Linux**: Run `ifconfig` or `ip addr`

4. Update PC IP in Arduino code:
   ```cpp
   const char* pcIP = "192.168.1.XXX";  // Your PC's IP
   ```

5. Upload to ESP32

## Step 3: Test UDP Connection (1 minute)

Run the test script to verify images are being received:

```bash
python test_udp_receiver.py
```

Place your finger on the sensor. You should see:
```
📥 Header: 64x80, 5120 bytes from 192.168.1.XXX
✓ Complete! (5120 bytes in 0.45s)
💾 Saved: fingerprint_20250101_120000.png
```

Press `Ctrl+C` to stop.

## Step 4: Run the Full System (1 minute)

```bash
python fingerprint_receiver.py
```

## First Enrollment

1. Select option `1` (Enroll new person)
2. Enter name: `Test User`
3. Place finger 5 times when prompted
4. Done! ✓

## First Identification

1. Select option `2` (Identify fingerprint)
2. Place the enrolled finger on sensor
3. See the match result!

---

## Troubleshooting

### ⚠️ "No image received"

**Fix:**
1. Check ESP32 serial monitor - should show "WiFi connected"
2. Verify PC IP address is correct in Arduino code
3. Check firewall:
   ```powershell
   # Windows - allow UDP port 8889
   netsh advfirewall firewall add rule name="Python UDP" dir=in action=allow protocol=UDP localport=8889
   ```

### ⚠️ "Failed to extract features"

**Fix:**
- Clean the fingerprint sensor
- Press finger firmly and fully on sensor
- Ensure finger is dry

### ⚠️ "Scores are only 10-20%"

**This is NORMAL!** ✅

With SIFT/ORB matching, even the correct fingerprint only matches 10-30% of features.
The system is working correctly if:
- Correct person scores: **12-25%**
- Wrong person scores: **0-8%**

**Current threshold:** `0.12` (12%)

**If needed, adjust in `fingerprint_receiver.py`:**
```python
MATCH_THRESHOLD = 0.12  # Already set correctly
```

See `MATCHING_GUIDE.md` for detailed explanation!

---

## What's Next?

- ✅ Enroll your whole family/team
- ✅ Adjust `MATCH_THRESHOLD` for your use case
- ✅ Check the `fingerprint_data/` folder for saved images
- ✅ Read `README.md` for detailed documentation

---

## System Overview

```
┌─────────────────┐         ┌──────────────────┐
│   FPM383C       │  WiFi   │  PC              │
│   Sensor        │────────▶│  fingerprint_    │
│   + ESP32       │  UDP    │  receiver.py     │
│                 │ :8889   │                  │
└─────────────────┘         └──────────────────┘
     👆 Place                     💾 Database
     finger                       🔍 Matching
```

**Enjoy your fingerprint system!** 🎉

