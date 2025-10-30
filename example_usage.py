#!/usr/bin/env python3
"""
Example Usage - Programmatic API Usage
Demonstrates how to use the fingerprint system without the interactive menu
"""

from fingerprint_receiver import (
    FingerprintSystem,
    FingerprintDatabase,
    FingerprintProcessor,
    UDPFingerprintReceiver
)
import time

def example_basic_enrollment():
    """Example 1: Basic enrollment"""
    print("\n" + "="*60)
    print("EXAMPLE 1: Basic Enrollment")
    print("="*60)
    
    system = FingerprintSystem()
    
    # Enroll a person
    person_id = system.enroll_person("Alice Smith")
    
    if person_id:
        print(f"✓ Successfully enrolled Alice with ID: {person_id}")
    
    system.close()


def example_batch_enrollment():
    """Example 2: Enroll multiple people"""
    print("\n" + "="*60)
    print("EXAMPLE 2: Batch Enrollment")
    print("="*60)
    
    system = FingerprintSystem()
    
    people = ["Bob Johnson", "Carol Williams", "David Brown"]
    
    for name in people:
        print(f"\n--- Enrolling {name} ---")
        person_id = system.enroll_person(name)
        if person_id:
            print(f"✓ {name} enrolled with ID: {person_id}")
        time.sleep(2)  # Brief pause between enrollments
    
    system.close()


def example_continuous_identification():
    """Example 3: Continuous identification mode"""
    print("\n" + "="*60)
    print("EXAMPLE 3: Continuous Identification")
    print("="*60)
    print("Running continuous identification for 5 minutes...")
    print("Press Ctrl+C to stop")
    
    system = FingerprintSystem()
    
    start_time = time.time()
    duration = 300  # 5 minutes
    
    try:
        while time.time() - start_time < duration:
            result = system.identify_fingerprint()
            
            if result:
                person_match, score = result
                person_id, person_info = person_match
                print(f"\n✅ Identified: {person_info['name']} (ID: {person_id})")
                print(f"   Confidence: {score*100:.1f}%")
            else:
                print("\n❌ Unknown fingerprint")
            
            time.sleep(3)  # Wait before next identification
    
    except KeyboardInterrupt:
        print("\n⚠️  Stopped by user")
    
    system.close()


def example_database_operations():
    """Example 4: Database operations"""
    print("\n" + "="*60)
    print("EXAMPLE 4: Database Operations")
    print("="*60)
    
    db = FingerprintDatabase()
    
    # List all persons
    print("\nEnrolled persons:")
    persons = db.get_all_persons()
    for person_id, name, sample_count in persons:
        print(f"  ID: {person_id}, Name: {name}, Samples: {sample_count}")
    
    print(f"\nTotal persons in database: {len(persons)}")
    
    # Get specific person details
    if persons:
        first_person_id = persons[0][0]
        person_info = db.persons[first_person_id]
        print(f"\nDetails for person {first_person_id}:")
        print(f"  Name: {person_info['name']}")
        print(f"  Enrolled at: {person_info['enrolled_at']}")
        print(f"  Fingerprint samples: {len(person_info['fingerprints'])}")


def example_custom_receiver():
    """Example 5: Custom UDP receiver usage"""
    print("\n" + "="*60)
    print("EXAMPLE 5: Custom UDP Receiver")
    print("="*60)
    
    receiver = UDPFingerprintReceiver(port=8889)
    processor = FingerprintProcessor()
    
    print("Receiving 3 fingerprint images...")
    
    for i in range(3):
        print(f"\n--- Image {i+1}/3 ---")
        
        # Receive image
        image = receiver.receive_image(timeout=30)
        
        if image is not None:
            # Process image
            features = processor.extract_features(image)
            
            if features:
                print(f"✓ Extracted {len(features['descriptors'])} features")
                
                # Save image
                import cv2
                cv2.imwrite(f"custom_scan_{i+1}.png", image)
                print(f"✓ Saved as custom_scan_{i+1}.png")
            else:
                print("✗ Failed to extract features")
        else:
            print("✗ Failed to receive image")
    
    receiver.close()


