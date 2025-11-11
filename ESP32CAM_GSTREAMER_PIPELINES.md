# ESP32-CAM GStreamer Pipelines

## Option 1: RTSP Stream (If ESP32-CAM is configured for RTSP)

```python
# ESP32-CAM RTSP Pipeline (optimized for Rockchip/RK3566)
gst_pipeline = (
    f"rtspsrc location={camrstp} latency=150 ! "
    "rtph264depay ! h264parse ! mppvideodec ! "
    "videoflip method=rotate-180 ! "              # Rotation (adjust as needed)
    "videobalance brightness=0.2 contrast=1.1 saturation=1.0 ! "  # Image adjustments
    "videoconvert ! video/x-raw,format=BGR ! "
    "appsink max-buffers=1 drop=true sync=false"  # sync=false for lower latency
)
```

**Configuration:**
- `latency=150` - Lower latency (150ms)
- `sync=false` - No frame synchronization (reduces delay)
- `drop=true` - Drop old frames (maintains real-time)

---

## Option 2: HTTP/MJPEG Stream (Most Common for ESP32-CAM)

```python
# ESP32-CAM HTTP/MJPEG Pipeline
camrstp = "http://192.168.1.XXX:81/stream"  # ESP32-CAM default MJPEG stream

gst_pipeline = (
    f"souphttpsrc location={camrstp} timeout=5 ! "
    "jpegparse ! mppjpegdec ! "  # Hardware JPEG decoder
    "videoflip method=rotate-180 ! "
    "videobalance brightness=0.2 contrast=1.1 saturation=1.0 ! "
    "videoconvert ! video/x-raw,format=BGR ! "
    "appsink max-buffers=1 drop=true sync=false"
)
```

**ESP32-CAM MJPEG Stream URLs:**
- Default: `http://192.168.1.XXX:81/stream`
- Alternative: `http://192.168.1.XXX:81/stream.mjpg`

---

## Option 3: HTTP/MJPEG (Software Decoder - Fallback)

If hardware decoder doesn't work:

```python
gst_pipeline = (
    f"souphttpsrc location={camrstp} timeout=5 ! "
    "jpegparse ! jpegdec ! "  # Software JPEG decoder
    "videoflip method=rotate-180 ! "
    "videobalance brightness=0.2 contrast=1.1 saturation=1.0 ! "
    "videoconvert ! video/x-raw,format=BGR ! "
    "appsink max-buffers=1 drop=true sync=false"
)
```

---

## Option 4: ESP32-CAM RTSP (Alternative RTSP Pipeline)

If ESP32-CAM is using RTSP with UDP transport:

```python
gst_pipeline = (
    f"rtspsrc location={camrstp} latency=150 protocols=tcp ! "  # Use TCP instead of UDP
    "rtph264depay ! h264parse ! mppvideodec ! "
    "videoflip method=rotate-180 ! "
    "videobalance brightness=0.2 contrast=1.1 saturation=1.0 ! "
    "videoconvert ! video/x-raw,format=BGR ! "
    "appsink max-buffers=1 drop=true sync=false"
)
```

---

## Recommended: Complete ESP32-CAM Pipeline with Error Handling

```python
def open_esp32cam_stream(cam_url, rotation="rotate-180", brightness=0.2, contrast=1.1):
    """
    Open ESP32-CAM stream with optimized settings
    
    Args:
        cam_url: Stream URL (RTSP or HTTP)
        rotation: Rotation method ("rotate-180", "rotate-90", "rotate-270", or "none")
        brightness: Brightness adjustment (0.0 = black, 2.0 = very bright)
        contrast: Contrast adjustment (0.0 = no contrast, 2.0 = high contrast)
    """
    # Detect stream type
    if cam_url.startswith("rtsp://"):
        # RTSP stream (H.264)
        pipeline = (
            f"rtspsrc location={cam_url} latency=150 protocols=tcp ! "
            "rtph264depay ! h264parse ! mppvideodec ! "
        )
    elif cam_url.startswith("http://"):
        # HTTP/MJPEG stream (most common for ESP32-CAM)
        pipeline = (
            f"souphttpsrc location={cam_url} timeout=5 is-live=true ! "
            "jpegparse ! mppjpegdec ! "
        )
    else:
        raise ValueError(f"Unsupported stream URL format: {cam_url}")
    
    # Add post-processing
    if rotation != "none":
        pipeline += f"videoflip method={rotation} ! "
    
    pipeline += (
        f"videobalance brightness={brightness} contrast={contrast} saturation=1.0 ! "
        "videoconvert ! video/x-raw,format=BGR ! "
        "appsink max-buffers=1 drop=true sync=false"
    )
    
    cap = cv2.VideoCapture(pipeline, cv2.CAP_GSTREAMER)
    return cap

# Usage:
cam_url = "http://192.168.1.111:81/stream"  # ESP32-CAM MJPEG stream
cap = open_esp32cam_stream(cam_url, rotation="rotate-180", brightness=0.2)
```

