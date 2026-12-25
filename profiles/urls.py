from django.urls import path

from . import views

urlpatterns = [
    path("options/", views.ProfileOptionsView.as_view(), name="profile-options"),
    path("me/", views.MyProfileView.as_view(), name="my-profile"),
    path("me/location/", views.MyLocationView.as_view(), name="my-location"),
    path("nearby/", views.NearbyProfilesView.as_view(), name="nearby-profiles"),
    path("me/photos/", views.MyPhotosView.as_view(), name="my-photos"),
    path("me/photos/reorder/", views.ReorderPhotosView.as_view(), name="reorder-photos"),
    path("me/photos/<uuid:photo_id>/", views.MyPhotoDetailView.as_view(), name="my-photo-detail"),
]
