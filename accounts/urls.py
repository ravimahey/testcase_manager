from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.CustomLoginView.as_view(), name="login"),
    path("logout/", views.CustomLogoutView.as_view(), name="logout"),
    path("password-change/", views.CustomPasswordChangeView.as_view(), name="password_change"),
    path("password-reset/", views.CustomPasswordResetView.as_view(), name="password_reset"),
    path("password-reset/done/", views.CustomPasswordResetDoneView.as_view(), name="password_reset_done"),
    path("reset/<uidb64>/<token>/", views.CustomPasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("reset/done/", views.CustomPasswordResetCompleteView.as_view(), name="password_reset_complete"),
    path("profile/", views.profile_view, name="profile"),
    path("users/", views.user_list_view, name="user_list"),
    path("users/invite/", views.invite_user_view, name="invite_user"),
    path("invitations/<int:pk>/revoke/", views.revoke_invitation_view, name="revoke_invitation"),
    path("invite/<str:token>/", views.accept_invitation_view, name="accept_invitation"),
    path("users/<int:pk>/role/", views.update_user_role_view, name="update_user_role"),
    path("users/<int:pk>/toggle-active/", views.toggle_user_active_view, name="toggle_user_active"),
]
