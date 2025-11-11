# Dual ESP32 Quick Reference Card

## 🎯 Quick Setup

### 1. Update Configuration (1 minute)

Edit `fingerprint_gym.py`:

```python
# Line 17-33: Configure IPs and ports
UDP_PORT_ENTRANCE = 8889
UDP_PORT_LOCKER = 8890

ENTRANCE_ESP_IP = "192.168.1.111"  # ← Your entrance ESP32 IP
LOCKER_ESP_IP = "192.168.1.112"    # ← Your locker ESP32 IP
```

### 2. Update ESP32 Arduino Code

**Entrance ESP32:**
```cpp
const char* pcIP = "YOUR_PC_IP";
const int udpPort = 8889;  // Port 8889
```

**Locker ESP32:**
```cpp
const char* pcIP = "YOUR_PC_IP";
const int udpPort = 8890;  // Port 8890
```

### 3. Copy-Paste to RetinaFaceL.py

**Import:**
```python
from fingerprint_gym import DualESP32FingerprintSystem
```

**Callbacks (add both):**
```python
def on_entrance_fingerprint(client_id, client_name, confidence):
    # Handle entry/exit
    if client_id is None: return
    client_info = get_client_info_cached(client_id)
    if client_info['locker'] is None:
        # ENTRY - assign locker
        locker = db.get_available_locker()
        db.assign_locker_to_client(client_id, locker)
        db.decrease_membership_session(client_id)
        db.record_entrance(client_id, locker)
        print(f"🎉 ENTRY: {client_name} → Locker #{locker + 1}")
    else:
        # EXIT - return locker
        db.record_exit(client_id)
        db.unassign_locker(client_id)
        print(f"👋 EXIT: {client_name}")

def on_locker_fingerprint(client_id, client_name, confidence):
    # Handle locker unlock
    if client_id is None: return
    client_info = get_client_info_cached(client_id)
    if client_info and client_info['locker'] is not None:
        locker = client_info['locker'] + 1
        sock.sendto(str(locker).encode(), (raspi_ip, raspi_port))
        print(f"✅ Locker {locker} unlocked")
```

**Initialize:**
```python
fingerprint_system = DualESP32FingerprintSystem(
    db, on_entrance_fingerprint, on_locker_fingerprint, sock
)
fingerprint_system.start_auto_identification()
```

**Cleanup:**
```python
finally:
    fingerprint_system.close()
```

---

## 📊 Quick Comparison

| Aspect | Entrance ESP32 | Locker ESP32 |
|--------|----------------|--------------|
| **Port** | 8889 | 8890 |
| **Location** | Gym entrance | Locker room |
| **Purpose** | Entry/Exit/Enroll | Unlock only |
| **Actions** | Assign/Unassign locker | Unlock locker |
| **Callback** | `on_entrance_fingerprint` | `on_locker_fingerprint` |
| **Thread** | entrance_listener_loop | locker_listener_loop |

---

## 🎮 Usage Summary

### Members - Normal Operation

| Action | Location | ESP32 | Result |
|--------|----------|-------|--------|
| **First entry** | Entrance | ESP32 #1 | Gets locker #23 |
| **Unlock locker** | Locker room | ESP32 #2 | Locker #23 unlocks |
| **Exit gym** | Entrance | ESP32 #1 | Returns locker #23 |

### Admin - Enrollment

| Action | Key | ESP32 | Process |
|--------|-----|-------|---------|
| **Enroll client** | Press 'e' | ESP32 #1 (entrance) | Scan 5 times |

---

## 🔧 Keyboard Commands

| Key | Action | Description |
|-----|--------|-------------|
| `e` | Enroll | Enroll new client (entrance ESP32) |
| `r` | Reload | Reload database |
| `1` | Toggle | Pause/Resume entrance listener |
| `2` | Toggle | Pause/Resume locker listener |

---

## 🚨 Troubleshooting

### Both ESP32s Not Working?
```bash
# Check firewall
sudo ufw allow 8889/udp
sudo ufw allow 8890/udp
```

### Entrance Works, Locker Doesn't?
- Check locker ESP32 using port 8890
- Verify PC IP in locker Arduino code
- Test: Listen on port 8890 manually

### Locker Works, Entrance Doesn't?
- Check entrance ESP32 using port 8889
- Verify PC IP in entrance Arduino code
- Test with `test_udp_receiver.py`

---

## 💡 Quick Tips

✅ **Use entrance ESP32 for enrollment** (easier access at front desk)  
✅ **Members only need locker ESP32** after initial entry  
✅ **Each ESP32 is independent** - if one fails, other still works  
✅ **Port 8889 = Entry, Port 8890 = Locker** (remember this!)  

---

## 📋 Checklist

- [ ] Entrance ESP32: Port 8889, IP configured
- [ ] Locker ESP32: Port 8890, IP configured  
- [ ] Both UDP ports allowed in firewall
- [ ] `DualESP32FingerprintSystem` imported
- [ ] Both callbacks defined
- [ ] System initialized
- [ ] Auto-identification started
- [ ] Test: Enroll one client
- [ ] Test: Entry at entrance ESP32
- [ ] Test: Unlock at locker ESP32
- [ ] Test: Exit at entrance ESP32

---

## 🎉 Done!

Your system now handles:
- ✅ Two ESP32s simultaneously
- ✅ Separate functions (entry vs unlock)
- ✅ Automatic identification
- ✅ Smart entry/exit detection
- ✅ Professional gym operation

**See `DUAL_ESP32_GUIDE.md` for complete details!**

---

**Version:** 2.1  
**ESP32s:** 2  
**UDP Ports:** 8889 (entrance), 8890 (locker)  
**Threads:** 2 background + 1 main  
**Status:** Production Ready! 🚀

