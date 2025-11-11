#!/usr/bin/env python3
"""
VNC-Quality RTSP Streamer - Maximum Performance Edition
With UDP Locker Number Display (SIMPLIFIED & DEBUG VERSION)
"""

import subprocess
import signal
import sys
import time
import cv2
from threading import Thread, Lock
from picamera2 import Picamera2
from picamera2.encoders import H264Encoder
from picamera2.outputs import FileOutput
from libcamera import Transform
import socket
from datetime import datetime
from queue import Queue
import threading
import RPi.GPIO as GPIO

# Configuration
UDP_IP = "0.0.0.0"
UDP_PORT = 4210
CAMERA_ID = 0
LOCKER_DISPLAY_DURATION = 2  # seconds
GPIO.setmode(GPIO.BCM)
relay_pin = 17
GPIO.setup(relay_pin,GPIO.OUT)

class VNCQualityStreamer:
    def __init__(self):
        self.running = False
        self.picam2 = None
        self.latest_frame = None
        self.frame_lock = Lock()
        self.frame_ready = False
        
        # UDP socket for receiving locker numbers
        self.udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp_socket.bind((UDP_IP, UDP_PORT))
        self.udp_socket.setblocking(False)  # Non-blocking mode
        self.udp_socket.settimeout(0.001)  # 1ms timeout
        print(f"📡 UDP listener started on {UDP_IP}:{UDP_PORT}")
        
        # Locker display tracking - SIMPLIFIED
        self.current_locker = None
        self.locker_display_until = 0
        self.message_history = []
        self.locker_lock = Lock()
        
        signal.signal(signal.SIGINT, self.stop)
        signal.signal(signal.SIGTERM, self.stop)
    
    def stop(self, *args):
        print("\nStopping...")
        self.running = False
        if self.picam2:
            try:
                self.picam2.stop_recording()
                self.picam2.stop()
            except:
                pass
        self.udp_socket.close()
        cv2.destroyAllWindows()
        sys.exit(0)
    
    def udp_listener_thread(self):
        """Listen for UDP messages with locker numbers"""
        print("🔊 UDP listener thread started")
        while self.running:
            try:
                data, addr = self.udp_socket.recvfrom(1024)
                message = data.decode('utf-8').strip()
                
                try:
                    locker_num = message
                    with self.locker_lock:
                        expiry = time.time() + LOCKER_DISPLAY_DURATION
                        self.current_locker = locker_num
                        self.locker_display_until = expiry
                        self.message_history.append((locker_num, expiry))
                        # keep only the most recent 10 messages
                        if len(self.message_history) > 10:
                            self.message_history = self.message_history[-10:]
                    print(f"📬 Received locker number: {locker_num} from {addr}")
                    print(f"   Will display until: {self.locker_display_until}")
                except ValueError:
                    print(f"⚠️ Invalid locker number received: {message}")
                    
            except socket.timeout:
                # Timeout, continue
                time.sleep(0.01)
            except BlockingIOError:
                # No data available, continue
                time.sleep(0.01)
            except Exception as e:
                print(f"UDP listener error: {e}")
                time.sleep(0.1)
    
    def display_thread(self):
        """Ultra-efficient display using shared memory"""
        cv2.namedWindow('Camera Stream', cv2.WINDOW_NORMAL)
        cv2.setWindowProperty('Camera Stream', cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)

        fps_counter = 0
        fps_start = time.time()
        current_fps = 0
        last_update = time.time()
        
        print("🎥 Display thread started")
        
        while self.running:
            try:
                # Only update display at 30fps max (saves CPU)
                if time.time() - last_update < 0.033:
                    time.sleep(0.01)
                    continue
                
                last_update = time.time()
                
                # Get frame from shared buffer
                with self.frame_lock:
                    if self.latest_frame is not None:
                        frame_bgr = self.latest_frame.copy()
                        # frame_bgr = cv2.rotate(frame_bgr,cv2.ROTATE_180)
                        # frame_bgr = cv2.flip(frame_bgr, 1)
                    else:
                        time.sleep(0.01)
                        continue
                
                # Calculate FPS
                fps_counter += 1
                elapsed = time.time() - fps_start
                if elapsed >= 1.0:
                    current_fps = fps_counter / elapsed
                    fps_counter = 0
                    fps_start = time.time()
                
                # Get frame dimensions
                height, width = frame_bgr.shape[:2]
                
                # UDP MESSAGE OVERLAY
                display_messages = []
                with self.locker_lock:
                    current_time = time.time()
                    # purge expired messages
                    self.message_history = [
                        (msg, expiry) for msg, expiry in self.message_history
                        if expiry > current_time
                    ]
                    display_messages = list(self.message_history)

                    if self.current_locker is not None and current_time < self.locker_display_until:
                        if self.current_locker == "OPEN":
                            GPIO.output(relay_pin, GPIO.HIGH)
                    elif self.current_locker is not None and current_time >= self.locker_display_until:
                        print(f"⏱️ Locker {self.current_locker} display time expired")
                        self.current_locker = None
                        GPIO.output(relay_pin, GPIO.LOW)

                if display_messages:
                    font = cv2.FONT_HERSHEY_DUPLEX
                    font_scale = 0.9
                    thickness = 2
                    line_spacing = 15
                    x_offset = 20
                    y_start = 60

                    for idx, (message_text, _) in enumerate(display_messages):
                        (text_width, text_height), baseline = cv2.getTextSize(
                            message_text, font, font_scale, thickness
                        )
                        y_pos = y_start + idx * (text_height + line_spacing)
                        box_tl = (x_offset - 15, y_pos - text_height - 15)
                        box_br = (x_offset + text_width + 15, y_pos + baseline + 15)

                        cv2.rectangle(
                            frame_bgr,
                            box_tl,
                            box_br,
                            (0, 0, 0),
                            -1
                        )

                        cv2.putText(
                            frame_bgr,
                            message_text,
                            (x_offset, y_pos),
                            font,
                            font_scale,
                            (0, 255, 0),
                            thickness
                        )
                
                # Display FPS in corner
                # cv2.putText(
                #     frame_bgr, f"FPS: {current_fps:.0f}", (10, 30),
                #     cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2
                # )
                
                # Show which locker is active (for debugging)
                with self.locker_lock:
                    if self.current_locker is not None:
                        status_text = f"Active: #{self.current_locker}"
                        #cv2.putText(
                        #    frame_bgr, status_text, (10, 20),
                        #    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2
                        #)
                
                cv2.imshow('Camera Stream', frame_bgr)
                
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q'):
                    self.running = False
                    break
                elif key == ord('s'):
                    filename = f"screenshot_{int(time.time())}.jpg"
                    cv2.imwrite(filename, frame_bgr)
                    print(f"Screenshot: {filename}")
                
            except Exception as e:
                print(f"Display error: {e}")
                import traceback
                traceback.print_exc()
                time.sleep(0.1)
        
        cv2.destroyAllWindows()
    
    def frame_capture_thread(self):
        """Capture frames for display without blocking encoder"""
        print("📸 Frame capture thread started")
        while self.running:
            try:
                # Capture at 15fps for display (saves CPU)
                time.sleep(0.066)  # ~15fps
                
                # Get frame
                frame = self.picam2.capture_array()
                
                # Convert to BGR if needed
                
                # frame_bgr = cv2.rotate(frame,cv2.ROTATE_180)
                # frame_bgr = cv2.flip(frame_bgr, 1)
                # Update shared buffer
                with self.frame_lock:
                    self.latest_frame = frame
                    self.frame_ready = True
                
            except Exception as e:
                print(f"Capture error: {e}")
                time.sleep(0.1)
    
    def run(self):
        # Start RTSP server
        print("🚀 Starting RTSP server...")
        subprocess.run(['pkill', '-9', 'rtsp-simple-server'], stderr=subprocess.DEVNULL)
        time.sleep(1)
        
        rtsp_process = subprocess.Popen(
            ['rtsp-simple-server'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(2)
        
        # Setup camera with VNC-like optimizations
        print("📸 Starting camera (VNC-optimized)...")
        self.picam2 = Picamera2()
        
        # High-performance configuration
        config = self.picam2.create_video_configuration(
            main={"size": (640, 480), "format": "RGB888"},
            buffer_count=2,  # Minimal buffering for low latency
            queue=False,  # Don't queue frames
            transform=Transform(rotation=180, hflip=1)
        )
        self.picam2.configure(config)
        
        # Optimize controls for consistent performance
        self.picam2.set_controls({
            "FrameRate": 15,  # Target 15fps
            "FrameDurationLimits": (66666, 66666),  # Fixed 15fps timing
        })
        
        # Start camera
        self.picam2.start()
        time.sleep(1)
        
        # Setup high-quality encoder (VNC-like)
        print("🎬 Setting up encoder (HIGH quality)...")
        try:
            # Try with quality parameter (newer versions)
            from picamera2.encoders import Quality
            encoder = H264Encoder(
                bitrate=4000000,  # 4Mbps for VNC-like quality
                quality=Quality.HIGH
            )
        except (TypeError, ImportError):
            # Fallback for older versions - just use bitrate
            encoder = H264Encoder(bitrate=4000000)
        
        # Start FFmpeg with ultra-low-latency settings
        print("🎞️  Starting FFmpeg (zero-latency mode)...")
        ffmpeg = subprocess.Popen([
            'ffmpeg',
            '-fflags', '+nobuffer',
            '-flags', 'low_delay',
            '-strict', 'experimental',
            '-f', 'h264',
            '-i', 'pipe:0',
            '-c:v', 'copy',
            '-f', 'rtsp',
            '-rtsp_transport', 'tcp',
            '-muxdelay', '0',
            '-muxpreload', '0',
            'rtsp://localhost:8554/live'
        ], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        
        # Get IP
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
        except:
            ip = "your-pi-ip"
        
        print("\n" + "="*70)
        print("✅ VNC-QUALITY STREAMING ACTIVE WITH UDP LOCKER DISPLAY")
        print("="*70)
        print(f"📡 RTSP URL: rtsp://{ip}:8554/live")
        print(f"📐 Resolution: 640x480 @ 15fps (4Mbps)")
        print(f"🔊 UDP Listener: {UDP_IP}:{UDP_PORT}")
        print(f"⏱️  Locker Display: {LOCKER_DISPLAY_DURATION} seconds")
        print(f"\n🎯 VNC-LIKE OPTIMIZATIONS:")
        print(f"   • Hardware H.264 encoding (GPU)")
        print(f"   • High bitrate (4Mbps) for quality")
        print(f"   • Zero-latency FFmpeg mode")
        print(f"   • Minimal buffering (2 frames)")
        print(f"   • Fixed frame timing")
        print(f"   • Efficient display thread (15fps)")
        print(f"\n📨 To send locker number from PC/Orange Pi:")
        print(f"   echo '123' | nc -u {ip} {UDP_PORT}")
        print(f"   python3 send_locker.py 123")
        print(f"\n🎮 Controls: 'q' quit, 's' screenshot")
        print("="*70 + "\n")
        
        # Start recording
        self.picam2.start_recording(encoder, FileOutput(ffmpeg.stdin))
        
        self.running = True
        
        # Start UDP listener thread
        udp_thread = Thread(target=self.udp_listener_thread, daemon=True)
        udp_thread.start()
        
        # Start frame capture for display
        capture = Thread(target=self.frame_capture_thread, daemon=True)
        capture.start()
        
        # Start display thread
        display = Thread(target=self.display_thread, daemon=True)
        display.start()
        
        # Status updates
        start_time = time.time()
        try:
            while self.running:
                time.sleep(5)  # Check more frequently
                elapsed = time.time() - start_time
                with self.locker_lock:
                    if self.current_locker:
                        time_left = max(0, self.locker_display_until - time.time())
                        locker_status = f"Locker: {self.current_locker} (showing for {time_left:.1f}s more)"
                    else:
                        locker_status = "No locker displayed"
                print(f"⏱️  Uptime: {int(elapsed)}s | {locker_status}")
        except KeyboardInterrupt:
            pass
        
        # Cleanup
        print("\n🛑 Cleaning up...")
        self.running = False
        time.sleep(0.5)
        self.picam2.stop_recording()
        self.picam2.close()
        ffmpeg.terminate()
        rtsp_process.terminate()
        self.udp_socket.close()
        cv2.destroyAllWindows()
        print("✅ Done!")

if __name__ == "__main__":
    print("🏆 VNC-Quality RTSP Streamer with UDP Locker Display")
    print("Optimized for maximum quality and minimum latency")
    print("DEBUG VERSION - Extra console output for troubleshooting\n")
    streamer = VNCQualityStreamer()
    streamer.run()
