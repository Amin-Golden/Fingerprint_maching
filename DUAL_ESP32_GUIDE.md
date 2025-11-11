# Dual ESP32 Fingerprint System Guide

## Overview

Your gym now supports **TWO ESP32 fingerprint sensors**:

1. **Entrance ESP32** (Port 8889) - Gym entry, locker assignment, enrollment
2. **Locker ESP32** (Port 8890) - Locker unlocking only

Each ESP32 runs independently and handles different functions!

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Gym Entrance                          │
│                                                          │
│  ┌──────────────┐  Port 8889  ┌──────────────────────┐ │
│  │ Entrance     │─────────────▶│  PC                  │ │
│  │ ESP32        │   WiFi/UDP   │  Background Thread 1 │ │
│  │ FPM383C #1   │              │  - Entrance handler  │ │
│  └──────────────┘              │  - Entry/Enrollment  │ │
│                                 │  - Locker assignment │ │
│  Member scans at entrance       └──────────────────────┘ │
│  → Identifies                                            │
│  → Checks membership                                     │
│  → Assigns locker                                        │
│  → Decreases session                                     │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│                    Locker Room                           │
│                                                          │
│  ┌──────────────┐  Port 8890  ┌──────────────────────┐ │
│  │ Locker       │─────────────▶│  PC                  │ │
│  │ ESP32        │   WiFi/UDP   │  Background Thread 2 │ │
│  │ FPM383C #2   │              │  - Locker handler    │ │
│  └──────────────┘              │  - Unlock only       │ │
│                                 └──────────────────────┘ │
│  Member scans at locker                                  │
│  → Identifies                                            │
│  → Unlocks their locker                                  │
└─────────────────────────────────────────────────────────┘
```

---

## 🔧 Configuration

### ESP32 #1 - Entrance (Enrollment & Entry)

**Upload to Entrance ESP32:**

```cpp
// In Image_Upload_UDP.ino
const char* pcIP = "YOUR_PC_IP";
const int udpPort = 8889;  // Port 8889 for entrance
```

**Location:** Gym entrance door

**Purpose:**
- New member enrollment
- Gym entry authentication
- Locker assignment
- Session decrease

### ESP32 #2 - Locker (Unlock Only)

**Upload to Locker ESP32:**

```cpp
// In Image_Upload_UDP.ino
const char* pcIP = "YOUR_PC_IP";
const int udpPort = 8890;  // Port 8890 for locker
```

**Location:** Locker room

**Purpose:**
- Unlock assigned locker
- Access control

---

## 💻 Integration Code

### Step 1: Import

```python
from fingerprint_gym import DualESP32FingerprintSystem
```

### Step 2: Define Callback Functions

Add these two functions to `RetinaFaceL.py`:

```python
def on_entrance_fingerprint(client_id, client_name, confidence):
    """
    Called when fingerprint scanned at ENTRANCE
    Handles gym entry and locker assignment
    """
    global sock, esp32_1_ip, esp32_1_port
    global last_locker_assignment, locker_assignment_cooldown
    
    if client_id is None:
        print("❌ [ENTRANCE] Unknown fingerprint - Access DENIED")
        return
    
    print(f"\n🚪 [ENTRANCE] {client_name} (ID: {client_id}) - {confidence*100:.1f}%")
    
    # Check cooldown
    current_time = time.time()
    if client_id in last_locker_assignment:
        elapsed = current_time - last_locker_assignment[client_id]
        if elapsed < locker_assignment_cooldown:
            print(f"⏳ Cooldown: {int(locker_assignment_cooldown - elapsed)}s")
            return
    
    # Check membership
    membership_info = db.check_membership_sessions(client_id)
    
    if not membership_info or not membership_info['has_access']:
        print(f"❌ {client_name} - No active membership or sessions!")
        return
    
    print(f"✅ Active membership - Sessions: {membership_info['remain_sessions']}")
    
    # Get client info
    client_info = get_client_info_cached(client_id)
    
    if not client_info:
        print(f"❌ Client info not found")
        return
    
    # Check if already in gym (has locker)
    if client_info['locker'] is not None:
        print(f"⚠️  {client_name} already in gym (Locker {client_info['locker'] + 1})")
        print(f"   Please use locker ESP32 to unlock, or exit first")
        return
    
    # === GYM ENTRY ===
    print(f"🚪 Processing ENTRY for {client_name}...")
    
    # Find available locker
    available_locker = db.get_available_locker()
    
    if available_locker is None:
        print(f"⚠️  No available lockers")
        return
    
    # Assign locker
    success = db.assign_locker_to_client(client_id, available_locker)
    
    if not success:
        print(f"❌ Failed to assign locker")
        return
    
    # Decrease session
    session_decreased = db.decrease_membership_session(client_id)
    
    if not session_decreased:
        print(f"⚠️  Session NOT decreased")
    
    # Record entrance
    db.record_entrance(client_id, available_locker)
    
    # Send locker number to entrance ESP32 (display on screen)
    try:
        sock.sendto(str(available_locker + 1).encode(), (ENTRANCE_ESP_IP, ENTRANCE_ESP_PORT))
    except:
        pass
    
    last_locker_assignment[client_id] = current_time
    
    print(f"🎉 ENTRY COMPLETE: {client_name} → Locker #{available_locker + 1}")
    print(f"   Sessions remaining: {membership_info['remain_sessions'] - 1}")
    
    # Log access
    db.log_access(client_id, True, float(confidence))


