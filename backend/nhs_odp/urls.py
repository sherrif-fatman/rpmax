from django.urls import path
from nhs_odp.views import (
    TopProductsApiView,
    ProductTrendApiView,
    GeographyBreakdownApiView,
    ProductSearchApiView,
    EpdSummaryApiView,
)

urlpatterns = [
    # Top prescribing products by geography for a given month
    path("epd/top-products", TopProductsApiView.as_view(), name="epd-top-products"),

    # Month-by-month trend for a product within a geography
    path("epd/product-trend", ProductTrendApiView.as_view(), name="epd-product-trend"),

    # Geographic concentration of a product for a given month
    path(
        "epd/geography-breakdown",
        GeographyBreakdownApiView.as_view(),
        name="epd-geography-breakdown",
    ),

    # Product lookup for autocomplete / predictive search
    path("epd/product-search", ProductSearchApiView.as_view(), name="epd-product-search"),

    # Headline summary metrics for a filtered EPD slice
    path("epd/summary", EpdSummaryApiView.as_view(), name="epd-summary"),

    # product trend data route
    path("product-trend", ProductTrendApiView.as_view(), name="epd-product-trend"),
]