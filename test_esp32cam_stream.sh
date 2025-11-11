#!/bin/bash
# ESP32-CAM Stream Test Scripts
# Test these commands in terminal first before using in Python

# Test 1: RTSP Stream (H.264) - Based on your working command
echo "Test 1: RTSP Stream with autovideosink"
gst-launch-1.0 rtspsrc location=rtsp://192.168.1.111:554 latency=1000 ! mppvideodec ! autovideosink

# Test 2: RTSP Stream (H.264) - With appsink for OpenCV (what Python needs)
echo "Test 2: RTSP Stream with appsink (for Python)"
gst-launch-1.0 rtspsrc location=rtsp://192.168.1.111:554 latency=1000 ! mppvideodec ! videoconvert ! video/x-raw,format=BGR ! fakesink

# Test 3: RTSP Stream - With rotation and adjustments
echo "Test 3: RTSP Stream with rotation and adjustments"
gst-launch-1.0 rtspsrc location=rtsp://192.168.1.111:554 latency=1000 ! mppvideodec ! videoflip method=rotate-180 ! videobalance brightness=0.2 ! videoconvert ! autovideosink

# Test 4: HTTP/MJPEG Stream (if ESP32-CAM uses MJPEG)
echo "Test 4: HTTP/MJPEG Stream"
gst-launch-1.0 souphttpsrc location=http://192.168.1.111:81/stream timeout=5 ! jpegparse ! mppjpegdec ! autovideosink

# Test 5: HTTP/MJPEG Stream - With rotation
echo "Test 5: HTTP/MJPEG Stream with rotation"
gst-launch-1.0 souphttpsrc location=http://192.168.1.111:81/stream timeout=5 ! jpegparse ! mppjpegdec ! videoflip method=rotate-180 ! videoconvert ! autovideosink

# Test 6: RTSP Stream - Simplified (no rtph264depay)
echo "Test 6: RTSP Stream simplified (like your working command)"
gst-launch-1.0 rtspsrc location=rtsp://192.168.1.111:554 latency=1000 ! decodebin ! videoflip method=rotate-180 ! videoconvert ! autovideosink