def example_feature_matching():
    """Example 6: Manual feature matching"""
    print("\n" + "="*60)
    print("EXAMPLE 6: Manual Feature Matching")
    print("="*60)
    
    receiver = UDPFingerprintReceiver(port=8889)
    processor = FingerprintProcessor()
    
    print("Scan two fingerprints to compare...")
    
    # Get first fingerprint
    print("\n1️⃣  Scan first fingerprint...")
    image1 = receiver.receive_image()
    if image1 is None:
        print("✗ Failed to receive first image")
        receiver.close()
        return
    
    features1 = processor.extract_features(image1)
    print(f"✓ First fingerprint: {len(features1['descriptors'])} features")
    
    time.sleep(2)
    
    # Get second fingerprint
    print("\n2️⃣  Scan second fingerprint...")
    image2 = receiver.receive_image()
    if image2 is None:
        print("✗ Failed to receive second image")
        receiver.close()
        return
    
    features2 = processor.extract_features(image2)
    print(f"✓ Second fingerprint: {len(features2['descriptors'])} features")
    
    # Compare
    score = processor.match_fingerprints(features1, features2)
    
    print(f"\n📊 Match Score: {score*100:.1f}%")
    
    if score >= 0.75:
        print("✅ Fingerprints MATCH (same person)")
    else:
        print("❌ Fingerprints DO NOT match (different persons)")
    
    receiver.close()


def example_enrollment_with_validation():
    """Example 7: Enrollment with custom validation"""
    print("\n" + "="*60)
    print("EXAMPLE 7: Enrollment with Quality Check")
    print("="*60)
    
    receiver = UDPFingerprintReceiver(port=8889)
    processor = FingerprintProcessor()
    db = FingerprintDatabase()
    
    name = "Eve Davis"
    print(f"Enrolling {name} with quality validation...")
    
    fingerprints = []
    MIN_FEATURES = 100  # Minimum features required
    
    for i in range(5):
        print(f"\n📌 Sample {i+1}/5")
        
        # Receive image
        image = receiver.receive_image()
        if image is None:
            print("✗ Failed to receive image")
            continue
        
        # Extract features
        features = processor.extract_features(image)
        
        if features is None:
            print("✗ No features extracted - scan again")
            continue
        
        feature_count = len(features['descriptors'])
        print(f"   Features extracted: {feature_count}")
        
        # Quality check
        if feature_count < MIN_FEATURES:
            print(f"   ⚠️  Quality too low (need {MIN_FEATURES}+) - scan again")
            continue
        
        fingerprints.append(features)
        print(f"   ✓ Good quality sample accepted")
        
        if i < 4:
            time.sleep(2)
    
    if len(fingerprints) >= 3:
        person_id = db.add_person(name, fingerprints)
        print(f"\n✓ {name} enrolled successfully with {len(fingerprints)} samples")
        print(f"  Person ID: {person_id}")
    else:
        print(f"\n✗ Not enough quality samples ({len(fingerprints)}/5)")
    
    receiver.close()


def main():
    """Run examples"""
    print("""
╔════════════════════════════════════════════════════════════╗
║         Fingerprint System - Example Usage                 ║
╚════════════════════════════════════════════════════════════╝
    """)
    
    examples = [
        ("1", "Basic Enrollment", example_basic_enrollment),
        ("2", "Batch Enrollment", example_batch_enrollment),
        ("3", "Continuous Identification", example_continuous_identification),
        ("4", "Database Operations", example_database_operations),
        ("5", "Custom UDP Receiver", example_custom_receiver),
        ("6", "Feature Matching", example_feature_matching),
        ("7", "Enrollment with Validation", example_enrollment_with_validation),
    ]
    
    print("Available examples:")
    for num, title, _ in examples:
        print(f"  {num}. {title}")
    print()
    
    choice = input("Select example to run (1-7): ").strip()
    
    for num, title, func in examples:
        if choice == num:
            try:
                func()
            except KeyboardInterrupt:
                print("\n⚠️  Interrupted by user")
            except Exception as e:
                print(f"\n✗ Error: {e}")
                import traceback
                traceback.print_exc()
            return
    
    print("Invalid choice")


if __name__ == "__main__":
    main()

