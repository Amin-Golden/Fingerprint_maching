"""
COMPLETE INTEGRATION EXAMPLE FOR RetinaFaceL.py
This shows exactly how to add fingerprint auto-identification to your gym system

ADD THIS CODE TO YOUR RetinaFaceL.py FILE
"""

# ============================================
# STEP 1: ADD IMPORTS (at top of file, around line 23)
# ============================================

from fingerprint_gym import FingerprintGymSystem

# ============================================
# STEP 2: ADD CALLBACK FUNCTION (around line 476)
# ============================================

def on_fingerprint_identified(client_id, client_name, confidence):
    """
    Callback function called when fingerprint is automatically identified
    
    Args:
        client_id: Client database ID (None if no match)
        client_name: Client name (None if no match)
        confidence: Match confidence score (0-1)
    """
    global sock, raspi_ip, raspi_port, esp32_1_ip, esp32_1_port, esp32_2_ip, esp32_2_port
    global last_locker_unlock, locker_unlock_cooldown
    
    if client_id is None:
        # No match found
        print("❌ Unknown fingerprint - Access DENIED")
        return
    
    print(f"\n🖐️ Fingerprint Match: {client_name} (ID: {client_id})")
    
    # Get client info
    client_info = get_client_info_cached(client_id)
    
    if not client_info:
        print(f"❌ Client info not found for {client_id}")
        return
    
    # Check if client has a locker assigned
    if client_info['locker'] is None:
        print(f"⚠️  {client_name} has no locker assigned")
        return
    
    locker_number = client_info['locker'] + 1
    current_time = time.time()
    
    # Check cooldown to prevent rapid unlocks
    if locker_number in last_locker_unlock:
        time_since_last = current_time - last_locker_unlock[locker_number]
        if time_since_last < locker_unlock_cooldown:
            remaining = int(locker_unlock_cooldown - time_since_last)
            print(f"⏳ Locker {locker_number} cooldown: {remaining}s remaining")
            return
    
    # Send unlock command to appropriate ESP32
    try:
        if locker_number > 0 and locker_number <= 24:
            sock.sendto(str(locker_number).encode("utf-8"), (esp32_1_ip, esp32_1_port))
            print(f"📤 Unlock command sent to ESP32-1")
        elif locker_number > 24 and locker_number <= 60:
            sock.sendto(str(locker_number).encode("utf-8"), (esp32_2_ip, esp32_2_port))
            print(f"📤 Unlock command sent to ESP32-2")
        
        # Also send to Raspberry Pi
        sock.sendto(str(locker_number).encode("utf-8"), (raspi_ip, raspi_port))
        
        # Update last unlock time
        last_locker_unlock[locker_number] = current_time
        
        print(f"✅ Locker {locker_number} unlocked via FINGERPRINT")
        print(f"   Client: {client_name}")
        print(f"   Confidence: {confidence*100:.1f}%")
        
        # Log access
        db.log_access(client_id, True, float(confidence))
        
    except Exception as e:
        print(f"❌ Error unlocking locker: {e}")

# ============================================
# STEP 3: INITIALIZE FINGERPRINT SYSTEM (around line 536)
# ============================================

# After this existing code:
# db = DatabaseHelper(
#     host=args.db_host,
#     database='gym-db',
#     user='postgres',
#     password='123456',
#     port=5432,
#     mount_point=args.mount_point
# )

# ADD THIS:
print("🖐️ Initializing fingerprint system...")
fingerprint_system = FingerprintGymSystem(
    db_helper=db,
    auto_identify=True,  # Enable automatic identification
    identification_callback=on_fingerprint_identified,  # Callback when fingerprint identified
    sock=sock  # Pass socket for sending messages
)

# ============================================
# STEP 4: ADD MANUAL ENROLLMENT FUNCTION (around line 476)
# ============================================

