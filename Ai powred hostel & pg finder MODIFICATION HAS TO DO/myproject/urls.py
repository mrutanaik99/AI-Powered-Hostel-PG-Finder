from django.contrib import admin
from django.urls import path, include
from django.shortcuts import redirect

from django.conf.urls.i18n import i18n_patterns
from django.views.i18n import set_language


# =========================
# CUSTOM ADMIN REDIRECTS
# =========================

def custom_admin_user_redirect(request):
    return redirect('/admin/myapp/customuser/')


def custom_admin_payment_redirect(request):
    return redirect('/admin/modelapp/booking/')


# =========================
# NORMAL URLS
# =========================

urlpatterns = [

    # LANGUAGE SWITCHER
    path(
        'set-language/',
        set_language,
        name='set_language'
    ),

    # CUSTOM ADMIN REDIRECTS
    path(
        'admin/auth/user/',
        custom_admin_user_redirect
    ),

    path(
        'admin/modelapp/payment/',
        custom_admin_payment_redirect
    ),
]


# =========================
# MULTI LANGUAGE URLS
# =========================

urlpatterns += i18n_patterns(

    # DJANGO ADMIN
    path('admin/', admin.site.urls),

    # MYAPP URLS
    path('', include('myapp.urls')),

    # MODELAPP URLS
    path('modelapp/', include('modelapp.urls')),

)