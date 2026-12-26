from django.urls import path

from . import views

urlpatterns = [
    path("", views.MatchListView.as_view(), name="match-list"),
    path("swipe/", views.SwipeView.as_view(), name="swipe"),
    path("<uuid:match_id>/", views.MatchDetailView.as_view(), name="match-detail"),
]
