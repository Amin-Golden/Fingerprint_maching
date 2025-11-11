#!/usr/bin/env python3
"""
Test Script for Fingerprint Gym Integration
Tests database and fingerprint functionality
"""

import sys
from db_helper import DatabaseHelper
from fingerprint_gym import FingerprintGymSystem

def test_database_connection():
    """Test database connection"""
    print("="*60)
    print("TEST 1: Database Connection")
    print("="*60)
    
    try:
        db = DatabaseHelper(
            host='192.168.1.104',  # Change to your database IP
            database='gym-db',
            user='postgres',
            password='123456',
            port=5432
        )
        print("✅ Database connected successfully")
        return db
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return None

def test_fingerprint_table(db):
    """Test if fingerprint_features table exists"""
    print("\n" + "="*60)
    print("TEST 2: Fingerprint Table Check")
    print("="*60)
    
    try:
        # Check if table exists
        connection = db.get_connection_with_timeout(timeout=3.0)
        if connection is None:
            print("❌ Could not get database connection")
            return False
        
        cursor = connection.cursor()
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public' 
            AND table_name = 'fingerprint_features'
        """)
        result = cursor.fetchone()
        cursor.close()
        db.return_connection(connection)
        
        if result:
            print("✅ fingerprint_features table exists")
            return True
        else:
            print("❌ fingerprint_features table NOT found")
            print("   Please run: psql -U postgres -d gym-db -f Init.sql")
            return False
    except Exception as e:
        print(f"❌ Table check failed: {e}")
        return False

def test_fingerprint_methods(db):
    """Test fingerprint database methods"""
    print("\n" + "="*60)
    print("TEST 3: Fingerprint Database Methods")
    print("="*60)
    
    try:
        # Test check method
        exists = db.check_fingerprint_exists(999)  # Non-existent client
        print(f"✅ check_fingerprint_exists() works (result: {exists})")
        
        # Test get all
        all_fingerprints = db.get_all_fingerprint_features()
        print(f"✅ get_all_fingerprint_features() works ({len(all_fingerprints)} clients)")
        
        return True
    except Exception as e:
        print(f"❌ Method test failed: {e}")
        return False

def test_udp_receiver():
    """Test UDP receiver initialization"""
    print("\n" + "="*60)
    print("TEST 4: UDP Receiver")
    print("="*60)
    
    try:
        from fingerprint_gym import UDPFingerprintReceiver
        receiver = UDPFingerprintReceiver(port=8889)
        print("✅ UDP receiver initialized successfully")
        print("   Listening on port 8889")
        receiver.close()
        return True
    except Exception as e:
        print(f"❌ UDP receiver failed: {e}")
        return False

def test_fingerprint_processor():
    """Test fingerprint processor"""
    print("\n" + "="*60)
    print("TEST 5: Fingerprint Processor")
    print("="*60)
    
    try:
        from fingerprint_gym import FingerprintProcessor
        processor = FingerprintProcessor()
        print("✅ Fingerprint processor initialized")
        
        # Create test image
        import numpy as np
        test_image = np.random.randint(0, 255, (80, 64), dtype=np.uint8)
        
        # Test preprocessing
        processed = processor.preprocess_image(test_image)
        print("✅ Image preprocessing works")
        
        return True
    except Exception as e:
        print(f"❌ Processor test failed: {e}")
        return False

def test_full_system(db):
    """Test full fingerprint system"""
    print("\n" + "="*60)
    print("TEST 6: Complete Fingerprint System")
    print("="*60)
    
    try:
        system = FingerprintGymSystem(db)
        print("✅ FingerprintGymSystem initialized")
        print(f"   Loaded {len(system.registered_fingerprints)} fingerprint profiles")
        system.close()
        return True
    except Exception as e:
        print(f"❌ System initialization failed: {e}")
        return False

def show_enrolled_clients(db):
    """Show clients with fingerprints enrolled"""
    print("\n" + "="*60)
    print("ENROLLED CLIENTS")
    print("="*60)
    
    try:
        connection = db.get_connection_with_timeout(timeout=3.0)
        if connection is None:
            print("❌ Could not get database connection")
            return
        
        cursor = connection.cursor()
        cursor.execute("""
            SELECT c.id, c.fname, c.lname, COUNT(ff.id) as sample_count
            FROM clients c
            LEFT JOIN fingerprint_features ff ON c.id = ff.client_id
            WHERE ff.id IS NOT NULL
            GROUP BY c.id, c.fname, c.lname
            ORDER BY c.id
        """)
        
        results = cursor.fetchall()
        cursor.close()
        db.return_connection(connection)
        
        if results:
            print(f"\nFound {len(results)} clients with fingerprints:\n")
            print(f"{'ID':<5} {'Name':<30} {'Samples':<10}")
            print("-" * 60)
            for row in results:
                client_id, fname, lname, count = row
                print(f"{client_id:<5} {fname} {lname:<28} {count:<10}")
        else:
            print("\nNo clients have enrolled fingerprints yet.")
            print("\nTo enroll:")
            print("  1. Run RetinaFaceL.py")
            print("  2. Press 'e' key")
            print("  3. Enter client ID")
            print("  4. Scan finger 5 times")
        
    except Exception as e:
        print(f"❌ Error: {e}")

def main():
    """Run all tests"""
    print("""
╔════════════════════════════════════════════════════════════╗
║     Fingerprint Gym System - Test Suite                    ║
╚════════════════════════════════════════════════════════════╝
    """)
    
    # Test database connection
    db = test_database_connection()
    if db is None:
        print("\n❌ Cannot proceed without database connection")
        print("   Please check your database settings")
        return False
    
    # Run tests
    tests_passed = 0
    tests_total = 6
    
    if test_fingerprint_table(db):
        tests_passed += 1
    
    if test_fingerprint_methods(db):
        tests_passed += 1
    
    if test_udp_receiver():
        tests_passed += 1
    
    if test_fingerprint_processor():
        tests_passed += 1
    
    if test_full_system(db):
        tests_passed += 1
    
    tests_passed += 1  # Database connection already succeeded
    
    # Show enrolled clients
    show_enrolled_clients(db)
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    print(f"Tests passed: {tests_passed}/{tests_total}")
    
    if tests_passed == tests_total:
        print("\n✅ ALL TESTS PASSED!")
        print("\nYour fingerprint system is ready to use!")
        print("\nNext steps:")
        print("  1. Integrate into RetinaFaceL.py (see FINGERPRINT_INTEGRATION_GUIDE.md)")
        print("  2. Run RetinaFaceL.py")
        print("  3. Press 'e' to enroll clients")
        print("  4. Press 'f' to identify fingerprints")
    else:
        print(f"\n⚠️  {tests_total - tests_passed} TEST(S) FAILED")
        print("\nPlease fix the issues above before proceeding.")
    
    # Cleanup
    db.close_all_connections()
    
    return tests_passed == tests_total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

