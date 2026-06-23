from django.shortcuts import redirect
from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as DefaultUserAdmin
from django.utils.html import format_html

from .models import (
    UserProfile,
    Property,
    PropertyImage,
    PropertyViewHistory,
    Review,
    Wishlist,
    Notification,
    Booking,
    MonthlyPayment,
    Installment,
    PaymentNotification,
)

from .ai_price import predict_price


CustomUser = get_user_model()


# ================= ADMIN BRANDING =================

admin.site.site_header = "StayFinder Admin"
admin.site.site_title = "StayFinder Admin"
admin.site.index_title = "Welcome to StayFinder Management Panel"


# ================= CUSTOM USER ADMIN =================

try:
    admin.site.unregister(CustomUser)
except admin.sites.NotRegistered:
    pass


@admin.register(CustomUser)
class CustomUserAdmin(DefaultUserAdmin):

    list_display = (
        "id",
        "username",
        "email",
        "name",
        "is_staff",
        "is_superuser",
        "is_active",
    )

    search_fields = (
        "username",
        "email",
        "name",
    )

    list_filter = (
        "is_staff",
        "is_superuser",
        "is_active",
    )

    ordering = ("id",)

    fieldsets = DefaultUserAdmin.fieldsets + (
        ("Extra User Details", {
            "fields": (
                "name",
                "contact",
                "age",
                "gender",
                "profile_pic",
            )
        }),
    )

    add_fieldsets = DefaultUserAdmin.add_fieldsets + (
        ("Extra User Details", {
            "fields": (
                "name",
                "email",
                "contact",
                "age",
                "gender",
                "profile_pic",
            )
        }),
    )

    def response_delete(self, request, obj_display, obj_id):
        return redirect("/modelapp/admin-dashboard/")


# ================= ADMIN CUSTOM CSS =================

class AdminMedia:
    class Media:
        css = {
            "all": ("admin/custom.css",)
        }


# ================= USER PROFILE ADMIN =================

@admin.register(UserProfile)
class UserProfileAdmin(AdminMedia, admin.ModelAdmin):
    list_display = (
        "id",
        "user_profile",
    )

    search_fields = (
        "id",
        "user__username",
        "user__email",
    )

    ordering = ("id",)

    def user_profile(self, obj):
        return str(obj)

    user_profile.short_description = "User Profile"


# ================= IMAGE INLINE =================

class PropertyImageInline(admin.TabularInline):
    model = PropertyImage
    extra = 1
    fields = ("image", "image_preview", "uploaded_at")
    readonly_fields = ("image_preview", "uploaded_at")

    def image_preview(self, obj):
        if obj and obj.image:
            return format_html(
                '<img src="{}" width="80" height="60" '
                'style="border-radius:8px; object-fit:cover;" />',
                obj.image.url,
            )
        return "No Image"

    image_preview.short_description = "Preview"


# ================= ACTIONS =================

@admin.action(description="Increase available rooms by 1")
def increase_rooms(modeladmin, request, queryset):
    updated = 0

    for obj in queryset:
        obj.available_rooms += 1

        if obj.available_rooms > obj.total_rooms:
            obj.available_rooms = obj.total_rooms

        obj.save()
        updated += 1

    modeladmin.message_user(
        request,
        f"{updated} property(s) updated successfully.",
        messages.SUCCESS
    )


@admin.action(description="Decrease available rooms by 1")
def decrease_rooms(modeladmin, request, queryset):
    updated = 0

    for obj in queryset:
        if obj.available_rooms > 0:
            obj.available_rooms -= 1
            obj.save()
            updated += 1

    modeladmin.message_user(
        request,
        f"{updated} property(s) updated successfully.",
        messages.SUCCESS
    )


# ================= PROPERTY ADMIN =================

