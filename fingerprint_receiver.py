#!/usr/bin/env python3
"""
Fingerprint UDP Receiver and Recognition System
Receives fingerprint images from FPM383C sensor over UDP
Enrolls 5 fingerprints per person and performs identification
"""

import socket
import struct
import numpy as np
import cv2
import pickle
import os
import time
from datetime import datetime
from pathlib import Path
import json

# Configuration
UDP_PORT = 8889
IMAGE_WIDTH = 64
IMAGE_HEIGHT = 80
IMAGE_SIZE = IMAGE_WIDTH * IMAGE_HEIGHT  # 5120 bytes
EXPECTED_MARKER = b"FPIMG\0\0\0"
END_MARKER = b"FPIMGEND"

# Storage paths
DATA_DIR = Path("fingerprint_data")
ENROLLED_DIR = DATA_DIR / "enrolled"
SAMPLES_DIR = DATA_DIR / "samples"
DATABASE_FILE = DATA_DIR / "fingerprint_db.pkl"
CONFIG_FILE = DATA_DIR / "config.json"

# Fingerprint matching parameters
FINGERPRINTS_PER_PERSON = 5
MATCH_THRESHOLD = 0.12  # Similarity threshold for matching (0-1) - Adjusted for realistic SIFT/ORB matching


class FingerprintDatabase:
    """Manages enrolled fingerprints and person information"""
    
    def __init__(self):
        self.persons = {}  # person_id -> {'name': str, 'fingerprints': [features]}
        self.next_person_id = 1
        self.load()
    
    def load(self):
        """Load database from disk"""
        if DATABASE_FILE.exists():
            with open(DATABASE_FILE, 'rb') as f:
                data = pickle.load(f)
                self.persons = data.get('persons', {})
                self.next_person_id = data.get('next_person_id', 1)
            print(f"✓ Loaded database with {len(self.persons)} persons")
        else:
            print("✓ Created new database")
    
    def save(self):
        """Save database to disk"""
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(DATABASE_FILE, 'wb') as f:
            pickle.dump({
                'persons': self.persons,
                'next_person_id': self.next_person_id
            }, f)
        print(f"✓ Saved database ({len(self.persons)} persons)")
    
    def add_person(self, name: str, fingerprints: list):
        """Add new person with their fingerprints"""
        person_id = self.next_person_id
        self.persons[person_id] = {
            'name': name,
            'fingerprints': fingerprints,
            'enrolled_at': datetime.now().isoformat()
        }
        self.next_person_id += 1
        self.save()
        return person_id
    
    def get_all_persons(self):
        """Get list of all enrolled persons"""
        return [(pid, info['name'], len(info['fingerprints'])) 
                for pid, info in self.persons.items()]
    
    def delete_person(self, person_id: int):
        """Delete a person from database"""
        if person_id in self.persons:
            del self.persons[person_id]
            self.save()
            return True
        return False


