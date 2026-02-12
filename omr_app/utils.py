from pdf2image import convert_from_path
import os
import cv2
import numpy as np
import csv
import io
from datetime import datetime
from .mongo import omr_collection

# Configuration Constants
TOTAL_QUESTIONS = 50
OPTIONS = ["A", "B", "C", "D", "E"]
MIN_CONFIDENCE = 0.0  # Report all questions
MIN_BUBBLE_SIZE = 5  # Lowered to 5
MAX_BUBBLE_SIZE = 100  # Max width/height for bubbles (increased for larger sheets)
BUBBLE_ASPECT_RATIO_MIN = 0.6
BUBBLE_ASPECT_RATIO_MAX = 1.4

def pdf_to_images(pdf_path, output_dir):
    """
    Convert a PDF file to a list of image paths.
    """
    images = convert_from_path(pdf_path)
    paths = []

    for i, img in enumerate(images):
        path = os.path.join(output_dir, f"{os.path.basename(pdf_path)}_{i+1}.png")
        img.save(path, "PNG")
        paths.append(path)

    return paths

def order_points(pts):
    """
    Order points in top-left, top-right, bottom-right, bottom-left order.
    """
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect

def four_point_transform(image, pts):
    """
    Apply a perspective transform to obtain a top-down view of the image.
    """
    rect = order_points(pts)
    (tl, tr, br, bl) = rect

    # Compute width of new image
    widthA = np.sqrt(((br[0] - bl[0]) ** 2) + ((br[1] - bl[1]) ** 2))
    widthB = np.sqrt(((tr[0] - tl[0]) ** 2) + ((tr[1] - tl[1]) ** 2))
    maxWidth = max(int(widthA), int(widthB))

    # Compute height of new image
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

def process_omr(image_path, total_questions=TOTAL_QUESTIONS, start_q_no=1):
    """
    Process an OMR sheet image using robust circle detection.
    
    Args:
        image_path: Path to the OMR sheet image file
        total_questions: Maximum number of questions to process (default: 50)
        start_q_no: Starting question number for this sheet (default: 1)
    
    Returns:
        List of dictionaries containing question, answer, and confidence
    """
    try:
        image = cv2.imread(image_path)
        if image is None:
            return []
        
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Apply Gaussian blur to reduce noise
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Use Hough Circle Transform to detect circles (bubbles)
        # Parameters tuned for OMR sheets
        circles = cv2.HoughCircles(
            blurred,
            cv2.HOUGH_GRADIENT,
            dp=1,
            minDist=20,  # Minimum distance between circle centers
            param1=50,   # Upper threshold for Canny edge detector
            param2=30,   # Threshold for center detection
            minRadius=10,
            maxRadius=50
        )
        
        if circles is None:
            # Fallback: try with different parameters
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
            return []
        
        circles = np.uint16(np.around(circles))
        detected_circles = circles[0, :]
        
        # Convert to list of (x, y, radius) tuples
        circle_data = [(int(c[0]), int(c[1]), int(c[2])) for c in detected_circles]
        
        # Sort circles by Y coordinate (top to bottom), then by X (left to right)
        circle_data.sort(key=lambda c: (c[1], c[0]))
        
        # Group circles into rows based on Y coordinate
        rows = []
        if not circle_data:
            return []
        
        current_row = [circle_data[0]]
        avg_radius = circle_data[0][2]
        
        for i in range(1, len(circle_data)):
            circle = circle_data[i]
            prev_y = current_row[-1][1]
            curr_y = circle[1]
            
            # If Y difference is less than average radius, same row
            if abs(curr_y - prev_y) < avg_radius * 1.5:
                current_row.append(circle)
            else:
                # New row - save current if it has 5 circles
                if len(current_row) == len(OPTIONS):
                    rows.append(current_row)
                current_row = [circle]
        
        # Don't forget the last row
        if len(current_row) == len(OPTIONS):
            rows.append(current_row)
        
        # Process each row to find the filled bubble
        results = []
        q_no = start_q_no
        
        for row in rows:
            # Sort row by X coordinate (left to right)
            row.sort(key=lambda c: c[0])
            
            if len(row) != len(OPTIONS):
                continue
            
            # Find which bubble is filled (darkest)
            darkest_idx = 0
            darkest_value = 255  # Start with white
            
            for idx, (cx, cy, r) in enumerate(row):
                # Create a mask for this circle
                mask = np.zeros(gray.shape, dtype=np.uint8)
                cv2.circle(mask, (cx, cy), r - 2, 255, -1)  # Slightly smaller to avoid edges
                
                # Calculate mean intensity within the circle
                mean_val = cv2.mean(gray, mask=mask)[0]
                
                # Lower mean value = darker = filled bubble
                if mean_val < darkest_value:
                    darkest_value = mean_val
                    darkest_idx = idx
            
            # Calculate confidence as ratio of darkness
            # A well-filled bubble should have mean < 100, empty > 200
            confidence = 1.0 - (darkest_value / 255.0)
            
            results.append({
                "question": f"Q{q_no}",
                "answer": OPTIONS[darkest_idx],
                "confidence": round(confidence, 2)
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

def save_omr_result(file_name, results):
    """
    Save the OMR processing results to MongoDB.
    Clears old results to ensure 'one question onetime' (fresh report).
    """
    # Optional: Clear DB to ensure only current upload is in CSV
    # If the user wants batching (multiple files in one upload), we should only clear ONCE per batch request?
    # But save_omr_result is called per file.
    # Ideally, the clear should happen at the VIEW level (before loop), or we check if it's the first file.
    # A simple approach for this request "one question onetime" is likely "Single Sheet mode".
    # However, to be safe for batch uploads, we should arguably not delete here in a loop.
    # BUT, the user request is likely about the CSV having history.
    # Let's clean it. NOTE: If uploading 5 files, this deletes previous 4.
    # REVISION: To support 'Multiple sheets in batch' (from requirements), we cannot delete per file here.
    # We should delete at the start of the UPLOAD VIEW.
    
    pass # Moving logic to views.py to be safe for batch uploads.

    omr_collection.insert_one({
        "sheet_name": file_name,
        "results": results,
        "created_at": datetime.utcnow()
    })

def generate_csv_data():
    """
    Generate CSV data for all stored OMR results.
    Returns: A list of rows (lists).
    Ensures each Question appears only once (no duplicates).
    """
    records = omr_collection.find()
    csv_rows = []
    
    # Header
    csv_rows.append([
        "Question",
        "Selected Option",
        "Confidence Ratio"
    ])

    seen_questions = set()

    for record in records:
        for r in record.get("results", []):
            question = r.get("question", "")
            
            # Request: "value should not be taken again" -> Unique Questions only
            if question in seen_questions:
                continue
                
            seen_questions.add(question)
            
            # Format confidence as string with 2 decimal places
            confidence = r.get("confidence", "")
            if confidence != "":
                confidence = f"{confidence:.2f}"
            
            csv_rows.append([
                question,
                r.get("answer", ""),
                confidence
            ])
            
    return csv_rows
