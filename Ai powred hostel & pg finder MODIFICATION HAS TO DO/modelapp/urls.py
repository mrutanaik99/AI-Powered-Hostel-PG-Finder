from django.urls import path

from .views import (
    signup_view,
    login_view,
    logout_view,

    dashboard,
    owner_dashboard,
    admin_dashboard,

    property_list,
    property_detail,

    book_property,
    payment_view,
    payment_success,

    monthly_payment_history,
    installment_history,
    pay_installment,

    view_history,
    chatbot,
    admin_chatbot,

    add_to_wishlist,
    wishlist_view,
    notifications_view,

    owner_properties,
    add_property,
    edit_property,
    delete_property,

    owner_bookings,
    approve_booking,

    owner_earnings,

    owner_tenants,
    add_tenant,

    owner_reviews,
    reply_to_review,

    owner_notifications,
    owner_analytics,
    owner_ai_insights,

    promote_property,
)

app_name = "modelapp"

urlpatterns = [

    # =====================================================
    # AUTH
    # =====================================================

    path("signup/", signup_view, name="signup"),
    path("login/", login_view, name="login"),
    path("logout/", logout_view, name="logout"),

    # =====================================================
    # DASHBOARDS
    # =====================================================

    path("", dashboard, name="dashboard"),

    path(
        "user-dashboard/",
        dashboard,
        name="user_dashboard"
    ),

    path(
        "owner-dashboard/",
        owner_dashboard,
        name="owner_dashboard"
    ),

    path(
        "admin-dashboard/",
        admin_dashboard,
        name="admin_dashboard"
    ),

    # =====================================================
    # PROPERTY
    # =====================================================

    path(
        "properties/",
        property_list,
        name="property_list"
    ),

    path(
        "property/<int:id>/",
        property_detail,
        name="property_detail"
    ),

    # =====================================================
    # BOOKING
    # =====================================================

    path(
        "book/<int:id>/",
        book_property,
        name="book_property"
    ),

    # =====================================================
    # PAYMENT
    # =====================================================

    path(
        "payment/<int:id>/",
        payment_view,
        name="payment"
    ),

    path(
        "payment-success/<int:id>/",
        payment_success,
        name="payment_success"
    ),

    # =====================================================
    # MONTHLY PAYMENT SYSTEM
    # =====================================================

    path(
        "monthly-payments/",
        monthly_payment_history,
        name="monthly_payment_history"
    ),

    path(
        "installments/<int:payment_id>/",
        installment_history,
        name="installment_history"
    ),

    path(
        "pay-installment/<int:installment_id>/",
        pay_installment,
        name="pay_installment"
    ),

    # =====================================================
    # HISTORY
    # =====================================================

    path(
        "history/",
        view_history,
        name="view_history"
    ),

    # =====================================================
    # CHATBOT
    # =====================================================

    path(
        "chatbot/",
        chatbot,
        name="chatbot"
    ),

    path(
        "admin-chatbot/",
        admin_chatbot,
        name="admin_chatbot"
    ),

    # =====================================================
    # WISHLIST
    # =====================================================

    path(
        "wishlist/",
        wishlist_view,
        name="wishlist"
    ),

    path(
        "add-to-wishlist/<int:id>/",
        add_to_wishlist,
        name="add_to_wishlist"
    ),

    path(
        "wishlist/<int:id>/",
        add_to_wishlist,
        name="wishlist_toggle"
    ),

    # =====================================================
    # NOTIFICATIONS
    # =====================================================

    path(
        "notifications/",
        notifications_view,
        name="notifications"
    ),

    # =====================================================
    # OWNER PANEL
    # =====================================================

    path(
        "owner/properties/",
        owner_properties,
        name="owner_properties"
    ),

    path(
        "owner/property/add/",
        add_property,
        name="add_property"
    ),

    path(
        "owner/property/<int:id>/edit/",
        edit_property,
        name="edit_property"
    ),

    path(
        "owner/property/<int:id>/delete/",
        delete_property,
        name="delete_property"
    ),

    path(
        "owner/bookings/",
        owner_bookings,
        name="owner_bookings"
    ),

    path(
        "owner/booking/<int:booking_id>/approve/",
        approve_booking,
        name="approve_booking"
    ),

    path(
        "owner/earnings/",
        owner_earnings,
        name="owner_earnings"
    ),

    path(
        "owner/tenants/",
        owner_tenants,
        name="owner_tenants"
    ),

    path(
        "owner/tenant/add/",
        add_tenant,
        name="add_tenant"
    ),

    path(
        "owner/reviews/",
        owner_reviews,
        name="owner_reviews"
    ),

    path(
        "owner/review/<int:review_id>/reply/",
        reply_to_review,
        name="reply_to_review"
    ),

    path(
        "owner/notifications/",
        owner_notifications,
        name="owner_notifications"
    ),

    path(
        "owner/analytics/",
        owner_analytics,
        name="owner_analytics"
    ),

    path(
        "owner/ai-insights/",
        owner_ai_insights,
        name="owner_ai_insights"
    ),

    path(
        "owner/property/<int:property_id>/promote/",
        promote_property,
        name="promote_property"
    ),
]