class FingerprintProcessor:
    """Processes fingerprint images and extracts features"""
    
    def __init__(self):
        # Initialize ORB detector for feature extraction
        self.orb = cv2.ORB_create(nfeatures=500)
        # Initialize SIFT for more robust matching (if available)
        try:
            self.sift = cv2.SIFT_create()
            self.use_sift = True
            print("✓ Using SIFT for feature extraction")
        except:
            self.use_sift = False
            print("✓ Using ORB for feature extraction")
    
    def preprocess_image(self, image: np.ndarray):
        """Preprocess fingerprint image"""
        # Enhance contrast
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(4, 4))
        enhanced = clahe.apply(image)
        
        # Denoise
        denoised = cv2.fastNlMeansDenoising(enhanced, None, h=10)
        
        # Normalize
        normalized = cv2.normalize(denoised, None, 0, 255, cv2.NORM_MINMAX)
        
        return normalized
    
    def extract_features(self, image: np.ndarray):
        """Extract features from fingerprint image"""
        # Preprocess
        processed = self.preprocess_image(image)
        
        # Extract keypoints and descriptors
        if self.use_sift:
            keypoints, descriptors = self.sift.detectAndCompute(processed, None)
        else:
            keypoints, descriptors = self.orb.detectAndCompute(processed, None)
        
        if descriptors is None:
            return None
        
        return {
            'descriptors': descriptors,
            'keypoints': [(kp.pt, kp.size, kp.angle) for kp in keypoints],
            'image_shape': image.shape,
            'processed_image': processed
        }
    
    def match_fingerprints(self, features1, features2):
        """
        Match two fingerprints and return similarity score (0-1)
        Higher score = better match
        """
        if features1 is None or features2 is None:
            return 0.0
        
        desc1 = features1['descriptors']
        desc2 = features2['descriptors']
        
        if desc1 is None or desc2 is None or len(desc1) < 2 or len(desc2) < 2:
            return 0.0
        
        # Use BFMatcher for matching
        if self.use_sift:
            bf = cv2.BFMatcher(cv2.NORM_L2, crossCheck=False)
        else:
            bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
        
        try:
            # KNN matching
            matches = bf.knnMatch(desc1, desc2, k=2)
            
            # Apply ratio test (Lowe's ratio test)
            good_matches = []
            for match_pair in matches:
                if len(match_pair) == 2:
                    m, n = match_pair
                    if m.distance < 0.75 * n.distance:
                        good_matches.append(m)
            
            # Calculate similarity score with improved normalization
            # Use average of descriptor counts for more balanced scoring
            if len(desc1) > 0 and len(desc2) > 0:
                avg_descriptors = (len(desc1) + len(desc2)) / 2.0
                score = len(good_matches) / avg_descriptors
                
                # Boost score slightly if we have many good matches (indicates strong match)
                if len(good_matches) > 20:
                    score = score * 1.1  # 10% boost for strong matches
                
                return min(score, 1.0)
            else:
                return 0.0
                
        except Exception as e:
            print(f"✗ Matching error: {e}")
            return 0.0
    
    def visualize_fingerprint(self, image: np.ndarray, features=None):
        """Create visualization of fingerprint with features"""
        # Convert to color for visualization
        vis_image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        
        if features:
            # Draw keypoints
            keypoints = [cv2.KeyPoint(pt[0], pt[1], size, angle) 
                        for pt, size, angle in features['keypoints']]
            vis_image = cv2.drawKeypoints(vis_image, keypoints, None, 
                                         color=(0, 255, 0), 
                                         flags=cv2.DRAW_MATCHES_FLAGS_DRAW_RICH_KEYPOINTS)
        
        return vis_image


class UDPFingerprintReceiver:
    """Receives fingerprint images over UDP"""
    
    def __init__(self, port=UDP_PORT):
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(('', port))
        self.sock.settimeout(1.0)  # 1 second timeout
        print(f"✓ UDP receiver listening on port {port}")
    
    def receive_image(self, timeout=30.0):
        """
        Receive a complete fingerprint image
        Returns: numpy array of image or None if timeout/error
        """
        print("\n⏳ Waiting for fingerprint image...")
        start_time = time.time()
        
        header_received = False
        image_data = bytearray()
        expected_size = IMAGE_SIZE
        
        while time.time() - start_time < timeout:
            try:
                data, addr = self.sock.recvfrom(2048)
                
                # Check for header
                if not header_received and data[:8] == EXPECTED_MARKER:
                    # Parse header
                    if len(data) >= 20:
                        width, height, size, timestamp = struct.unpack('<HHI I', data[8:20])
                        print(f"📥 Receiving image: {width}x{height}, {size} bytes")
                        header_received = True
                        expected_size = size
                    continue
                
                # Check for end marker
                if data == END_MARKER:
                    if len(image_data) == expected_size:
                        print(f"✓ Image received successfully ({len(image_data)} bytes)")
                        # Convert to numpy array
                        img_array = np.frombuffer(image_data, dtype=np.uint8)
                        img_array = img_array.reshape((IMAGE_HEIGHT, IMAGE_WIDTH))
                        return img_array
                    else:
                        print(f"✗ Size mismatch: got {len(image_data)}, expected {expected_size}")
                        return None
                
                # Accumulate image data
                if header_received:
                    image_data.extend(data)
                    progress = len(image_data) / expected_size * 100
                    print(f"  Progress: {len(image_data)}/{expected_size} bytes ({progress:.1f}%)", end='\r')
            
            except socket.timeout:
                continue
            except Exception as e:
                print(f"✗ Error receiving data: {e}")
                return None
        
        print("\n✗ Timeout waiting for image")
        return None
    
    def close(self):
        """Close the socket"""
        self.sock.close()


