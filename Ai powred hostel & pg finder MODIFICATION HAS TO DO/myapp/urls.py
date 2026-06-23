from django.urls import path
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.conf.urls.static import static
from .views import (
    base,
    about,
    signup_view,
    CustomLoginView,
    CustomPasswordResetView,
    CustomPasswordResetDoneView,
    CustomPasswordResetConfirmView,
    CustomPasswordResetCompleteView,
    profile_view,
    edit_profile,
    user_list_view,
    chat_view_by_id,
    feedback_view,
    view_feedbacks,
)

app_name = "myapp"   # ✅ ADD THIS

urlpatterns = [

    # 🏠 Basic Pages
    path('', base, name='base'),
    path('about/', about, name='about'),

    # 🔐 Auth
    path('signup/', signup_view, name='signup'),
    path('login/', CustomLoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='myapp:login'), name='logout'),

    # 👤 Profile
    path('profile/', login_required(profile_view), name='profile'),
    path('profile/edit/', edit_profile, name='edit_profile'),

    # 🔑 Password Change
    path(
        'password/',
        auth_views.PasswordChangeView.as_view(
            template_name='registration/change_password.html',
            success_url='/'
        ),
        name='change_password'
    ),

    # 🔁 Password Reset
    path(
        'reset-password/',
        CustomPasswordResetView.as_view(
            template_name='registration/password_reset_form.html',
            email_template_name='registration/password_reset_email.html'
        ),
        name='password_reset'
    ),
    path(
        'reset-password/done/',
        CustomPasswordResetDoneView.as_view(
            template_name='registration/password_reset_done.html'
        ),
        name='password_reset_done'
    ),
    path(
        'reset-password-confirm/<uidb64>/<token>/',
        CustomPasswordResetConfirmView.as_view(
            template_name='registration/password_reset_confirm.html'
        ),
        name='password_reset_confirm'
    ),
    path(
        'reset-password-complete/',
        CustomPasswordResetCompleteView.as_view(
            template_name='registration/password_reset_complete.html'
        ),
        name='password_reset_complete'
    ),

    # 💬 Chat
    path('messages/', user_list_view, name='user_list'),
    path('messages/<int:user_id>/', chat_view_by_id, name='chat'),

    # ⭐ Feedback
    path('feedback/', feedback_view, name='feedback'),
    path('feedbacks/', view_feedbacks, name='view_feedbacks'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)