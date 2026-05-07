from django.urls import path
from .views import (
    LoginView, LogoutView, RegisterView,
    ProfileView, ChangePasswordView,
    UploadCSVView, AutoCorrectView, FillNullView, DownloadCSVView,
    FeedbackView,
    AdminUserListView, AdminUserDeleteView, AdminFeedbackListView, AdminStatsView,
)

urlpatterns = [
    path('auth/login/',           LoginView.as_view()),
    path('auth/logout/',          LogoutView.as_view()),
    path('auth/register/',        RegisterView.as_view()),
    path('auth/profile/',         ProfileView.as_view()),
    path('auth/change-password/', ChangePasswordView.as_view()),
    path('csv/upload/',           UploadCSVView.as_view()),
    path('csv/auto-correct/',     AutoCorrectView.as_view()),
    path('csv/fill-null/',        FillNullView.as_view()),
    path('csv/download/',         DownloadCSVView.as_view()),
    path('feedback/',             FeedbackView.as_view()),
    path('admin/users/',          AdminUserListView.as_view()),
    path('admin/users/<int:pk>/delete/', AdminUserDeleteView.as_view()),
    path('admin/feedbacks/',      AdminFeedbackListView.as_view()),
    path('admin/stats/',          AdminStatsView.as_view()),
]

from rest_framework_simplejwt.views import TokenRefreshView
urlpatterns += [
    path('auth/token/refresh/', TokenRefreshView.as_view()),
]