---

## Configuration for Your Current Code

Update your `open_stream()` function:

```python
def open_stream():
    try:
        # ESP32-CAM MJPEG Stream (Recommended)
        camrstp = "http://192.168.1.111:81/stream"  # Change IP to your ESP32-CAM
        
        gst_pipeline = (
            f"souphttpsrc location={camrstp} timeout=5 is-live=true ! "
            "jpegparse ! mppjpegdec ! "  # Hardware JPEG decoder
            "videoflip method=rotate-180 ! "              # Rotation
            "videobalance brightness=0.2 contrast=1.1 saturation=1.0 ! "  # Brightness & contrast
            "videoconvert ! video/x-raw,format=BGR ! "
            "appsink max-buffers=1 drop=true sync=false"  # sync=false for lower latency
        )
        
        cap = cv2.VideoCapture(gst_pipeline, cv2.CAP_GSTREAMER)
        if cap.isOpened():
            print("✅ SUCCESS! ESP32-CAM pipeline works!")
            return cap
        else:
            print("❌ Failed to open ESP32-CAM stream")
            return None
    except Exception as e:
        print(f"Error opening ESP32-CAM stream: {e}")
        return None
```

---

## ESP32-CAM Stream URLs

### Common ESP32-CAM Stream Endpoints:

1. **MJPEG Stream (Most Common):**
   - `http://192.168.1.XXX:81/stream`
   - `http://192.168.1.XXX:81/stream.mjpg`

2. **RTSP Stream (If configured):**
   - `rtsp://192.168.1.XXX:554/stream`
   - `rtsp://192.168.1.XXX:8554/mjpeg/1`

3. **Static JPEG Snapshots:**
   - `http://192.168.1.XXX/capture` (single frame)

---

## Performance Tuning

### Lower Latency (Faster):
```python
"appsink max-buffers=1 drop=true sync=false"  # No sync, drop frames
```

### Stable (Smoother):
```python
"appsink max-buffers=2 drop=false sync=true"  # Sync enabled, no drops
```

### Balanced (Recommended):
```python
"appsink max-buffers=1 drop=true sync=false"  # Best for real-time processing
```

---

## Troubleshooting

### "Failed to open stream"

**Check:**
1. ESP32-CAM IP address is correct
2. ESP32-CAM is streaming (check in browser)
3. Network connectivity: `ping 192.168.1.XXX`
4. Firewall not blocking port 81

### "No frames received"

**Try:**
- Change `mppjpegdec` to `jpegdec` (software decoder)
- Increase `timeout=5` to `timeout=10`
- Check ESP32-CAM serial monitor for errors

### "High latency / slow"

**Fix:**
- Set `sync=false` in appsink
- Reduce `max-buffers=1`
- Lower resolution on ESP32-CAM
- Use `drop=true`

---

## Complete Example for RetinaFaceL.py

```python
# At the top with other camera config
deviceId = 8
camrstp = "http://192.168.1.111:81/stream"  # ESP32-CAM MJPEG stream

def open_stream():
    try:
        gst_pipeline = (
            f"souphttpsrc location={camrstp} timeout=5 is-live=true ! "
            "jpegparse ! mppjpegdec ! "
            "videoflip method=rotate-180 ! "
            "videobalance brightness=0.2 contrast=1.1 saturation=1.0 ! "
            "videoconvert ! video/x-raw,format=BGR ! "
            "appsink max-buffers=1 drop=true sync=false"
        )
        cap = cv2.VideoCapture(gst_pipeline, cv2.CAP_GSTREAMER)
        if cap.isOpened():
            print("✅ SUCCESS! ESP32-CAM pipeline works!")
            return cap
        else:
            print("❌ Failed to open ESP32-CAM stream")
            return None
    except Exception as e:
        print(f"Error opening ESP32-CAM stream: {e}")
        return None
```

---

## Quick Test

Test your ESP32-CAM stream in browser first:
- Open: `http://192.168.1.XXX:81/stream`
- You should see live video

If it works in browser but not in GStreamer, try the software decoder version.

