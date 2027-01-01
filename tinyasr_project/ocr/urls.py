from django.urls import path

from . import views

app_name = "ocr"

urlpatterns = [
    # pages
    path("ocr/", views.index, name="index"),
    path("ocr/history/", views.history, name="history"),
    path("ocr/<int:pk>/", views.detail, name="detail"),
    path("ocr/<int:pk>/delete/", views.delete_document, name="delete"),
    # JSON / download API
    path("api/ocr/", views.api_ocr, name="api_ocr"),
    path("api/ocr/health/", views.api_health, name="api_health"),
    path("api/ocr/<int:pk>/", views.api_document, name="api_document"),
    path("api/ocr/<int:pk>/txt/", views.api_txt, name="api_txt"),
    path("api/ocr/<int:pk>/docx/", views.api_docx, name="api_docx"),
]
