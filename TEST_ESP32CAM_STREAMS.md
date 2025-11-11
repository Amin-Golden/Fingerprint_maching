# Test ESP32-CAM Streams - Terminal Commands

## Step 1: Test in Terminal First

Before using in Python, test these commands in terminal to see which one works with your ESP32-CAM.

### Test Commands (Run these one at a time):

#### 1. Basic RTSP Test (Your Working Command)
```bash
gst-launch-1.0 rtspsrc location=rtsp://192.168.1.111:554 latency=1000 ! mppvideodec ! autovideosink
```
**If this shows video** → Your ESP32-CAM is using RTSP on port 554

#### 2. RTSP with Rotation
```bash
gst-launch-1.0 rtspsrc location=rtsp://192.168.1.111:554 latency=1000 ! mppvideodec ! videoflip method=rotate-180 ! videoconvert ! autovideosink
```

#### 3. RTSP with decodebin (More Flexible)
```bash
gst-launch-1.0 rtspsrc location=rtsp://192.168.1.111:554 latency=1000 ! decodebin ! videoflip method=rotate-180 ! videoconvert ! autovideosink
```

#### 4. RTSP with H.264 Parsing
```bash
gst-launch-1.0 rtspsrc location=rtsp://192.168.1.111:554 latency=1000 ! rtph264depay ! h264parse ! mppvideodec ! videoconvert ! autovideosink
```

#### 5. HTTP/MJPEG Test (If RTSP doesn't work)
```bash
gst-launch-1.0 souphttpsrc location=http://192.168.1.111:81/stream timeout=5 ! jpegparse ! mppjpegdec ! autovideosink
```
**If this shows video** → Your ESP32-CAM is using HTTP/MJPEG

#### 6. HTTP/MJPEG with Rotation
```bash
gst-launch-1.0 souphttpsrc location=http://192.168.1.111:81/stream timeout=5 ! jpegparse ! mppjpegdec ! videoflip method=rotate-180 ! videoconvert ! autovideosink
```

---

## Step 2: Identify Which Works

Run each test command above. **Whichever one shows video in a window** is the one that works!

### Common Results:

✅ **Test 1 works** → ESP32-CAM is RTSP, use `mppvideodec` directly
✅ **Test 3 works** → ESP32-CAM is RTSP, use `decodebin`
✅ **Test 4 works** → ESP32-CAM is RTSP, use `rtph264depay ! h264parse`
✅ **Test 5 works** → ESP32-CAM is HTTP/MJPEG, use `mppjpegdec`

---

## Step 3: Use in Python

Once you know which test works, the Python code will try all options automatically.

### Update Your Stream URL:

**For RTSP (port 554):**
```python
camrstp = "rtsp://192.168.1.111:554"  # Your ESP32-CAM IP
```

**For HTTP/MJPEG:**
```python
camrstp = "http://192.168.1.111:81/stream"  # ESP32-CAM MJPEG stream
```

---

## Troubleshooting

### No Video Shows:

1. **Check ESP32-CAM IP:**
   ```bash
   ping 192.168.1.111
   ```

2. **Test in Browser:**
   - RTSP: Try VLC: `vlc rtsp://192.168.1.111:554`
   - HTTP: Open `http://192.168.1.111:81/stream` in browser

3. **Check GStreamer plugins:**
   ```bash
   gst-inspect-1.0 mppvideodec
   gst-inspect-1.0 mppjpegdec
   gst-inspect-1.0 decodebin
   ```

### Error: "Could not link elements"

**Fix:** Try a different decoder:
- `mppvideodec` → `decodebin`
- `mppjpegdec` → `jpegdec`

### Error: "Could not open resource"

**Fix:** 
- Check ESP32-CAM IP address
- Verify ESP32-CAM is streaming
- Check firewall/network connectivity

---

## Quick Test Script

Save this as `test_stream.sh`:

```bash
#!/bin/bash

IP="192.168.1.111"

echo "Testing RTSP (port 554)..."
echo "Command: gst-launch-1.0 rtspsrc location=rtsp://$IP:554 latency=1000 ! mppvideodec ! autovideosink"
echo "Press Ctrl+C to stop, then try next test"
gst-launch-1.0 rtspsrc location=rtsp://$IP:554 latency=1000 ! mppvideodec ! autovideosink

echo ""
echo "Testing HTTP/MJPEG..."
echo "Command: gst-launch-1.0 souphttpsrc location=http://$IP:81/stream timeout=5 ! jpegparse ! mppjpegdec ! autovideosink"
echo "Press Ctrl+C to stop"
gst-launch-1.0 souphttpsrc location=http://$IP:81/stream timeout=5 ! jpegparse ! mppjpegdec ! autovideosink
```

Run it:
```bash
chmod +x test_stream.sh
./test_stream.sh
```

---

## Expected Output

**Success:** A window opens showing live video from ESP32-CAM

**Failure:** Error messages or black screen

**Note:** The Python code will automatically try all these options and use whichever works!