class FingerprintSystem:
    """Main system for enrollment and identification"""
    
    def __init__(self):
        self.receiver = UDPFingerprintReceiver()
        self.processor = FingerprintProcessor()
        self.database = FingerprintDatabase()
        
        # Create directories
        ENROLLED_DIR.mkdir(parents=True, exist_ok=True)
        SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    
    def enroll_person(self, name: str):
        """Enroll a new person with 5 fingerprint samples"""
        print(f"\n{'='*60}")
        print(f"👤 ENROLLING NEW PERSON: {name}")
        print(f"{'='*60}")
        print(f"Please scan {FINGERPRINTS_PER_PERSON} fingerprint samples...")
        
        fingerprints = []
        images = []
        
        for i in range(FINGERPRINTS_PER_PERSON):
            print(f"\n📌 Sample {i+1}/{FINGERPRINTS_PER_PERSON}")
            
            # Receive image
            image = self.receiver.receive_image()
            if image is None:
                print(f"✗ Failed to receive sample {i+1}")
                if i > 0:
                    print("Using partial enrollment data...")
                    break
                else:
                    return None
            
            # Extract features
            print("🔍 Extracting features...")
            features = self.processor.extract_features(image)
            
            if features is None:
                print(f"✗ Failed to extract features from sample {i+1}")
                continue
            
            fingerprints.append(features)
            images.append(image)
            
            # Save sample image
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            sample_path = SAMPLES_DIR / f"{name}_{timestamp}_sample{i+1}.png"
            cv2.imwrite(str(sample_path), image)
            
            # Show preview
            self._display_fingerprint(image, features, f"Sample {i+1}/{FINGERPRINTS_PER_PERSON}")
            
            print(f"✓ Sample {i+1} captured ({len(features['descriptors'])} features)")
            
            if i < FINGERPRINTS_PER_PERSON - 1:
                print("   Remove and place finger again...")
                time.sleep(2)
        
        if len(fingerprints) < 2:
            print("✗ Not enough valid samples for enrollment")
            return None
        
        # Add to database
        person_id = self.database.add_person(name, fingerprints)
        
        # Save enrolled fingerprint visualization
        enrolled_path = ENROLLED_DIR / f"person_{person_id}_{name}.png"
        combined_vis = self._create_enrollment_visualization(images, name)
        cv2.imwrite(str(enrolled_path), combined_vis)
        
        print(f"\n{'='*60}")
        print(f"✓ ENROLLMENT COMPLETE!")
        print(f"  Person ID: {person_id}")
        print(f"  Name: {name}")
        print(f"  Samples: {len(fingerprints)}")
        print(f"{'='*60}")
        
        return person_id
    
    def identify_fingerprint(self):
        """Identify a fingerprint against enrolled database"""
        print(f"\n{'='*60}")
        print("🔍 FINGERPRINT IDENTIFICATION")
        print(f"{'='*60}")
        
        if not self.database.persons:
            print("✗ No persons enrolled in database")
            return None
        
        print(f"Database: {len(self.database.persons)} persons enrolled")
        print("Please scan fingerprint to identify...")
        
        # Receive image
        image = self.receiver.receive_image()
        if image is None:
            print("✗ Failed to receive fingerprint")
            return None
        
        # Extract features
        print("🔍 Extracting features...")
        features = self.processor.extract_features(image)
        
        if features is None:
            print("✗ Failed to extract features")
            return None
        
        print(f"✓ Extracted {len(features['descriptors'])} features")
        
        # Match against database
        print("\n🔎 Searching database...")
        best_match = None
        best_score = 0.0
        
        for person_id, person_info in self.database.persons.items():
            print(f"  Checking {person_info['name']}...", end=' ')
            
            # Compare with all fingerprints of this person
            scores = []
            for enrolled_fp in person_info['fingerprints']:
                score = self.processor.match_fingerprints(features, enrolled_fp)
                scores.append(score)
            
            # Use average score of top 3 matches
            scores.sort(reverse=True)
            avg_score = np.mean(scores[:3]) if len(scores) >= 3 else np.mean(scores)
            
            # Show detailed scores
            print(f"scores: {[f'{s:.3f}' for s in scores[:3]]} → avg: {avg_score:.3f} ({avg_score*100:.1f}%)")
            
            if avg_score > best_score:
                best_score = avg_score
                best_match = (person_id, person_info)
        
        # Display result
        print(f"\n{'='*60}")
        if best_score >= MATCH_THRESHOLD:
            print("✅ MATCH FOUND!")
            print(f"  Person ID: {best_match[0]}")
            print(f"  Name: {best_match[1]['name']}")
            print(f"  Confidence: {best_score*100:.1f}%")
            print(f"  Enrolled: {best_match[1]['enrolled_at']}")
            
            # Save identification result
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            result_path = SAMPLES_DIR / f"identified_{best_match[1]['name']}_{timestamp}.png"
            vis_image = self.processor.visualize_fingerprint(image, features)
            cv2.imwrite(str(result_path), vis_image)
            
        else:
            print("❌ NO MATCH FOUND")
            print(f"  Best score: {best_score*100:.1f}%")
            print(f"  Threshold: {MATCH_THRESHOLD*100:.1f}%")
            print("  This fingerprint is not in the database")
            
            # Save unknown fingerprint
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            unknown_path = SAMPLES_DIR / f"unknown_{timestamp}.png"
            cv2.imwrite(str(unknown_path), image)
        
        print(f"{'='*60}")
        
        # Display fingerprint
        self._display_fingerprint(image, features, "Identification Scan")
        
        return (best_match, best_score) if best_score >= MATCH_THRESHOLD else None
    
    def _display_fingerprint(self, image, features=None, title="Fingerprint"):
        """Display fingerprint image with features"""
        vis_image = self.processor.visualize_fingerprint(image, features)
        
        # Resize for better viewing (scale up)
        scale = 4
        display_img = cv2.resize(vis_image, (IMAGE_WIDTH*scale, IMAGE_HEIGHT*scale), 
                                interpolation=cv2.INTER_NEAREST)
        
        cv2.imshow(title, display_img)
        cv2.waitKey(1000)  # Show for 1 second
    
    def _create_enrollment_visualization(self, images, name):
        """Create a combined visualization of all enrollment samples"""
        if not images:
            return None
        
        # Create a grid of images
        rows = (len(images) + 2) // 3
        cols = min(3, len(images))
        
        cell_height = IMAGE_HEIGHT * 2
        cell_width = IMAGE_WIDTH * 2
        
        canvas = np.zeros((rows * cell_height, cols * cell_width), dtype=np.uint8)
        
        for idx, img in enumerate(images):
            row = idx // cols
            col = idx % cols
            
            # Resize image
            resized = cv2.resize(img, (cell_width, cell_height), 
                               interpolation=cv2.INTER_NEAREST)
            
            # Place in canvas
            y_start = row * cell_height
            x_start = col * cell_width
            canvas[y_start:y_start+cell_height, x_start:x_start+cell_width] = resized
        
        return canvas
    
    def list_enrolled_persons(self):
        """List all enrolled persons"""
        persons = self.database.get_all_persons()
        
        if not persons:
            print("\n📋 No persons enrolled")
            return
        
        print(f"\n{'='*60}")
        print("📋 ENROLLED PERSONS")
        print(f"{'='*60}")
        print(f"{'ID':<5} {'Name':<30} {'Samples':<10}")
        print("-" * 60)
        
        for person_id, name, sample_count in persons:
            print(f"{person_id:<5} {name:<30} {sample_count:<10}")
        
        print(f"{'='*60}")
        print(f"Total: {len(persons)} persons")
    
    def delete_person(self, person_id: int):
        """Delete a person from database"""
        if self.database.delete_person(person_id):
            print(f"✓ Deleted person ID {person_id}")
        else:
            print(f"✗ Person ID {person_id} not found")
    
    def close(self):
        """Cleanup resources"""
        self.receiver.close()
        cv2.destroyAllWindows()


