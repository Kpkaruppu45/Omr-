from django.shortcuts import render
from rest_framework.decorators import api_view, parser_classes
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from django.http import HttpResponse
import os
import csv

from .utils import pdf_to_images, process_omr, save_omr_result, generate_csv_data, TOTAL_QUESTIONS

# -------------------------------
# File upload directory
# -------------------------------
UPLOAD_DIR = "media/omr_uploads/"
os.makedirs(UPLOAD_DIR, exist_ok=True)


# ===============================
# OMR UPLOAD API (POST ONLY)
# ===============================
@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def upload_omr(request):
    # Clear old data to ensure fresh CSV report ("one question onetime")
    from .mongo import omr_collection
    
    try:
        omr_collection.delete_many({})
    except Exception as e:
        return Response(
            {"error": f"Database error: {str(e)}"},
            status=500
        )

    files = request.FILES.getlist('files')

    if not files:
        return Response(
            {"error": "No files uploaded"},
            status=400
        )

    # Validate file extensions
    allowed_extensions = ['.jpg', '.jpeg', '.png', '.pdf']
    stored_files = []
    skipped_files = []
    
    for file in files:
        file_ext = os.path.splitext(file.name)[1].lower()
        
        if file_ext not in allowed_extensions:
            skipped_files.append(f"{file.name} (unsupported format)")
            continue
            
        file_path = os.path.join(UPLOAD_DIR, file.name)

        # Save file
        try:
            with open(file_path, 'wb+') as f:
                for chunk in file.chunks():
                    f.write(chunk)
        except Exception as e:
            skipped_files.append(f"{file.name} (save error: {str(e)})")
            continue

        results = []
        global_q_no = 1

        # PDF handling
        if file.name.lower().endswith(".pdf"):
            try:
                images = pdf_to_images(file_path, UPLOAD_DIR)
                for img_path in images:
                    sheet_results = process_omr(img_path, total_questions=TOTAL_QUESTIONS, start_q_no=global_q_no)
                    results.extend(sheet_results)
                    # Update global_q_no based on how many questions were found
                    if sheet_results:
                         # Find max q_no in results to know where to start next
                         # Format is "Q{number}"
                         last_q = sheet_results[-1]['question']
                         last_num = int(last_q.replace('Q', ''))
                         global_q_no = last_num + 1
            except Exception as e:
                skipped_files.append(f"{file.name} (PDF processing error: {str(e)})")
                continue

        else:
            try:
                results = process_omr(file_path, total_questions=TOTAL_QUESTIONS, start_q_no=global_q_no)
                if results:
                     last_q = results[-1]['question']
                     last_num = int(last_q.replace('Q', ''))
                     global_q_no = last_num + 1
            except Exception as e:
                skipped_files.append(f"{file.name} (processing error: {str(e)})")
                continue

        # Store in MongoDB via utils
        try:
            save_omr_result(file.name, results)
            stored_files.append(file.name)
        except Exception as e:
            skipped_files.append(f"{file.name} (database save error: {str(e)})")

    response_data = {
        "message": "OMR files processed successfully",
        "files": stored_files
    }
    
    if skipped_files:
        response_data["skipped"] = skipped_files
        response_data["message"] = f"Processed {len(stored_files)} files, skipped {len(skipped_files)}"

    return Response(response_data)


# ===============================
# CSV DOWNLOAD API (GET ONLY)
# ===============================
@api_view(['GET'])
def download_csv(request):
    from datetime import datetime
    filename = f"omr_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    
    try:
        # Get all data from utils
        csv_rows = generate_csv_data()
        
        # Write all rows
        writer.writerows(csv_rows)
    except Exception as e:
        # Return error in CSV format
        writer.writerow(["Error", str(e)])

    return response

def upload_page(request):
    return render(request, "omr_app/upload.html")

