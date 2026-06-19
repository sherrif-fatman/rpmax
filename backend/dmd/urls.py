from django.urls import include, path
from dmd.views import Top5ResidualView, VmppOptionsView, VmppDtHistoryView, Top30ResidualView, ConcessionsView, VmppDtSeriesView

urlpatterns = [
    path("rp/vmpp/options", VmppOptionsView.as_view()),
    path("rp/vmpp/<str:vppid>/top5", Top5ResidualView.as_view()),
    path("rp/vmpp/<str:vppid>/dt-history", VmppDtHistoryView.as_view()),
    path("rp/top30", Top30ResidualView.as_view()),
    path("rp/concessions", ConcessionsView.as_view()),
    path("rp/vmpp/<str:vppid>/dt-series", VmppDtSeriesView.as_view()),
    path("api/epd/", include("nhs_odp.urls")),

    # path("rp/vmpp/options/", VmppOptionsView.as_view()),
    # path("rp/vmpp/<str:vppid>/top5/", Top5ResidualView.as_view()),
    # path("rp/vmpp/<str:vppid>/dt-history/", VmppDtHistoryView.as_view()),
    # path("rp/top30/", Top30ResidualView.as_view()),
    # path("rp/concessions/", ConcessionsView.as_view()),
    # path("rp/vmpp/<str:vppid>/dt-series/", VmppDtSeriesView.as_view()),
]