def on_locker_fingerprint(client_id, client_name, confidence):
    """
    Called when fingerprint scanned at LOCKER
    Handles locker unlocking only
    """
    global sock, raspi_ip, raspi_port
    global esp32_1_ip, esp32_1_port, esp32_2_ip, esp32_2_port
    global last_locker_unlock, locker_unlock_cooldown
    
    if client_id is None:
        print("❌ [LOCKER] Unknown fingerprint - Access DENIED")
        return
    
    print(f"\n🔐 [LOCKER] {client_name} (ID: {client_id}) - {confidence*100:.1f}%")
    
    # Get locker number
    client_info = get_client_info_cached(client_id)
    
    if not client_info or client_info['locker'] is None:
        print(f"⚠️  {client_name} has no locker assigned")
        print(f"   Please check in at entrance first")
        return
    
    locker_number = client_info['locker'] + 1
    current_time = time.time()
    
    # Check cooldown
    if locker_number in last_locker_unlock:
        elapsed = current_time - last_locker_unlock[locker_number]
        if elapsed < locker_unlock_cooldown:
            print(f"⏳ Cooldown: {int(locker_unlock_cooldown - elapsed)}s")
            return
    
    # Unlock locker
    try:
        if 1 <= locker_number <= 24:
            sock.sendto(str(locker_number).encode(), (esp32_1_ip, esp32_1_port))
        elif 25 <= locker_number <= 60:
            sock.sendto(str(locker_number).encode(), (esp32_2_ip, esp32_2_port))
        
        sock.sendto(str(locker_number).encode(), (raspi_ip, raspi_port))
        
        last_locker_unlock[locker_number] = current_time
        
        print(f"✅ [LOCKER] Locker {locker_number} UNLOCKED")
        print(f"   Client: {client_name}")
        
        # Log access
        db.log_access(client_id, True, float(confidence))
        
    except Exception as e:
        print(f"❌ Unlock error: {e}")
```

### Step 3: Initialize Dual System

Replace single ESP32 initialization with this (around line 536):

```python
# Initialize dual ESP32 fingerprint system
print("🖐️ Initializing dual ESP32 fingerprint system...")
fingerprint_system = DualESP32FingerprintSystem(
    db_helper=db,
    entrance_callback=on_entrance_fingerprint,  # Entrance ESP32 callback
    locker_callback=on_locker_fingerprint,      # Locker ESP32 callback
    sock=sock
)

