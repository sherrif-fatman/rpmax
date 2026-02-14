from django.urls import path
from .views import Top5ResidualView

urlpatterns = [
    path("rp/top5/", Top5ResidualView.as_view(), name="rp-top5"),
]