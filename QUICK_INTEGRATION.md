# Quick Integration - Copy & Paste Guide

This is the **fastest way** to add fingerprint auto-identification to `RetinaFaceL.py`.

## Prerequisites

```bash
# 1. Update database
psql -U postgres -d gym-db -f Init.sql

# 2. Test (optional but recommended)
python3 test_fingerprint_gym.py
```

## Copy-Paste Code Blocks

### Block 1: Import (Line ~23)

Add with your other imports:

```python
from fingerprint_gym import FingerprintGymSystem
```

### Block 2: Callback Function (Line ~476, before if __name__ == '__main__':)

```python
def on_fingerprint_identified(client_id, client_name, confidence):
    """Called automatically when fingerprint is identified via UDP"""
    global sock, raspi_ip, raspi_port, esp32_1_ip, esp32_1_port, esp32_2_ip, esp32_2_port
    global last_locker_unlock, locker_unlock_cooldown
    
    if client_id is None:
        print("❌ Unknown fingerprint")
        return
    
    print(f"🖐️ Fingerprint: {client_name} (ID: {client_id}) - {confidence*100:.1f}%")
    
    client_info = get_client_info_cached(client_id)
    if not client_info or client_info['locker'] is None:
        print(f"⚠️  No locker for {client_name}")
        return
    
    locker_number = client_info['locker'] + 1
    current_time = time.time()
    
    # Cooldown check
    if locker_number in last_locker_unlock:
        if current_time - last_locker_unlock[locker_number] < locker_unlock_cooldown:
            print(f"⏳ Cooldown active")
            return
    
    # Unlock locker
    try:
        if 1 <= locker_number <= 24:
            sock.sendto(str(locker_number).encode(), (esp32_1_ip, esp32_1_port))
        elif 25 <= locker_number <= 60:
            sock.sendto(str(locker_number).encode(), (esp32_2_ip, esp32_2_port))
        sock.sendto(str(locker_number).encode(), (raspi_ip, raspi_port))
        last_locker_unlock[locker_number] = current_time
        print(f"✅ Locker {locker_number} UNLOCKED via fingerprint")
        db.log_access(client_id, True, float(confidence))
    except Exception as e:
        print(f"❌ Error: {e}")

def enroll_fingerprint_manual():
    """Manual enrollment - press 'e' key"""
    global fingerprint_system
    try:
        was_running = fingerprint_system.auto_running
        if was_running:
            fingerprint_system.stop_auto_identification()
        
        client_id = int(input("Client ID: "))
        client_info = db.get_client_info(client_id)
        
        if not client_info:
            print(f"❌ Client not found")
            if was_running:
                fingerprint_system.start_auto_identification()
            return
        
        if db.check_fingerprint_exists(client_id):
            if input("Re-enroll? (yes/no): ").lower() != 'yes':
                if was_running:
                    fingerprint_system.start_auto_identification()
                return
            db.delete_fingerprint_features(client_id)
        
        fingerprint_system.enroll_client_fingerprint(client_id)
        
        if was_running:
            fingerprint_system.start_auto_identification()
    except Exception as e:
        print(f"❌ Error: {e}")
        if was_running:
            fingerprint_system.start_auto_identification()
```

### Block 3: Initialize System (Line ~536, after db initialization)

Replace or add after your existing db initialization:

```python
# Existing database init:
db = DatabaseHelper(
    host=args.db_host,
    database='gym-db',
    user='postgres',
    password='123456',
    port=5432,
    mount_point=args.mount_point
)

# ADD THIS:
print("🖐️ Initializing fingerprint system...")
fingerprint_system = FingerprintGymSystem(
    db_helper=db,
    auto_identify=True,
    identification_callback=on_fingerprint_identified,
    sock=sock
)
```

### Block 4: Keyboard Commands (Line ~1026, in main while loop)

Add at the beginning of your while loop:

```python
while cv2.waitKey(1) < 0:
    try:
        frame_count += 1
        tm.start()
        
        # ADD THIS - Keyboard commands for fingerprint
        key = cv2.waitKey(1) & 0xFF
        if key == ord('e'):
            enroll_fingerprint_manual()
        elif key == ord('r'):
            fingerprint_system.reload_fingerprints()
            print("🔄 Reloaded")
        elif key == ord('p'):
            if fingerprint_system.auto_running:
                fingerprint_system.stop_auto_identification()
                print("⏸️  Paused")
            else:
                fingerprint_system.start_auto_identification()
                print("▶️  Resumed")
        
        # ... rest of your existing code ...
```

### Block 5: Cleanup (Line ~1290, in finally block)

Add in your finally block:

```python
finally:
    print("\n🛑 Shutting down...")
    enrollment_processor.stop()
    db.stop_listening()
    
    # ADD THIS:
    if 'fingerprint_system' in globals() and fingerprint_system:
        try:
            fingerprint_system.close()
            print("✓ Fingerprint closed")
        except:
            pass
    
    # ... rest of existing cleanup ...
    db.close_all_connections()
```

## That's It! 🎉

Your system now has **automatic fingerprint identification**!

## Quick Test

```bash
# 1. Run your system
python RetinaFaceL.py --model_path model/retinaface.rknn --db_host YOUR_IP

# 2. Enroll yourself
# Press 'e' key
# Enter your client ID
# Scan finger 5 times

# 3. Test automatic identification
# Just scan your finger on the sensor
# Watch it automatically identify and unlock locker!
```

## What You Get

✅ **Automatic fingerprint identification** - No manual trigger needed  
✅ **Background processing** - Doesn't interfere with face recognition  
✅ **Locker unlocking** - Automatic when fingerprint matches  
✅ **Manual enrollment** - Press 'e' to enroll new clients  
✅ **Database integration** - All data persisted  
✅ **Access logging** - All attempts recorded  

## Keyboard Reference

| Key | Action |
|-----|--------|
| `e` | Enroll client fingerprint (prompts for ID) |
| `f` | Not needed! Auto-identification is automatic |
| `r` | Reload fingerprints from database |
| `p` | Pause/Resume auto-identification |

## Done! ✨

Just **scan your finger** and the system will:
1. Receive fingerprint via UDP
2. Automatically identify you
3. Unlock your locker
4. Log the access

No keyboard input needed during normal operation!

---

**See also:**
- `AUTO_FINGERPRINT_GUIDE.md` - Detailed explanation
- `RetinaFaceL_fingerprint_integration.py` - Complete code example
- `MATCHING_GUIDE.md` - Understanding scores

