from django.urls import path
from .views import upload_page, upload_omr, download_csv

urlpatterns = [
    path('', upload_page),
    path('api/upload/', upload_omr),
    path('api/download-csv/', download_csv),
]