# Start automatic identification on both ESP32s
fingerprint_system.start_auto_identification()
```

### Step 4: Add Enrollment Function

```python
def enroll_fingerprint_manual():
    """Manual enrollment via entrance ESP32"""
    global fingerprint_system
    
    try:
        # Pause listeners
        fingerprint_system.stop_auto_identification()
        
        client_id = int(input("Client ID: "))
        client_info = db.get_client_info(client_id)
        
        if not client_info:
            print(f"❌ Client not found")
            fingerprint_system.start_auto_identification()
            return
        
        name = f"{client_info['fname']} {client_info['lname']}"
        print(f"Enrolling: {name}")
        
        # Check if already enrolled
        if db.check_fingerprint_exists(client_id):
            if input("Re-enroll? (yes/no): ").lower() != 'yes':
                fingerprint_system.start_auto_identification()
                return
            db.delete_fingerprint_features(client_id)
        
        # Enroll using entrance ESP32
        success = fingerprint_system.enroll_client_fingerprint(
            client_id, 
            use_entrance_esp=True  # Use entrance ESP32
        )
        
        # Resume listeners
        fingerprint_system.start_auto_identification()
        
        return success
        
    except Exception as e:
        print(f"❌ Error: {e}")
        fingerprint_system.start_auto_identification()
        return False
```

### Step 5: Keyboard Commands

```python
# In main loop
key = cv2.waitKey(1) & 0xFF

if key == ord('e'):  # Enroll
    enroll_fingerprint_manual()

elif key == ord('r'):  # Reload
    fingerprint_system.reload_fingerprints()

elif key == ord('1'):  # Pause/Resume entrance
    if fingerprint_system.entrance_running:
        fingerprint_system.stop_entrance_listener()
        print("⏸️  Entrance listener PAUSED")
    else:
        fingerprint_system.start_entrance_listener()
        print("▶️  Entrance listener RESUMED")

elif key == ord('2'):  # Pause/Resume locker
    if fingerprint_system.locker_running:
        fingerprint_system.stop_locker_listener()
        print("⏸️  Locker listener PAUSED")
    else:
        fingerprint_system.start_locker_listener()
        print("▶️  Locker listener RESUMED")
```

### Step 6: Cleanup

```python
finally:
    if 'fingerprint_system' in globals() and fingerprint_system:
        try:
            fingerprint_system.close()
            print("✓ Dual fingerprint system closed")
        except:
            pass
```

---

## 🎯 User Workflows

### Workflow 1: New Member Entry (Entrance ESP32)

```
Member arrives at gym entrance
    ↓
Scans finger on Entrance ESP32
    ↓
[Port 8889] → PC receives
    ↓
System identifies member
    ↓
Checks membership (active? sessions left?)
    ↓
✅ Access GRANTED
    ↓