@admin.register(Property)
class PropertyAdmin(AdminMedia, admin.ModelAdmin):

    list_display = (
        "property_preview",
        "name",
        "city",
        "area",
        "price",
        "ai_price_status",
        "ai_score",
        "ai_recommendation",
        "room_status",
    )

    list_filter = (
        "city",
        "area",
        "property_type",
        "gender_allowed",
        "wifi",
        "food",
        "ac",
        "created_at",
    )

    search_fields = (
        "name",
        "city",
        "area",
        "location",
        "description",
    )

    list_editable = ("price",)
    ordering = ("-created_at",)
    list_per_page = 20
    save_on_top = True
    inlines = [PropertyImageInline]
    actions = [increase_rooms, decrease_rooms]

    readonly_fields = (
        "property_main_image",
        "ai_price",
        "ai_price_status",
        "ai_score",
        "ai_issues",
        "ai_recommendation",
        "ai_location_match",
        "average_rating",
        "created_at",
    )

    fieldsets = (
        ("Basic Property Details", {
            "fields": (
                "name",
                "property_type",
                "city",
                "area",
                "location",
                "description",
                "property_main_image",
            )
        }),

        ("Pricing Details", {
            "fields": (
                "price",
                "deposit_amount",
                "installation_fee",
            )
        }),

        ("Room Availability", {
            "fields": (
                "gender_allowed",
                "single_bed",
                "double_bed",
                "total_rooms",
                "available_rooms",
            )
        }),

        ("Facilities", {
            "fields": (
                "wifi",
                "food",
                "meal_type",
                "ac",
                "attached_bathroom",
                "common_bathroom",
                "laundry",
                "parking",
                "power_backup",
                "water_supply",
                "electricity_supply",
            )
        }),

        ("Security", {
            "fields": (
                "cctv",
                "security_guard",
                "biometric_entry",
            )
        }),

        ("Map Location", {
            "fields": (
                "map_link",
            )
        }),

        ("AI Property Analysis", {
            "fields": (
                "ai_price",
                "ai_price_status",
                "ai_score",
                "ai_issues",
                "ai_recommendation",
                "ai_location_match",
            )
        }),

        ("Analytics", {
            "fields": (
                "average_rating",
                "created_at",
            )
        }),
    )

    def response_delete(self, request, obj_display, obj_id):
        return redirect("/modelapp/admin-dashboard/")

    def property_preview(self, obj):
        img = obj.images.first()

        if img and img.image:
            return format_html(
                '<img src="{}" width="60" height="45" '
                'style="border-radius:6px; object-fit:cover;" />',
                img.image.url
            )

        return "No Image"

    property_preview.short_description = "Image"

    def property_main_image(self, obj):
        img = obj.images.first()

        if img and img.image:
            return format_html(
                '<img src="{}" width="220" height="140" '
                'style="border-radius:10px; object-fit:cover;" />',
                img.image.url
            )

        return "No Image"

    property_main_image.short_description = "Main Image"

    def ai_price(self, obj):
        try:
            predicted = predict_price(
                int(obj.wifi),
                int(obj.food),
                int(obj.ac)
            )
            return f"₹{predicted}"
        except Exception:
            return "AI Error"

    ai_price.short_description = "AI Price"

    def ai_price_status(self, obj):
        try:
            predicted = predict_price(
                int(obj.wifi),
                int(obj.food),
                int(obj.ac)
            )

            actual_price = float(obj.price)

            if actual_price > predicted:
                return format_html(
                    '<span style="color:#dc3545; font-weight:bold;">High</span>'
                )

            if actual_price < predicted:
                return format_html(
                    '<span style="color:#198754; font-weight:bold;">Low</span>'
                )

            return format_html(
                '<span style="color:#0d6efd; font-weight:bold;">Fair</span>'
            )

        except Exception:
            return "N/A"

    ai_price_status.short_description = "AI Status"

    def ai_score(self, obj):
        score = 0

        if obj.wifi:
            score += 2
        if obj.food:
            score += 2
        if obj.ac:
            score += 2
        if obj.cctv:
            score += 1
        if obj.security_guard:
            score += 1
        if obj.available_rooms > 0:
            score += 1
        if obj.average_rating:
            score += float(obj.average_rating)

        final_score = min(score, 10)

        return format_html(
            '<span style="color:#0d6efd; font-weight:bold;">⭐ {}</span>',
            round(final_score, 1)
        )

    ai_score.short_description = "AI Score"

    def ai_issues(self, obj):
        issues = []

        if not obj.description:
            issues.append("No Description")
        if not obj.location:
            issues.append("No Location")
        if not obj.map_link:
            issues.append("No Map")
        if not obj.images.exists():
            issues.append("No Image")
        if not obj.deposit_amount:
            issues.append("No Deposit")
        if not obj.gender_allowed:
            issues.append("No Gender")
        if not obj.meal_type:
            issues.append("No Meal Info")

        if issues:
            return format_html(
                '<span style="color:#dc3545; font-weight:bold;">{}</span>',
                ", ".join(issues)
            )

        return format_html(
            '<span style="color:#198754; font-weight:bold;">Perfect</span>'
        )

    ai_issues.short_description = "AI Issues"

    def ai_recommendation(self, obj):
        score = 0

        if obj.wifi:
            score += 2
        if obj.food:
            score += 2
        if obj.ac:
            score += 2
        if obj.available_rooms > 0:
            score += 1
        if obj.average_rating:
            score += float(obj.average_rating)

        try:
            predicted = predict_price(
                int(obj.wifi),
                int(obj.food),
                int(obj.ac)
            )

            if float(obj.price) <= predicted:
                score += 2

        except Exception:
            pass

        if score >= 8:
            return format_html(
                '<span style="color:#198754; font-weight:bold;">⭐ Recommended</span>'
            )

        return format_html(
            '<span style="color:#dc3545; font-weight:bold;">Not Recommended</span>'
        )

    ai_recommendation.short_description = "AI Recommendation"

    def ai_location_match(self, obj):
        if obj.city and obj.area:
            city = obj.city.strip().lower()
            area = obj.area.strip().lower()

            prime_areas = [
                "tilakwadi",
                "shahapur",
                "udyambag",
                "camp",
                "hindwadi",
                "bhagya nagar",
                "angol",
            ]

            if city in ["belgaum", "belagavi"]:
                if area in prime_areas:
                    return format_html(
                        '<span style="color:#198754; font-weight:bold;">📍 Prime Area</span>'
                    )

                return format_html(
                    '<span style="color:#fd7e14; font-weight:bold;">📍 Average Area</span>'
                )

            return format_html(
                '<span style="color:#0d6efd; font-weight:bold;">📍 Other City</span>'
            )

        return format_html(
            '<span style="color:#dc3545; font-weight:bold;">No Location</span>'
        )

    ai_location_match.short_description = "Location AI"

    def room_status(self, obj):
        if obj.available_rooms == 0:
            return format_html(
                '<span style="color:#dc3545; font-weight:bold;">Full</span>'
            )

        if obj.available_rooms <= 2:
            return format_html(
                '<span style="color:#fd7e14; font-weight:bold;">{} left</span>',
                obj.available_rooms
            )

        return format_html(
            '<span style="color:#198754; font-weight:bold;">Available</span>'
        )

    room_status.short_description = "Rooms"


