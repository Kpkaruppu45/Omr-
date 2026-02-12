"""
OMR Detection Verification Script
Standalone version to test OMR detection on sample images.
"""

import cv2
import numpy as np
import csv
import os

# Import path for Django settings if needed
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'omr_reader.settings')

# Configuration Constants (same as utils.py)
TOTAL_QUESTIONS = 50
OPTIONS = ["A", "B", "C", "D", "E"]
MIN_CONFIDENCE = 0.0
MIN_BUBBLE_SIZE = 5
MAX_BUBBLE_SIZE = 50
BUBBLE_ASPECT_RATIO_MIN = 0.6
BUBBLE_ASPECT_RATIO_MAX = 1.4

def order_points(pts):
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect

def four_point_transform(image, pts):
    rect = order_points(pts)
    (tl, tr, br, bl) = rect
    widthA = np.sqrt(((br[0] - bl[0]) ** 2) + ((br[1] - bl[1]) ** 2))
    widthB = np.sqrt(((tr[0] - tl[0]) ** 2) + ((tr[1] - tl[1]) ** 2))
    maxWidth = max(int(widthA), int(widthB))
    heightA = np.sqrt(((tr[0] - br[0]) ** 2) + ((tr[1] - br[1]) ** 2))
    heightB = np.sqrt(((tl[0] - bl[0]) ** 2) + ((tl[1] - bl[1]) ** 2))
    maxHeight = max(int(heightA), int(heightB))
    dst = np.array([
        [0, 0],
        [maxWidth - 1, 0],
        [maxWidth - 1, maxHeight - 1],
        [0, maxHeight - 1]], dtype="float32")
    M = cv2.getPerspectiveTransform(rect, dst)
    warped = cv2.warpPerspective(image, M, (maxWidth, maxHeight))
    return warped

def process_omr_debug(image_path, total_questions=TOTAL_QUESTIONS, start_q_no=1):
    """Process OMR with debug output"""
    try:
        image = cv2.imread(image_path)
        if image is None:
            print(f"  ERROR: Could not load image: {image_path}")
            return []
        
        print(f"  Image loaded: {image.shape[1]}x{image.shape[0]} pixels")
        
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5,5), 0)
        edged = cv2.Canny(blur, 75, 200)

        # Find document contour
        cnts = cv2.findContours(edged.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cnts = cnts[0] if len(cnts) == 2 else cnts[1]
        docCnt = None

        if len(cnts) > 0:
            cnts = sorted(cnts, key=cv2.contourArea, reverse=True)
            for c in cnts:
                if cv2.contourArea(c) < (image.shape[0] * image.shape[1] * 0.1): 
                    continue
                peri = cv2.arcLength(c, True)
                approx = cv2.approxPolyDP(c, 0.02 * peri, True)
                if len(approx) == 4:
                    docCnt = approx
                    break
        
        if docCnt is not None:
            print("  Document contour found - applying perspective transform")
            warped = four_point_transform(image, docCnt.reshape(4, 2))
            image_to_process = cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY)
        else:
            print("  No document contour found - using original image")
            image_to_process = gray

        thresh = cv2.adaptiveThreshold(image_to_process, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)

        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        print(f"  Total contours found: {len(contours)}")

        bubbles = []
        potential_bubbles = []
        
        for c in contours:
            x, y, w, h = cv2.boundingRect(c)
            aspect = w / float(h) if h > 0 else 0
            area = cv2.contourArea(c)
            
            if w >= MIN_BUBBLE_SIZE and h >= MIN_BUBBLE_SIZE and w <= MAX_BUBBLE_SIZE and h <= MAX_BUBBLE_SIZE and BUBBLE_ASPECT_RATIO_MIN <= aspect <= BUBBLE_ASPECT_RATIO_MAX:
                rect_area = w * h
                extent = area / float(rect_area) if rect_area > 0 else 0
                if extent > 0.1:
                    potential_bubbles.append((c, x, y, w, h, area))
        
        print(f"  Potential bubbles: {len(potential_bubbles)}")
        
        if not potential_bubbles:
            return []
        
        bubbles = [(c, x, y, w, h) for c, x, y, w, h, area in potential_bubbles]
        
        if not bubbles:
            return []

        # Sort by Y coordinate
        bubbles.sort(key=lambda b: b[2])

        # Cluster into rows
        rows = []
        if not bubbles:
            return []
            
        current_row = [bubbles[0]]
        row_threshold = bubbles[0][4] * 10.0  

        for i in range(1, len(bubbles)):
            prev_y = current_row[-1][2]
            curr = bubbles[i]
            curr_y = curr[2]
            
            if abs(curr_y - prev_y) <= row_threshold:
                current_row.append(curr)
            else:
                if len(current_row) == len(OPTIONS):
                    rows.append(current_row)
                current_row = [curr]
                row_threshold = curr[4] * 10.0
        
        if current_row and len(current_row) == len(OPTIONS):
            rows.append(current_row)

        print(f"  Valid rows (5 bubbles each): {len(rows)}")

        results = []
        q_no = start_q_no
        
        for row in rows:
            row.sort(key=lambda b: b[1])
            
            if len(row) != len(OPTIONS):
                continue
            
            bubbled = None
            
            for idx, (c, x, y, w, h) in enumerate(row):
                mask = np.zeros(thresh.shape, dtype="uint8")
                cv2.drawContours(mask, [c], -1, 255, -1)
                mask = cv2.bitwise_and(thresh, thresh, mask=mask)
                total = cv2.countNonZero(mask)
                
                if bubbled is None or total > bubbled[0]:
                    bubbled = (total, idx)
            
            best_bubble_c = row[bubbled[1]][0]
            _, _, bw, bh = cv2.boundingRect(best_bubble_c)
            bubble_area = bw * bh
            fill_ratio = bubbled[0] / float(bubble_area) if bubble_area > 0 else 0
            
            if fill_ratio > MIN_CONFIDENCE:
                results.append({
                    "question": f"Q{q_no}",
                    "answer": OPTIONS[bubbled[1]],
                    "confidence": round(fill_ratio, 2)
                })
            
            q_no += 1
            if total_questions and q_no > start_q_no + total_questions - 1:
                break
                
        return results
    except Exception as e:
        print(f"Error processing OMR: {e}")
        import traceback
        traceback.print_exc()
        return []