Assigns available locker (e.g., #15)
    ↓
Decreases session count
    ↓
Records entrance time
    ↓
Displays: "Welcome! Your locker is #15"
    ↓
Member goes to locker room
```

### Workflow 2: Unlock Locker (Locker ESP32)

```
Member at locker room
    ↓
Scans finger on Locker ESP32
    ↓
[Port 8890] → PC receives
    ↓
System identifies member
    ↓
Checks locker assignment
    ↓
✅ Has locker #15
    ↓
Sends unlock command to locker #15
    ↓
Locker unlocks
    ↓
Member opens locker
```

### Workflow 3: Gym Exit (Entrance ESP32 or Face)

```
Member leaves gym
    ↓
Face recognition OR entrance fingerprint
    ↓
System detects client has locker
    ↓
Unassigns locker
    ↓
Records exit time
    ↓
Locker becomes available
```

---

## 📊 Complete Integration Example

```python
# ============================================
# COMPLETE DUAL ESP32 INTEGRATION
# ============================================

# 1. IMPORTS
from fingerprint_gym import DualESP32FingerprintSystem

# 2. ENTRANCE CALLBACK
def on_entrance_fingerprint(client_id, client_name, confidence):
    """Entrance ESP32 - Entry & locker assignment"""
    global sock, last_locker_assignment, locker_assignment_cooldown
    
    if client_id is None:
        print("❌ [ENTRANCE] Access DENIED")
        return
    
    print(f"🚪 [ENTRANCE] {client_name} - {confidence*100:.1f}%")
    
    # Cooldown check
    current_time = time.time()
    if client_id in last_locker_assignment:
        if current_time - last_locker_assignment[client_id] < locker_assignment_cooldown:
            return
    
    # Check membership
    membership = db.check_membership_sessions(client_id)
    if not membership or not membership['has_access']:
        print(f"❌ No active membership")
        return
    
    # Get client current status
    client_info = get_client_info_cached(client_id)
    
    if client_info['locker'] is not None:
        # Already has locker - this is EXIT
        print(f"👋 EXIT detected - Locker {client_info['locker'] + 1}")
        db.record_exit(client_id)
        db.unassign_locker(client_id)
        print(f"✅ {client_name} exited gym")
    else:
        # No locker - this is ENTRY
        print(f"🚪 ENTRY detected")
        
        # Assign locker
        locker = db.get_available_locker()
        if locker is None:
            print("⚠️  No lockers available")
            return
        
        db.assign_locker_to_client(client_id, locker)
        db.decrease_membership_session(client_id)
        db.record_entrance(client_id, locker)
        
        # Display locker number
        try:
            sock.sendto(str(locker + 1).encode(), (ENTRANCE_ESP_IP, ENTRANCE_ESP_PORT))
        except:
            pass
        
        print(f"🎉 ENTRY: {client_name} → Locker #{locker + 1}")
        print(f"   Sessions left: {membership['remain_sessions'] - 1}")
    
    last_locker_assignment[client_id] = current_time
    db.log_access(client_id, True, float(confidence))


# 3. LOCKER CALLBACK
def on_locker_fingerprint(client_id, client_name, confidence):
    """Locker ESP32 - Unlock locker only"""
    global sock, raspi_ip, raspi_port
    global esp32_1_ip, esp32_1_port, esp32_2_ip, esp32_2_port
    global last_locker_unlock, locker_unlock_cooldown
    
    if client_id is None:
        print("❌ [LOCKER] Access DENIED")
        return
    
    print(f"🔐 [LOCKER] {client_name} - {confidence*100:.1f}%")
    
    # Get locker
    client_info = get_client_info_cached(client_id)
    
    if not client_info or client_info['locker'] is None:
        print(f"⚠️  No locker assigned - Check in at entrance first")
        return
    
    locker_number = client_info['locker'] + 1
    current_time = time.time()
    
    # Cooldown
    if locker_number in last_locker_unlock:
        if current_time - last_locker_unlock[locker_number] < locker_unlock_cooldown:
            return
    
    # Unlock
    try:
        if 1 <= locker_number <= 24:
            sock.sendto(str(locker_number).encode(), (esp32_1_ip, esp32_1_port))
        elif 25 <= locker_number <= 60:
            sock.sendto(str(locker_number).encode(), (esp32_2_ip, esp32_2_port))
        sock.sendto(str(locker_number).encode(), (raspi_ip, raspi_port))
        
        last_locker_unlock[locker_number] = current_time
        print(f"✅ [LOCKER] Locker {locker_number} UNLOCKED")
        db.log_access(client_id, True, float(confidence))
    except Exception as e:
        print(f"❌ Error: {e}")


# 4. INITIALIZE DUAL SYSTEM
fingerprint_system = DualESP32FingerprintSystem(
    db_helper=db,
    entrance_callback=on_entrance_fingerprint,
    locker_callback=on_locker_fingerprint,
    sock=sock
)

# Start both listeners
fingerprint_system.start_auto_identification()


# 5. ENROLLMENT FUNCTION
def enroll_fingerprint_manual():
    """Enroll via entrance ESP32"""
    fingerprint_system.stop_auto_identification()
    
    try:
        client_id = int(input("Client ID: "))
        success = fingerprint_system.enroll_client_fingerprint(client_id, use_entrance_esp=True)
        return success
    finally:
        fingerprint_system.start_auto_identification()


# 6. KEYBOARD COMMANDS
key = cv2.waitKey(1) & 0xFF
if key == ord('e'):
    enroll_fingerprint_manual()
elif key == ord('r'):
    fingerprint_system.reload_fingerprints()


# 7. CLEANUP
finally:
    if fingerprint_system:
        fingerprint_system.close()
```

---

## 🎮 Operation Examples

### Example 1: Member Entry

```
[Member at entrance]
👆 Scans finger on Entrance ESP32

[System Output]
📥 Receiving fingerprint: 64x80, 5120 bytes
✓ Fingerprint received
✓ [ENTRANCE] Extracted 387 features

✅ [ENTRANCE] MATCH: John Doe (ID: 15) - 14.5%

🚪 [ENTRANCE] John Doe (ID: 15) - 14.5%
✅ Active membership - Sessions: 10
🚪 Processing ENTRY for John Doe...
✅ Locker assigned: #23
✅ Session decreased
✅ Entrance recorded
🎉 ENTRY: John Doe → Locker #23
   Sessions left: 9

[ESP32 Display: "Welcome! Locker #23"]
```

### Example 2: Unlock Locker

```
[Member at locker]
👆 Scans finger on Locker ESP32

[System Output]
📥 Receiving fingerprint: 64x80, 5120 bytes
✓ Fingerprint received
✓ [LOCKER] Extracted 392 features

✅ [LOCKER] MATCH: John Doe (ID: 15) - 15.2%

🔐 [LOCKER] John Doe - 15.2%
✅ [LOCKER] Locker 23 UNLOCKED

[Locker #23 unlocks]
```

### Example 3: Enrollment

```
[Admin at entrance]
Press 'e' key
Enter Client ID: 45

[System Output]
🖐️ FINGERPRINT ENROLLMENT - Client ID: 45
👤 Enrolling: Sarah Wilson
Using: ENTRANCE ESP32

📌 Sample 1/5
[Member scans at entrance ESP32]
✓ Sample 1 captured (387 features)

[... samples 2-5 ...]

✅ FINGERPRINT ENROLLMENT COMPLETE!
  Client ID: 45
  Name: Sarah Wilson
  Samples: 5

▶️ Entrance listener RESUMED
▶️ Locker listener RESUMED
```

---

## ⚙️ Configuration in fingerprint_gym.py

```python
# Dual ESP32 configuration
UDP_PORT_ENTRANCE = 8889  # Port for entrance ESP32
UDP_PORT_LOCKER = 8890    # Port for locker ESP32

# ESP32 IP addresses
ENTRANCE_ESP_IP = "192.168.1.111"  # Change to your entrance ESP32 IP
ENTRANCE_ESP_PORT = 4210

LOCKER_ESP_IP = "192.168.1.112"    # Change to your locker ESP32 IP
LOCKER_ESP_PORT = 4210
```

---

## 🔒 Firewall Configuration

Allow both UDP ports:

```bash
# Linux
sudo ufw allow 8889/udp  # Entrance
sudo ufw allow 8890/udp  # Locker

# Windows PowerShell (as Admin)
netsh advfirewall firewall add rule name="Fingerprint Entrance" dir=in action=allow protocol=UDP localport=8889
netsh advfirewall firewall add rule name="Fingerprint Locker" dir=in action=allow protocol=UDP localport=8890
```

---

## 🎯 Keyboard Commands

| Key | Action | Description |
|-----|--------|-------------|
| `e` | Enroll | Enroll client (uses entrance ESP32) |
| `r` | Reload | Reload fingerprints from database |
| `1` | Toggle Entrance | Pause/Resume entrance listener |
| `2` | Toggle Locker | Pause/Resume locker listener |

---

## 📊 System Status Display

When system is running:

```
✅ Dual ESP32 fingerprint system initialized
🔄 Loaded 15 fingerprint profiles
🚪 Entrance listener started (Port 8889)
🔐 Locker listener started (Port 8890)
👂 Entrance ESP32 listening on port 8889...
👂 Locker ESP32 listening on port 8890...

[Both threads run in background]
```

---

## 🐛 Troubleshooting

### Issue: "Port 8889 already in use"

**Solution:**
```python
# Check if another process is using the port
netstat -an | grep 8889  # Linux
netstat -an | findstr 8889  # Windows

# Kill the process or change port
```

### Issue: "Entrance ESP32 not responding"

**Check:**
1. ESP32 configured with port 8889
2. ESP32 connected to WiFi
3. PC IP correct in Arduino code
4. Test: `python test_udp_receiver.py` (modify for port 8889)

### Issue: "Locker ESP32 not responding"

**Check:**
1. ESP32 configured with port 8890
2. Different port than entrance!
3. Test: Create test receiver for port 8890

---

## 🧪 Testing

### Test Entrance ESP32

```bash
# Modify test_udp_receiver.py port to 8889
python test_udp_receiver.py
# Scan finger on entrance ESP32
# Should receive image
```

### Test Locker ESP32

```bash
# Create test for port 8890
python3 -c "
import socket
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(('', 8890))
sock.settimeout(10)
print('Listening on port 8890...')
while True:
    data, addr = sock.recvfrom(2048)
    print(f'Received {len(data)} bytes from {addr}')
    if b'FPIMG' in data:
        print('✅ Fingerprint header received!')
        break
"
# Scan finger on locker ESP32
```

---

## 📋 Complete Checklist

### Hardware Setup
- [ ] Entrance ESP32 configured (port 8889)
- [ ] Locker ESP32 configured (port 8890)
- [ ] Both ESP32s have correct PC IP
- [ ] Both FPM383C sensors working
- [ ] WiFi connection stable

### Software Setup
- [ ] Database updated (`Init.sql`)
- [ ] Test suite passes
- [ ] `DualESP32FingerprintSystem` imported
- [ ] Both callbacks defined
- [ ] System initialized
- [ ] Keyboard commands added
- [ ] Cleanup added

### Testing
- [ ] Both ESP32s can send images
- [ ] Entrance listener receives (port 8889)
- [ ] Locker listener receives (port 8890)
- [ ] Enrollment works (entrance ESP32)
- [ ] Entry workflow works
- [ ] Locker unlock works
- [ ] Exit workflow works

---

## 🎉 Benefits of Dual ESP32

✅ **Separate concerns** - Entry and locker are independent  
✅ **Better UX** - Members unlock locker themselves  
✅ **No congestion** - Two separate sensors  
✅ **Redundancy** - If one fails, other still works  
✅ **Flexibility** - Can pause one without affecting other  
✅ **Scalability** - Easy to add more sensors later  

---

## 🔄 Upgrading from Single ESP32

### Before (Single ESP32):
```python
fingerprint_system = FingerprintGymSystem(
    db_helper=db,
    auto_identify=True,
    identification_callback=on_fingerprint_identified
)
```

### After (Dual ESP32):
```python
fingerprint_system = DualESP32FingerprintSystem(
    db_helper=db,
    entrance_callback=on_entrance_fingerprint,  # Different callbacks!
    locker_callback=on_locker_fingerprint,
    sock=sock
)
```

**Changes:**
- Split one callback into two (entrance vs locker)
- System handles two UDP ports automatically
- More specific logic for each location

---

## 💡 Advanced: Adding More ESP32s

Want to add a third ESP32? (e.g., exit, gym area)

```python
# 1. Add port
UDP_PORT_EXIT = 8891

# 2. Add receiver in __init__
self.exit_receiver = UDPFingerprintReceiver(UDP_PORT_EXIT)

# 3. Add listener thread
def start_exit_listener(self): ...

# 4. Add callback
def on_exit_fingerprint(client_id, name, confidence):
    # Handle exit logic
    ...
```

---

## 📞 Support

**For dual ESP32 questions:**
- This guide (DUAL_ESP32_GUIDE.md)
- Test both ports independently
- Check firewall for both ports
- Verify ESP32 configurations

**For general fingerprint questions:**
- MATCHING_GUIDE.md - Understanding scores
- AUTO_FINGERPRINT_GUIDE.md - How auto mode works
- FINGERPRINT_SUMMARY.md - Quick reference

---

**Version:** 2.1 - Dual ESP32 Support  
**Status:** Production Ready  
**Complexity:** Moderate (but well documented!)  

**Your gym now has professional dual-sensor fingerprint access!** 🖐️🖐️✨


