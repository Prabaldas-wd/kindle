from django.urls import path

from . import views

urlpatterns = [
    path("matches/<uuid:match_id>/messages/", views.MessagesView.as_view(), name="chat-messages"),
    path("matches/<uuid:match_id>/read/", views.MarkReadView.as_view(), name="chat-read"),
]