def main():
    """Main program"""
    print("""
╔════════════════════════════════════════════════════════════╗
║     FPM383C Fingerprint Recognition System                 ║
║     UDP Image Receiver & Biometric Identification          ║
╚════════════════════════════════════════════════════════════╝
    """)
    
    system = FingerprintSystem()
    
    try:
        while True:
            print("\n" + "="*60)
            print("MAIN MENU")
            print("="*60)
            print("1. Enroll new person")
            print("2. Identify fingerprint")
            print("3. List enrolled persons")
            print("4. Delete person")
            print("5. Exit")
            print("="*60)
            
            choice = input("\nSelect option (1-5): ").strip()
            
            if choice == '1':
                name = input("Enter person's name: ").strip()
                if name:
                    system.enroll_person(name)
                else:
                    print("✗ Invalid name")
            
            elif choice == '2':
                system.identify_fingerprint()
            
            elif choice == '3':
                system.list_enrolled_persons()
            
            elif choice == '4':
                system.list_enrolled_persons()
                try:
                    person_id = int(input("Enter person ID to delete: "))
                    confirm = input(f"Delete person {person_id}? (yes/no): ").strip().lower()
                    if confirm == 'yes':
                        system.delete_person(person_id)
                except ValueError:
                    print("✗ Invalid ID")
            
            elif choice == '5':
                print("\n👋 Goodbye!")
                break
            
            else:
                print("✗ Invalid option")
    
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
    
    finally:
        system.close()
        print("✓ System closed")


if __name__ == "__main__":
    main()

