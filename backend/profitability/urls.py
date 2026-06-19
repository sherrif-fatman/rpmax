from django.urls import path

from profitability.views.local_profitability import LocalProfitabilityApiView

urlpatterns = [
    path(
        "local-top20/",
        LocalProfitabilityApiView.as_view(),
        name="local-top20-profitability",
    ),
]