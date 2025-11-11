# Dual ESP32 Visual Guide

## 🏢 Physical Layout

```
                        GYM BUILDING
┌───────────────────────────────────────────────────────┐
│                                                        │
│  ENTRANCE                                              │
│  ┌──────────────┐                                     │
│  │  ESP32 #1    │  ← Entrance/Enrollment              │
│  │  FPM383C     │  Port 8889                          │
│  │  Sensor      │  IP: 192.168.1.111                  │
│  └──────────────┘                                     │
│         │                                              │
│         │ Member scans here for:                       │
│         │ - First entry (get locker)                   │
│         │ - Exit (return locker)                       │
│         │ - Enrollment (register)                      │
│         ▼                                              │
│  ┌──────────────┐                                     │
│  │   WiFi       │                                     │
│  │   Router     │                                     │
│  └──────┬───────┘                                     │
│         │                                              │
│         ├────────────────────────────┐                │
│         │                            │                │
│  ┌──────┴───────┐          ┌────────┴────────┐       │
│  │  PC/Server   │          │   ESP32 #2      │       │
│  │              │          │   FPM383C       │       │
│  │  Runs:       │          │   Sensor        │       │
│  │  RetinaFaceL │          │                 │       │
│  │              │          │  Port 8890      │       │
│  │  - Thread 1: │          │  IP: .112       │       │
│  │    Entrance  │          └─────────────────┘       │
│  │    Listener  │                   │                │
│  │              │                   │                │
│  │  - Thread 2: │        LOCKER ROOM│                │
│  │    Locker    │         Member scans here to:      │
│  │    Listener  │         - Unlock their locker      │
│  │              │         - Access belongings         │
│  └──────────────┘                                     │
│                                                        │
└───────────────────────────────────────────────────────┘
```

---

## 🔄 Data Flow Diagrams

### Scenario 1: Member Entry (First Visit)

```
┌────────────┐
│ Member     │
│ arrives    │
│ at         │
│ ENTRANCE   │
└──────┬─────┘
       │
       ▼
┌──────────────────┐
│ Scans finger on  │
│ ENTRANCE ESP32   │
│ (FPM383C #1)     │
└────────┬─────────┘
         │ UDP
         │ Port 8889
         ▼
┌────────────────────────────┐
│ PC - Entrance Thread       │
│ (Background, automatic)    │
├────────────────────────────┤
│ 1. Receive UDP image       │
│ 2. Extract features        │
│ 3. Match against DB        │
│ 4. Identify: John Doe      │
│ 5. Call entrance_callback  │
└────────┬───────────────────┘
         │
         ▼
┌────────────────────────────┐
│ on_entrance_fingerprint()  │
├────────────────────────────┤
│ • Check membership ✓       │
│ • Has sessions ✓           │
│ • No locker yet            │
│ • → This is ENTRY          │
│                            │
│ Actions:                   │
│ 1. Find available locker   │
│    → Locker #23            │
│ 2. Assign to John          │
│ 3. Decrease session (10→9) │
│ 4. Record entrance         │
│ 5. Send to ESP32           │
└────────┬───────────────────┘
         │
         ▼
┌────────────────────────────┐
│ ESP32 Display:             │
│ "Welcome John!"            │
│ "Your locker: #23"         │
└────────────────────────────┘
         │
         ▼
┌────────────────────────────┐
│ Member goes to locker room │
└────────────────────────────┘
```

### Scenario 2: Unlock Locker

```
┌────────────┐
│ Member at  │
│ LOCKER     │
│ ROOM       │
└──────┬─────┘
       │
       ▼
┌──────────────────┐
│ Scans finger on  │
│ LOCKER ESP32     │
│ (FPM383C #2)     │
└────────┬─────────┘
         │ UDP
         │ Port 8890
         ▼
┌────────────────────────────┐
│ PC - Locker Thread         │
│ (Background, automatic)    │
├────────────────────────────┤
│ 1. Receive UDP image       │
│ 2. Extract features        │
│ 3. Match against DB        │
│ 4. Identify: John Doe      │
│ 5. Call locker_callback    │
└────────┬───────────────────┘
         │
         ▼
┌────────────────────────────┐
│ on_locker_fingerprint()    │
├────────────────────────────┤
│ • Identified: John Doe     │
│ • Check locker: #23 ✓      │
│ • Check cooldown ✓         │
│                            │
│ Actions:                   │
│ 1. Send unlock to locker#23│
│ 2. Update last_unlock      │
│ 3. Log access              │
└────────┬───────────────────┘
         │
         ▼
┌────────────────────────────┐
│ Locker #23 unlocks         │
│ (ESP32 controller)         │
└────────┬───────────────────┘
         │
         ▼
┌────────────────────────────┐
│ Member opens locker        │
│ Gets belongings            │
└────────────────────────────┘
```

