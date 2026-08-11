from django.urls import path
from . import views

urlpatterns = [
    path("", views.index, name="index"),
    # ex: /tasks/5/
    path("<int:task_id>/", views.detail, name="detail"),
]