def enroll_fingerprint_for_client():
    """
    Manually enroll fingerprint for a client
    Called when pressing 'e' key
    """
    global fingerprint_system
    
    try:
        # Temporarily stop auto-identification to avoid conflicts
        was_auto_running = fingerprint_system.auto_running
        if was_auto_running:
            fingerprint_system.stop_auto_identification()
            print("⏸️  Paused auto-identification for enrollment")
        
        # Get client ID
        print("\n📋 Fingerprint Enrollment Mode")
        client_id = int(input("Enter client ID to enroll: "))
        
        # Get client info
        client_info = db.get_client_info(client_id)
        if not client_info:
            print(f"❌ Client {client_id} not found")
            if was_auto_running:
                fingerprint_system.start_auto_identification()
            return False
        
        name = f"{client_info['fname']} {client_info['lname']}"
        print(f"👤 Enrolling: {name}")
        
        # Check if already enrolled
        if db.check_fingerprint_exists(client_id):
            print(f"⚠️  {name} already has fingerprints enrolled")
            response = input("Delete and re-enroll? (yes/no): ").strip().lower()
            if response == 'yes':
                db.delete_fingerprint_features(client_id)
                print("✓ Existing fingerprints deleted")
            else:
                if was_auto_running:
                    fingerprint_system.start_auto_identification()
                return False
        
        # Perform enrollment
        success = fingerprint_system.enroll_client_fingerprint(client_id)
        
        # Resume auto-identification
        if was_auto_running:
            fingerprint_system.start_auto_identification()
            print("▶️  Resumed auto-identification")
        
        return success
        
    except ValueError:
        print("❌ Invalid client ID")
        if was_auto_running:
            fingerprint_system.start_auto_identification()
        return False
    except Exception as e:
        print(f"❌ Enrollment error: {e}")
        if was_auto_running:
            fingerprint_system.start_auto_identification()
        return False

# ============================================
# STEP 5: ADD KEYBOARD HANDLER (in main loop, around line 1026)
# ============================================

# In the main while loop, add keyboard command handler:
while cv2.waitKey(1) < 0:
    try:
        # Check for keyboard commands
        key = cv2.waitKey(1) & 0xFF
        
        if key == ord('e'):  # Press 'e' for enrollment
            enroll_fingerprint_for_client()
        
        elif key == ord('r'):  # Press 'r' to reload fingerprints
            fingerprint_system.reload_fingerprints()
            print("🔄 Fingerprints reloaded from database")
        
        elif key == ord('p'):  # Press 'p' to pause/resume auto-identification
            if fingerprint_system.auto_running:
                fingerprint_system.stop_auto_identification()
                print("⏸️  Auto-identification PAUSED")
            else:
                fingerprint_system.start_auto_identification()
                print("▶️  Auto-identification RESUMED")
        
        # ... rest of your existing loop code ...

# ============================================
# STEP 6: CLEANUP (in finally block, around line 1290)
# ============================================

# In the finally block, add:
finally:
    print("\n🛑 Shutting down...")
    
    # Existing cleanup...
    enrollment_processor.stop()
    db.stop_listening()
    db.close_all_connections()
    
    # ADD THIS - Fingerprint system cleanup
    if 'fingerprint_system' in globals() and fingerprint_system:
        try:
            fingerprint_system.close()
            print("✓ Fingerprint system closed")
        except:
            pass
    
    # Rest of existing cleanup...
    if rknn is not None:
        rknn.release()
    # ... etc ...

# ============================================
# COMPLETE! YOUR SYSTEM NOW HAS AUTO FINGERPRINT IDENTIFICATION
# ============================================

"""
HOW IT WORKS:

1. When RetinaFaceL.py starts:
   - Fingerprint system initialized
   - Background thread starts listening on UDP port 8889
   - Loads all enrolled fingerprints from database

2. When someone scans their finger:
   - ESP32 sends fingerprint image via UDP
   - Background thread automatically receives it
   - Extracts features and matches against database
   - If match found: Calls on_fingerprint_identified()
   - Callback unlocks the locker

3. No keyboard input needed!
   - Just scan finger
   - Locker unlocks automatically

4. Keyboard commands still available:
   - Press 'e' to enroll new client
   - Press 'r' to reload database
   - Press 'p' to pause/resume auto-identification

USAGE:

For gym members:
  - Just scan finger on FPM383C sensor
  - System automatically identifies and unlocks locker
  - No keyboard needed!

For admin (enrollment):
  - Press 'e' key
  - Enter client ID
  - Scan finger 5 times
  - Done!

NOTES:

- Auto-identification runs in background thread
- Does not interfere with face recognition
- Automatic locker unlock on match
- Logs all access attempts to database
- Cooldown prevents rapid duplicate unlocks
"""

