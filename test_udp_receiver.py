#!/usr/bin/env python3
"""
Simple UDP Test - Verify fingerprint images are being received
This script just receives and displays images without any enrollment/matching
"""

import socket
import struct
import numpy as np
import cv2
import time
from datetime import datetime

UDP_PORT = 8889
IMAGE_WIDTH = 64
IMAGE_HEIGHT = 80
IMAGE_SIZE = IMAGE_WIDTH * IMAGE_HEIGHT

def test_receive():
    """Simple test to receive and display fingerprint images"""
    
    print("="*60)
    print("UDP Fingerprint Image Receiver Test")
    print("="*60)
    print(f"Listening on UDP port {UDP_PORT}")
    print("Waiting for images from ESP32...")
    print("Press Ctrl+C to exit")
    print("="*60)
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(('', UDP_PORT))
    sock.settimeout(1.0)
    
    image_count = 0
    
    try:
        while True:
            header_received = False
            image_data = bytearray()
            expected_size = IMAGE_SIZE
            start_time = time.time()
            
            print(f"\n[{image_count + 1}] Waiting for fingerprint...", end='', flush=True)
            
            while True:
                try:
                    data, addr = sock.recvfrom(2048)
                    
                    # Check for header
                    if not header_received and data[:5] == b"FPIMG":
                        if len(data) >= 20:
                            marker = data[:8]
                            width, height, size, timestamp = struct.unpack('<HHI I', data[8:20])
                            print(f"\n  📥 Header: {width}x{height}, {size} bytes from {addr[0]}")
                            header_received = True
                            expected_size = size
                        continue
                    
                    # Check for end marker
                    if data == b"FPIMGEND":
                        if len(image_data) == expected_size:
                            elapsed = time.time() - start_time
                            print(f"  ✓ Complete! ({len(image_data)} bytes in {elapsed:.2f}s)")
                            
                            # Convert to image
                            img_array = np.frombuffer(image_data, dtype=np.uint8)
                            img_array = img_array.reshape((IMAGE_HEIGHT, IMAGE_WIDTH))
                            
                            # Save image
                            timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
                            filename = f"fingerprint_{timestamp_str}.png"
                            cv2.imwrite(filename, img_array)
                            print(f"  💾 Saved: {filename}")
                            
                            # Display image (scaled up)
                            display_img = cv2.resize(img_array, (IMAGE_WIDTH*4, IMAGE_HEIGHT*4), 
                                                    interpolation=cv2.INTER_NEAREST)
                            cv2.imshow('Fingerprint', display_img)
                            cv2.waitKey(2000)  # Show for 2 seconds
                            
                            # Print ASCII preview
                            print("\n  Preview:")
                            display_ascii_preview(img_array)
                            
                            image_count += 1
                            break
                        else:
                            print(f"  ✗ Size mismatch: {len(image_data)} != {expected_size}")
                            break
                    
                    # Accumulate image data
                    if header_received:
                        image_data.extend(data)
                        if len(image_data) % 1400 == 0:  # Every chunk
                            progress = len(image_data) / expected_size * 100
                            print('.', end='', flush=True)
                
                except socket.timeout:
                    # Check if we've been waiting too long
                    if header_received and time.time() - start_time > 5:
                        print(f"\n  ✗ Timeout (got {len(image_data)}/{expected_size} bytes)")
                        break
                    continue
                
                except Exception as e:
                    print(f"\n  ✗ Error: {e}")
                    break
    
    except KeyboardInterrupt:
        print("\n\n⚠️  Stopped by user")
    
    finally:
        sock.close()
        cv2.destroyAllWindows()
        print(f"\n{'='*60}")
        print(f"Total images received: {image_count}")
        print("✓ Test complete")

def display_ascii_preview(img_array, width=48, height=12):
    """Display a small ASCII art preview of the fingerprint"""
    # Resize to preview size
    preview = cv2.resize(img_array, (width, height), interpolation=cv2.INTER_AREA)
    
    # ASCII gradient (dark to light)
    chars = " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$"
    
    for row in preview:
        line = ""
        for pixel in row:
            # Map pixel value (0-255) to character index
            char_idx = int(pixel / 255 * (len(chars) - 1))
            line += chars[char_idx]
        print(f"  {line}")

if __name__ == "__main__":
    test_receive()