### Scenario 3: Member Exit

```
┌────────────┐
│ Member     │
│ leaving    │
│ gym        │
└──────┬─────┘
       │
       ▼
┌──────────────────┐
│ Scans finger on  │
│ ENTRANCE ESP32   │
│ (same as entry)  │
└────────┬─────────┘
         │ UDP
         │ Port 8889
         ▼
┌────────────────────────────┐
│ PC - Entrance Thread       │
├────────────────────────────┤
│ 1. Receive & identify      │
│ 2. Identify: John Doe      │
│ 3. Call entrance_callback  │
└────────┬───────────────────┘
         │
         ▼
┌────────────────────────────┐
│ on_entrance_fingerprint()  │
├────────────────────────────┤
│ • John has locker #23      │
│ • → This is EXIT           │
│                            │
│ Actions:                   │
│ 1. Record exit time        │
│ 2. Unassign locker #23     │
│ 3. Locker now available    │
│ 4. Display sessions left   │
└────────┬───────────────────┘
         │
         ▼
┌────────────────────────────┐
│ ESP32 Display:             │
│ "Goodbye John!"            │
│ "Sessions left: 9"         │
└────────────────────────────┘
```

---

## 🧵 Thread Architecture

```
┌────────────────────────────────────────────────────────┐
│                    RetinaFaceL.py                       │
├────────────────────────────────────────────────────────┤
│                                                         │
│  Main Thread                                            │
│  ┌─────────────────────┐                               │
│  │ Face Recognition    │                               │
│  │ Camera Processing   │                               │
│  │ Display Management  │                               │
│  └─────────────────────┘                               │
│                                                         │
│  Background Thread 1         Background Thread 2        │
│  ┌─────────────────────┐    ┌──────────────────────┐  │
│  │ Entrance Listener   │    │ Locker Listener      │  │
│  │                     │    │                      │  │
│  │ Port: 8889          │    │ Port: 8890           │  │
│  │                     │    │                      │  │
│  │ While True:         │    │ While True:          │  │
│  │   Wait UDP          │    │   Wait UDP           │  │
│  │   Extract           │    │   Extract            │  │
│  │   Match             │    │   Match              │  │
│  │   Callback ────────▶│    │   Callback ─────────▶│  │
│  └─────────────────────┘    └──────────────────────┘  │
│           │                            │                │
│           ▼                            ▼                │
│  on_entrance_fingerprint    on_locker_fingerprint      │
│  • Entry/Exit               • Unlock locker            │
│  • Locker assign            • Access control           │
│  • Session manage                                      │
└────────────────────────────────────────────────────────┘
```

---

## 📊 Port and IP Summary

| Device | IP Address | UDP Port | Purpose | Location |
|--------|------------|----------|---------|----------|
| **Entrance ESP32** | 192.168.1.111 | 8889 | Entry/Exit/Enroll | Gym entrance |
| **Locker ESP32** | 192.168.1.112 | 8890 | Unlock locker | Locker room |
| **PC/Server** | 192.168.1.104 | Listens on both | Processing | Server room |

---

## 🎯 Decision Tree

```
Fingerprint Received
        │
        ├── Port 8889? ──────────┐
        │                        │
        │                        ▼
        │               [ENTRANCE THREAD]
        │                        │
        │                   Identify
        │                        │
        │                   Get client
        │                        │
        │                 Has locker?
        │                   ┌────┴────┐
        │                  YES       NO
        │                   │         │
        │                   ▼         ▼
        │                 EXIT      ENTRY
        │                   │         │
        │            Unassign   Assign locker
        │            Record    Decrease session
        │            exit      Record entrance
        │                   
        │
        └── Port 8890? ──────────┐
                                 │
                                 ▼
                        [LOCKER THREAD]
                                 │
                            Identify
                                 │
                            Get locker
                                 │
                          Has locker?
                            ┌────┴────┐
                           YES       NO
                            │         │
                            ▼         ▼
                      Unlock    Show error
                      locker    (check in first)
```

---

## ✨ Summary

### What You Get:

**Two independent systems:**
1. **Entrance** - Smart entry/exit detection + enrollment
2. **Locker** - Simple unlock

**Automatic operation:**
- No keyboard needed
- Background threads handle everything
- Separate callbacks for different logic

**Clean separation:**
- Entry logic separate from unlock logic
- Each ESP32 has specific purpose
- Easy to maintain and debug

---

**See also:**
- `DUAL_ESP32_GUIDE.md` - This file (complete guide)
- `AUTO_FINGERPRINT_GUIDE.md` - How auto mode works
- `QUICK_INTEGRATION.md` - Integration steps

**Your gym is now enterprise-grade!** 🏋️✨