# ================= PROPERTY IMAGE ADMIN =================

@admin.register(PropertyImage)
class PropertyImageAdmin(AdminMedia, admin.ModelAdmin):
    list_display = (
        "id",
        "property",
        "image_preview",
        "uploaded_at",
    )

    search_fields = (
        "property__name",
        "property__city",
        "property__area",
    )

    list_filter = ("uploaded_at",)

    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" width="70" height="55" '
                'style="border-radius:8px; object-fit:cover;" />',
                obj.image.url
            )

        return "No Image"

    image_preview.short_description = "Preview"


# ================= VIEW HISTORY ADMIN =================

@admin.register(PropertyViewHistory)
class PropertyViewHistoryAdmin(AdminMedia, admin.ModelAdmin):
    list_display = (
        "user",
        "property",
        "viewed_at",
    )

    search_fields = (
        "user__username",
        "property__name",
    )

    list_filter = ("viewed_at",)
    ordering = ("-viewed_at",)


# ================= REVIEW ADMIN =================

@admin.register(Review)
class ReviewAdmin(AdminMedia, admin.ModelAdmin):
    list_display = (
        "user",
        "property",
        "rating",
        "created_at",
    )

    search_fields = (
        "user__username",
        "property__name",
        "comment",
    )

    list_filter = (
        "rating",
        "created_at",
    )

    ordering = ("-created_at",)


# ================= WISHLIST ADMIN =================

@admin.register(Wishlist)
class WishlistAdmin(AdminMedia, admin.ModelAdmin):
    list_display = (
        "user",
        "property",
        "added_at",
    )

    search_fields = (
        "user__username",
        "property__name",
    )

    list_filter = ("added_at",)
    ordering = ("-added_at",)


# ================= NOTIFICATION ADMIN =================

@admin.register(Notification)
class NotificationAdmin(AdminMedia, admin.ModelAdmin):
    list_display = (
        "user",
        "short_message",
        "is_read",
        "created_at",
    )

    search_fields = (
        "user__username",
        "message",
    )

    list_filter = (
        "is_read",
        "created_at",
    )

    ordering = ("-created_at",)

    def short_message(self, obj):
        if obj.message:
            return obj.message[:60] + "..." if len(obj.message) > 60 else obj.message

        return "No message"

    short_message.short_description = "Message"


# ================= BOOKING ADMIN =================

@admin.register(Booking)
class BookingAdmin(AdminMedia, admin.ModelAdmin):
    list_display = (
        "user",
        "property",
        "payment_status",
        "booking_status",
        "total_amount",
        "created_at",
    )

    search_fields = (
        "user__username",
        "property__name",
    )

    list_filter = (
        "payment_status",
        "booking_status",
        "created_at",
    )

    ordering = ("-created_at",)


# ================= MONTHLY PAYMENT ADMIN =================

@admin.register(MonthlyPayment)
class MonthlyPaymentAdmin(AdminMedia, admin.ModelAdmin):

    list_display = (
        "user",
        "property",
        "month",
        "rent_amount",
        "paid_amount",
        "late_fee",
        "status",
        "due_date",
    )

    search_fields = (
        "user__username",
        "property__name",
        "month",
    )

    list_filter = (
        "status",
        "due_date",
        "created_at",
    )

    ordering = ("-created_at",)

    readonly_fields = (
        "created_at",
    )


# ================= INSTALLMENT ADMIN =================

@admin.register(Installment)
class InstallmentAdmin(AdminMedia, admin.ModelAdmin):

    list_display = (
        "monthly_payment",
        "title",
        "amount",
        "due_date",
        "status",
        "paid_on",
    )

    search_fields = (
        "title",
        "monthly_payment__user__username",
    )

    list_filter = (
        "status",
        "due_date",
    )

    ordering = ("-due_date",)


# ================= PAYMENT NOTIFICATION ADMIN =================

@admin.register(PaymentNotification)
class PaymentNotificationAdmin(AdminMedia, admin.ModelAdmin):

    list_display = (
        "user",
        "title",
        "notification_type",
        "is_read",
        "created_at",
    )

    search_fields = (
        "user__username",
        "title",
        "message",
    )

    list_filter = (
        "notification_type",
        "is_read",
        "created_at",
    )

    ordering = ("-created_at",)