def main():
    print("\n" + "=" * 60)
    print("OMR DETECTION VERIFICATION")
    print("=" * 60)
    
    # Expected answers for sample_omr.png
    expected = {
        "Q1": "A",
        "Q2": "B",
        "Q3": "C",
        "Q4": "D",
        "Q5": "E"
    }
    
    # Test image paths
    sample_path = "../sample_omr.png"
    
    print(f"\nTesting: {sample_path}")
    print(f"File exists: {os.path.exists(sample_path)}")
    
    # Run OMR processing
    results = process_omr_debug(sample_path, total_questions=5)
    
    print(f"\n📋 Expected: {len(expected)} questions")
    print(f"📋 Detected: {len(results)} questions")
    
    print("\n--- Expected Answers ---")
    for q, a in expected.items():
        print(f"  {q}: {a}")
    
    print("\n--- Detected Answers ---")
    if not results:
        print("  ⚠️ NO RESULTS DETECTED!")
    else:
        for r in results:
            print(f"  {r['question']}: {r['answer']} (confidence: {r['confidence']})")
    
    print("\n--- Comparison ---")
    correct = 0
    missing = []
    wrong = []
    
    for q, expected_ans in expected.items():
        detected = next((r['answer'] for r in results if r['question'] == q), None)
        if detected is None:
            missing.append(q)
            print(f"  {q}: Expected={expected_ans}, Detected=MISSING ❌")
        elif detected == expected_ans:
            correct += 1
            print(f"  {q}: Expected={expected_ans}, Detected={detected} ✅")
        else:
            wrong.append((q, expected_ans, detected))
            print(f"  {q}: Expected={expected_ans}, Detected={detected} ❌")
    
    print(f"\n🎯 Accuracy: {correct}/{len(expected)} ({100*correct/len(expected):.1f}%)")
    
    if missing:
        print(f"⚠️ Missing questions: {missing}")
    if wrong:
        print(f"⚠️ Wrong answers: {[(q, f'exp:{e}, got:{g}') for q, e, g in wrong]}")
    
    # Save results to CSV
    csv_path = "../../omr_verification_results.csv"
    with open(csv_path, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["Question", "Selected Option", "Confidence Ratio"])
        for r in results:
            writer.writerow([r['question'], r['answer'], r['confidence']])
    print(f"\n📁 Results saved to: {csv_path}")

if __name__ == "__main__":
    main()
