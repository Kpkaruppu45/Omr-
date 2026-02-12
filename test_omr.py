# -*- coding: utf-8 -*-
"""
Multi-Step OMR Detection Verification Script
Tests the OMR detection on sample_omr.png step by step.
"""

import cv2
import numpy as np
import os
import sys

# Add Django path
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'omr_reader.settings')

def test_omr_detection():
    print("=" * 70)
    print("MULTI-STEP OMR DETECTION VERIFICATION")
    print("=" * 70)
    
    # Step 1: Load the image
    print("\n[STEP 1] Loading Image")
    print("-" * 50)
    
    image_path = "../sample_omr.png"
    if not os.path.exists(image_path):
        print(f"  [ERROR] Image not found at {image_path}")
        return False
    
    image = cv2.imread(image_path)
    if image is None:
        print(f"  [ERROR] Could not read image")
        return False
    
    print(f"  [OK] Image loaded successfully")
    print(f"  Dimensions: {image.shape[1]} x {image.shape[0]} pixels")
    print(f"  Channels: {image.shape[2]}")
    
    # Step 2: Convert to grayscale and blur
    print("\n[STEP 2] Preprocessing")
    print("-" * 50)
    
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    
    print(f"  [OK] Converted to grayscale")
    print(f"  [OK] Applied Gaussian blur (5x5)")
    print(f"  Grayscale intensity range: {gray.min()} - {gray.max()}")
    
    # Step 3: Detect circles using Hough Transform
    print("\n[STEP 3] Circle Detection (Hough Transform)")
    print("-" * 50)
    
    circles = cv2.HoughCircles(
        blurred,
        cv2.HOUGH_GRADIENT,
        dp=1,
        minDist=20,
        param1=50,
        param2=30,
        minRadius=10,
        maxRadius=50
    )
    
    if circles is None:
        print("  [WARN] First attempt failed, trying fallback parameters...")
        circles = cv2.HoughCircles(
            blurred,
            cv2.HOUGH_GRADIENT,
            dp=1.2,
            minDist=15,
            param1=100,
            param2=25,
            minRadius=8,
            maxRadius=60
        )
    
    if circles is None:
        print("  [ERROR] No circles detected!")
        return False
    
    circles = np.uint16(np.around(circles))
    detected_circles = circles[0, :]
    
    print(f"  [OK] Detected {len(detected_circles)} circles")
    
    # Show circle details
    circle_data = [(int(c[0]), int(c[1]), int(c[2])) for c in detected_circles]
    print(f"  Circle positions (x, y, radius):")
    for i, (x, y, r) in enumerate(circle_data[:10]):  # Show first 10
        print(f"      Circle {i+1}: ({x}, {y}), r={r}")
    if len(circle_data) > 10:
        print(f"      ... and {len(circle_data) - 10} more")
    
    # Step 4: Group circles into rows
    print("\n[STEP 4] Row Grouping")
    print("-" * 50)
    
    # Sort by Y coordinate
    circle_data.sort(key=lambda c: (c[1], c[0]))
    
    rows = []
    current_row = [circle_data[0]]
    avg_radius = circle_data[0][2]
    
    OPTIONS = ["A", "B", "C", "D", "E"]
    
    for i in range(1, len(circle_data)):
        circle = circle_data[i]
        prev_y = current_row[-1][1]
        curr_y = circle[1]
        
        if abs(curr_y - prev_y) < avg_radius * 1.5:
            current_row.append(circle)
        else:
            if len(current_row) == len(OPTIONS):
                rows.append(current_row)
            current_row = [circle]
    
    if len(current_row) == len(OPTIONS):
        rows.append(current_row)
    
    print(f"  [OK] Found {len(rows)} valid rows (with exactly 5 circles each)")
    
    if len(rows) == 0:
        print("  [ERROR] No valid rows found!")
        print(f"  [INFO] Rows with wrong circle count were skipped")
        return False
    
    # Step 5: Analyze each row for filled bubbles
    print("\n[STEP 5] Bubble Fill Analysis")
    print("-" * 50)
    
    results = []
    expected = {1: "A", 2: "B", 3: "C", 4: "D", 5: "E"}
    
    for q_idx, row in enumerate(rows):
        q_no = q_idx + 1
        row.sort(key=lambda c: c[0])  # Sort by X
        
        print(f"\n  Question {q_no}:")
        
        darkest_idx = 0
        darkest_value = 255
        brightness_values = []
        
        for idx, (cx, cy, r) in enumerate(row):
            mask = np.zeros(gray.shape, dtype=np.uint8)
            cv2.circle(mask, (cx, cy), r - 2, 255, -1)
            mean_val = cv2.mean(gray, mask=mask)[0]
            brightness_values.append(mean_val)
            
            if mean_val < darkest_value:
                darkest_value = mean_val
                darkest_idx = idx
        
        # Show brightness of each bubble
        for idx, (brightness, option) in enumerate(zip(brightness_values, OPTIONS)):
            marker = "[*]" if idx == darkest_idx else "[ ]"
            bar_len = int(brightness / 10)
            print(f"    {marker} Option {option}: brightness={brightness:.1f}")
        
        detected_answer = OPTIONS[darkest_idx]
        expected_answer = expected.get(q_no, "?")
        status = "[PASS]" if detected_answer == expected_answer else "[FAIL]"
        
        print(f"    -> Detected: {detected_answer} (Expected: {expected_answer}) {status}")
        
        results.append({
            "question": f"Q{q_no}",
            "answer": detected_answer,
            "expected": expected_answer,
            "correct": detected_answer == expected_answer
        })
    
    # Step 6: Final Summary
    print("\n" + "=" * 70)
    print("FINAL RESULTS SUMMARY")
    print("=" * 70)
    
    print("\n| Question | Detected | Expected | Status |")
    print("|----------|----------|----------|--------|")
    
    correct_count = 0
    for r in results:
        status = "PASS" if r["correct"] else "FAIL"
        if r["correct"]:
            correct_count += 1
        print(f"| {r['question']:8} | {r['answer']:8} | {r['expected']:8} | {status:6} |")
    
    accuracy = (correct_count / len(results)) * 100 if results else 0
    
    print(f"\nACCURACY: {correct_count}/{len(results)} ({accuracy:.1f}%)")
    
    if accuracy == 100:
        print("\n[SUCCESS] ALL TESTS PASSED! OMR detection is working correctly.")
        return True
    else:
        print(f"\n[WARNING] {len(results) - correct_count} detection(s) incorrect.")
        return False

if __name__ == "__main__":
    success = test_omr_detection()
    print("\n" + "=" * 70)
    if success:
        print("VERIFICATION COMPLETE - OMR DETECTION IS WORKING!")
    else:
        print("VERIFICATION FAILED - NEEDS FURTHER DEBUGGING")
    print("=" * 70)
