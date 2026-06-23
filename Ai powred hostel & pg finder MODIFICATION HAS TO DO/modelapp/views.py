from decimal import Decimal, InvalidOperation
import json
import os
from datetime import timedelta

import pandas as pd
import qrcode
from sklearn.linear_model import LinearRegression

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import *
from .models import (
    Notification,
    Property,
    PropertyImage,
    PropertyViewHistory,
    Review,
    Wishlist,
    UserProfile,
    Booking,
    MonthlyPayment,
    Installment,
    PaymentNotification,
)

try:
    from .models import (
        Tenant,
        PaymentDetails,
        OwnerNotification,
        ReviewReply,
        PropertyPromotion,
        OccupancyTrend,
    )
except Exception:
    Tenant = None
    PaymentDetails = None
    OwnerNotification = None
    ReviewReply = None
    PropertyPromotion = None
    OccupancyTrend = None

from .ml.nlp import parse_query, query_to_vector
from .ml.recommender import get_recommendations, train_model
from .recommender import recommend_properties


User = get_user_model()


# =====================================================
# HELPERS
# =====================================================

def safe_decimal(value, default="0"):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal(default)


def get_user_role(user):
    profile = getattr(user, "userprofile", None)

    if not profile:
        return "user"

    return str(getattr(profile, "role", "user")).strip().lower()


def is_owner(user):
    return get_user_role(user) == "owner"


def redirect_user_by_role(user):
    if user.is_superuser or user.is_staff:
        return redirect("modelapp:admin_dashboard")

    if is_owner(user):
        return redirect("modelapp:owner_dashboard")

    return redirect("modelapp:user_dashboard")


def get_unread_notifications_count(user):
    if not user.is_authenticated:
        return 0

    normal_count = Notification.objects.filter(
        user=user,
        is_read=False
    ).count()

    payment_count = PaymentNotification.objects.filter(
        user=user,
        is_read=False
    ).count()

    return normal_count + payment_count


def create_payment_reminders_for_user(user):
    today = timezone.now().date()

    payments = MonthlyPayment.objects.filter(
        user=user
    ).exclude(status="Paid")

    for payment in payments:
        days_left = (payment.due_date - today).days

        if days_left == 7:
            PaymentNotification.objects.get_or_create(
                user=payment.user,
                title="Rent Due Soon",
                message=f"Your rent of ₹{payment.rent_amount} for {payment.month} is due in 7 days.",
                notification_type="Reminder",
            )

        elif days_left == 3:
            PaymentNotification.objects.get_or_create(
                user=payment.user,
                title="Rent Due Reminder",
                message=f"Your rent of ₹{payment.rent_amount} for {payment.month} is due in 3 days.",
                notification_type="Warning",
            )

        elif days_left == 0:
            PaymentNotification.objects.get_or_create(
                user=payment.user,
                title="Rent Due Today",
                message=f"Your rent of ₹{payment.rent_amount} for {payment.month} is due today.",
                notification_type="Warning",
            )

        elif days_left < 0:
            overdue_days = abs(days_left)
            payment.late_fee = Decimal(overdue_days) * Decimal("100")
            payment.status = "Overdue"
            payment.save()

            PaymentNotification.objects.get_or_create(
                user=payment.user,
                title="Late Payment Alert",
                message=f"Your payment for {payment.month} is overdue. Late fee added: ₹{payment.late_fee}.",
                notification_type="Overdue",
            )

    installments = Installment.objects.filter(
        monthly_payment__user=user
    ).exclude(status="Paid")

    for installment in installments:
        days_left = (installment.due_date - today).days

        if days_left == 3:
            PaymentNotification.objects.get_or_create(
                user=user,
                title="Installment Due Soon",
                message=f"{installment.title} of ₹{installment.amount} is due in 3 days.",
                notification_type="Reminder",
            )

        elif days_left == 0:
            PaymentNotification.objects.get_or_create(
                user=user,
                title="Installment Due Today",
                message=f"{installment.title} of ₹{installment.amount} is due today.",
                notification_type="Warning",
            )

        elif days_left < 0:
            installment.status = "Overdue"
            installment.save()

            PaymentNotification.objects.get_or_create(
                user=user,
                title="Installment Overdue",
                message=f"{installment.title} of ₹{installment.amount} is overdue.",
                notification_type="Overdue",
            )


# =====================================================
# AUTO AI FEATURES
# =====================================================

def generate_ai_features(property_obj):
    facility_fields = [
        "wifi", "food", "ac", "parking", "laundry",
        "power_backup", "cctv", "security_guard",
        "biometric_entry", "water_supply", "electricity_supply",
        "study_table", "cleaning_service", "hot_water",
        "fridge", "washing_machine", "wardrobe",
        "attached_bathroom", "gym", "study_room",
    ]

    facilities_count = 0

    for field in facility_fields:
        if getattr(property_obj, field, False):
            facilities_count += 1

    city = property_obj.city or "your city"
    area = property_obj.area or property_obj.location or "prime location"
    property_type = property_obj.property_type or "Property"
    price = safe_decimal(property_obj.price)

    property_obj.ai_title = f"Safe and Comfortable {property_type} in {area}, {city}"

    if price <= Decimal("5000"):
        property_obj.ai_rent_suggestion = "Budget Friendly"
    elif price <= Decimal("8000"):
        property_obj.ai_rent_suggestion = "Fair Price"
    else:
        property_obj.ai_rent_suggestion = "Premium Price"

    safety_score = 0

    if getattr(property_obj, "cctv", False):
        safety_score += 25
    if getattr(property_obj, "security_guard", False):
        safety_score += 25
    if getattr(property_obj, "biometric_entry", False):
        safety_score += 25
    if getattr(property_obj, "girls_safety_verified", False):
        safety_score += 25

    if safety_score >= 75:
        property_obj.ai_safety_score = "Excellent Safety"
    elif safety_score >= 50:
        property_obj.ai_safety_score = "Good Safety"
    elif safety_score >= 25:
        property_obj.ai_safety_score = "Average Safety"
    else:
        property_obj.ai_safety_score = "Needs Improvement"

    if facilities_count >= 15:
        property_obj.ai_listing_quality = "Premium Listing"
    elif facilities_count >= 10:
        property_obj.ai_listing_quality = "Highly Recommended"
    elif facilities_count >= 5:
        property_obj.ai_listing_quality = "Good Listing"
    else:
        property_obj.ai_listing_quality = "Basic Listing"

    if property_obj.gender_allowed == "Girls":
        property_obj.ai_best_match = "Best for Girls"
    elif property_obj.gender_allowed == "Boys":
        property_obj.ai_best_match = "Best for Boys"
    elif price <= Decimal("6000"):
        property_obj.ai_best_match = "Best for Budget Stay"
    elif price >= Decimal("10000"):
        property_obj.ai_best_match = "Best for Premium Stay"
    else:
        property_obj.ai_best_match = "Best for College Students"

    nearby_items = []

    nearby_fields = {
        "nearby_college": "college",
        "nearby_hospital": "hospital",
        "nearby_bus_stop": "bus stop",
        "nearby_railway": "railway station",
        "nearby_market": "market",
        "nearby_food": "food places",
        "nearby_medical": "medical store",
        "nearby_atm": "ATM",
        "nearby_library": "library",
        "nearby_police": "police station",
        "nearby_public_place": "public place",
        "nearby_auto_stand": "auto stand",
    }

    for field, label in nearby_fields.items():
        if getattr(property_obj, field, ""):
            nearby_items.append(label)

    if nearby_items:
        property_obj.ai_nearby_suggestion = "Nearby essentials available: " + ", ".join(nearby_items)
    else:
        property_obj.ai_nearby_suggestion = "Nearby essentials are not added yet."

    property_obj.ai_description = (
        f"{property_obj.name} is a {property_type} located in {area}, {city}. "
        f"The rent starts from ₹{price}. This listing includes useful facilities, "
        f"safety features and nearby essentials for students."
    )

    property_obj.ai_price_estimator = True
    property_obj.ai_smart_recommendation = True
    property_obj.ai_auto_description = True
    property_obj.ai_photo_quality_check = True
    property_obj.ai_duplicate_check = True
    property_obj.ai_trust_badge = True
    property_obj.ai_area_demand_check = True
    property_obj.ai_booking_prediction = True
    property_obj.ai_student_match_score = True

    property_obj.save()


# =====================================================
# SIGNUP
# =====================================================

def signup_view(request):
    if request.user.is_authenticated:
        return redirect_user_by_role(request.user)

    if request.method == "POST":
        form = SignupForm(request.POST, request.FILES)

        if form.is_valid():
            user = form.save()
            selected_role = request.POST.get("role", "user").strip().lower()

            profile = getattr(user, "userprofile", None)

            if profile:
                profile.role = selected_role
                profile.phone = form.cleaned_data.get("phone")
                profile.aadhaar_number = form.cleaned_data.get("aadhaar_number")
                profile.id_proof = form.cleaned_data.get("id_proof")
                profile.is_verified = False
                profile.save()
            else:
                UserProfile.objects.create(
                    user=user,
                    phone=form.cleaned_data.get("phone"),
                    aadhaar_number=form.cleaned_data.get("aadhaar_number"),
                    id_proof=form.cleaned_data.get("id_proof"),
                    role=selected_role,
                    is_verified=False,
                )

            login(request, user)

            if selected_role == "owner":
                messages.success(request, "Owner account created successfully.")
                return redirect("modelapp:owner_dashboard")

            messages.success(request, "Account created successfully.")
            return redirect("modelapp:user_dashboard")

        messages.error(request, "Please correct the form errors.")

    else:
        form = SignupForm()

    return render(request, "registration/signup.html", {"form": form})


# =====================================================
# LOGIN
# =====================================================

def login_view(request):
    if request.user.is_authenticated:
        return redirect_user_by_role(request.user)

    form = LoginForm(request.POST or None)

    if request.method == "POST":
        username_or_email = request.POST.get("username", "").strip()
        password = request.POST.get("password", "").strip()

        user = authenticate(request, username=username_or_email, password=password)

        if user is None:
            try:
                user_obj = User.objects.get(email=username_or_email)
                user = authenticate(request, username=user_obj.username, password=password)
            except User.DoesNotExist:
                user = None

        if user is None:
            messages.error(request, "Invalid username/email or password.")
            return render(request, "registration/login.html", {"form": form})

        login(request, user)
        return redirect_user_by_role(user)

    return render(request, "registration/login.html", {"form": form})


# =====================================================
# LOGOUT
# =====================================================

@login_required
def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect("modelapp:login")


# =====================================================
# ADMIN DASHBOARD
# =====================================================

@login_required
def admin_dashboard(request):
    if not (request.user.is_staff or request.user.is_superuser):
        messages.error(request, "You are not allowed to access admin dashboard.")
        return redirect_user_by_role(request.user)

    total_users = User.objects.count()
    total_properties = Property.objects.count()
    total_bookings = Booking.objects.count()
    total_wishlist = Wishlist.objects.count()
    total_notifications = Notification.objects.count() + PaymentNotification.objects.count()
    total_reviews = Review.objects.count()

    paid_bookings = Booking.objects.filter(payment_status="Paid").count()
    pending_bookings = Booking.objects.filter(payment_status="Pending").count()
    partial_bookings = Booking.objects.filter(payment_status="Partial").count()
    failed_bookings = Booking.objects.filter(payment_status="Failed").count()

    confirmed_bookings = Booking.objects.filter(booking_status="Confirmed").count()
    pending_booking_status = Booking.objects.filter(booking_status="Pending").count()
    cancelled_bookings = Booking.objects.filter(booking_status="Cancelled").count()

    total_revenue = sum(safe_decimal(booking.amount_paid) for booking in Booking.objects.all())
    pending_revenue = sum(safe_decimal(booking.remaining_amount) for booking in Booking.objects.all())

    pending_approvals = UserProfile.objects.filter(role__iexact="owner", is_verified=False).count()
    verified_owners = UserProfile.objects.filter(role__iexact="owner", is_verified=True).count()

    verified_properties = Property.objects.filter(owner_verified=True).count()
    unverified_properties = Property.objects.filter(owner_verified=False).count()

    properties_without_images = Property.objects.filter(images__isnull=True).distinct().count()

    properties_without_map = Property.objects.filter(
        Q(map_link="") | Q(map_link__isnull=True)
    ).count()

    low_rated_properties = Property.objects.filter(
        average_rating__gt=0,
        average_rating__lt=3
    ).count()

    high_price_properties = Property.objects.filter(price__gt=10000).count()

    risky_properties = (
        properties_without_images +
        properties_without_map +
        low_rated_properties +
        high_price_properties
    )

    complaints = Review.objects.filter(rating__lte=2).count()

    city_data = (
        Property.objects.values("city")
        .annotate(count=Count("id"))
        .order_by("-count")
    )

    city_labels = [item["city"] or "Unknown" for item in city_data]
    city_counts = [item["count"] for item in city_data]

    booking_status_labels = ["Paid", "Pending", "Partial", "Failed"]
    booking_status_counts = [
        paid_bookings,
        pending_bookings,
        partial_bookings,
        failed_bookings,
    ]

    recent_bookings = (
        Booking.objects.select_related("user", "property")
        .order_by("-created_at")[:5]
    )

    recent_properties = Property.objects.order_by("-created_at")[:5]

    recent_reviews = (
        Review.objects.select_related("user", "property")
        .order_by("-created_at")[:5]
    )

    recent_users = User.objects.order_by("-date_joined")[:5]

    admin_alerts = []

    if pending_approvals > 0:
        admin_alerts.append(f"{pending_approvals} owner accounts are waiting for verification.")

    if properties_without_images > 0:
        admin_alerts.append(f"{properties_without_images} properties do not have proper images.")

    if properties_without_map > 0:
        admin_alerts.append(f"{properties_without_map} properties do not have map links.")

    if low_rated_properties > 0:
        admin_alerts.append(f"{low_rated_properties} properties have low ratings below 3 stars.")

    if pending_bookings > 0:
        admin_alerts.append(f"{pending_bookings} bookings have pending payments.")

    if complaints > 0:
        admin_alerts.append(f"{complaints} complaints or low reviews need admin attention.")

    if not admin_alerts:
        admin_alerts.append("Everything looks good. No serious admin alerts right now.")

    context = {
        "total_users": total_users,
        "total_properties": total_properties,
        "total_bookings": total_bookings,
        "total_payments": paid_bookings + pending_bookings + partial_bookings + failed_bookings,
        "total_wishlist": total_wishlist,
        "total_notifications": total_notifications,
        "total_reviews": total_reviews,
        "paid_bookings": paid_bookings,
        "pending_bookings": pending_bookings,
        "partial_bookings": partial_bookings,
        "failed_bookings": failed_bookings,
        "confirmed_bookings": confirmed_bookings,
        "pending_booking_status": pending_booking_status,
        "cancelled_bookings": cancelled_bookings,
        "total_revenue": total_revenue,
        "pending_revenue": pending_revenue,
        "pending_approvals": pending_approvals,
        "verified_owners": verified_owners,
        "verified_properties": verified_properties,
        "unverified_properties": unverified_properties,
        "properties_without_images": properties_without_images,
        "properties_without_map": properties_without_map,
        "low_rated_properties": low_rated_properties,
        "high_price_properties": high_price_properties,
        "risky_properties": risky_properties,
        "complaints": complaints,
        "city_labels": json.dumps(city_labels),
        "city_counts": json.dumps(city_counts),
        "booking_status_labels": json.dumps(booking_status_labels),
        "booking_status_counts": json.dumps(booking_status_counts),
        "recent_bookings": recent_bookings,
        "recent_properties": recent_properties,
        "recent_reviews": recent_reviews,
        "recent_users": recent_users,
        "admin_alerts": admin_alerts,
        "unread_count": get_unread_notifications_count(request.user),
    }

    return render(request, "modelapp/admin_dashboard.html", context)


# =====================================================
# OWNER DASHBOARD
# =====================================================

@login_required
def owner_dashboard(request):
    if request.user.is_staff or request.user.is_superuser:
        return redirect("modelapp:admin_dashboard")

    if not is_owner(request.user):
        messages.error(request, "You are not allowed to access owner dashboard.")
        return redirect("modelapp:user_dashboard")

    profile = getattr(request.user, "userprofile", None)

    if profile and not profile.is_verified:
        messages.warning(request, "Your owner account is pending admin verification.")

    owner_properties_qs = Property.objects.filter(owner=request.user)

    total_properties = owner_properties_qs.count()
    total_bookings = Booking.objects.filter(property__owner=request.user).count()
    total_reviews = Review.objects.filter(property__owner=request.user).count()

    recent_bookings = (
        Booking.objects.filter(property__owner=request.user)
        .select_related("user", "property")
        .order_by("-created_at")[:5]
    )

    recent_reviews = (
        Review.objects.filter(property__owner=request.user)
        .select_related("user", "property")
        .order_by("-created_at")[:5]
    )

    context = {
        "owner_properties": owner_properties_qs,
        "total_properties": total_properties,
        "total_bookings": total_bookings,
        "total_reviews": total_reviews,
        "recent_bookings": recent_bookings,
        "recent_reviews": recent_reviews,
        "is_verified": profile.is_verified if profile else False,
        "unread_count": get_unread_notifications_count(request.user),
    }

    return render(request, "modelapp/owner/dashboard.html", context)


# =====================================================
# PRICE MODEL
# =====================================================

def train_price_model(properties):
    data = []

    for p in properties:
        data.append({
            "price": float(p.price or 0),
            "wifi": int(bool(p.wifi)),
            "food": int(bool(p.food)),
            "ac": int(bool(p.ac)),
        })

    if not data:
        return None

    df = pd.DataFrame(data)

    X = df[["wifi", "food", "ac"]]
    y = df["price"]

    model = LinearRegression()
    model.fit(X, y)

    return model


# =====================================================
# USER DASHBOARD
# =====================================================

@login_required
def dashboard(request):
    if request.user.is_staff or request.user.is_superuser:
        return redirect("modelapp:admin_dashboard")

    if is_owner(request.user):
        return redirect("modelapp:owner_dashboard")

    create_payment_reminders_for_user(request.user)

    properties = Property.objects.all()

    total_properties = properties.count()
    avg_price = properties.aggregate(Avg("price"))["price__avg"] or 0
    wifi_count = properties.filter(wifi=True).count()

    location_qs = (
        properties.values("location")
        .annotate(count=Count("id"))
        .order_by("-count")
    )

    location_labels = [item["location"] for item in location_qs]
    location_data = [item["count"] for item in location_qs]

    price_ranges = {
        "3000-5000": 0,
        "5001-7000": 0,
        "7001+": 0,
    }

    for p in properties:
        price = safe_decimal(p.price)

        if Decimal("3000") <= price <= Decimal("5000"):
            price_ranges["3000-5000"] += 1
        elif Decimal("5001") <= price <= Decimal("7000"):
            price_ranges["5001-7000"] += 1
        else:
            price_ranges["7001+"] += 1

    model = train_price_model(properties)
    predicted_price = 0

    if model:
        sample_input = pd.DataFrame(
            [[1, 1, 1]],
            columns=["wifi", "food", "ac"]
        )
        predicted_price = int(model.predict(sample_input)[0])

    popular_qs = (
        PropertyViewHistory.objects
        .values("property__name")
        .annotate(count=Count("id"))
        .order_by("-count")[:5]
    )

    popular_labels = [p["property__name"] for p in popular_qs]
    popular_data = [p["count"] for p in popular_qs]

    insights = []

    if total_properties > 0:
        if wifi_count / total_properties < 0.5:
            insights.append("Most properties lack WiFi — opportunity to improve listings.")

        if avg_price > 7000:
            insights.append("Market is showing premium pricing trend.")

        if location_labels:
            insights.append(f"Highest listings are in {location_labels[0]}.")

    context = {
        "total_properties": total_properties,
        "avg_price": int(avg_price),
        "wifi_count": wifi_count,
        "location_labels": json.dumps(location_labels),
        "location_data": json.dumps(location_data),
        "price_labels": json.dumps(list(price_ranges.keys())),
        "price_data": json.dumps(list(price_ranges.values())),
        "popular_labels": json.dumps(popular_labels),
        "popular_data": json.dumps(popular_data),
        "predicted_price": predicted_price,
        "insights": insights,
        "unread_count": get_unread_notifications_count(request.user),
    }

    return render(request, "modelapp/user_dashboard.html", context)


user_dashboard = dashboard


# =====================================================
# PROPERTY LIST
# =====================================================

@login_required
def property_list(request):
    create_payment_reminders_for_user(request.user)

    properties = Property.objects.all()

    ai_query = request.GET.get("ai_query", "").strip()
    location = request.GET.get("location", "").strip()
    gender = request.GET.get("gender", "").strip()
    budget = request.GET.get("budget", "").strip()
    max_price = request.GET.get("price", "").strip()
    wifi = request.GET.get("wifi")
    food = request.GET.get("food")
    ac = request.GET.get("ac")
    room = request.GET.get("room", "").strip()

    city = request.GET.get("city", "").strip()
    area = request.GET.get("area", "").strip()
    search = request.GET.get("search", "").strip()

    city_areas = {
        "Belgaum": [
            "Tilakwadi", "Shahapur", "Camp", "Vadgaon", "Angol",
            "Udyambag", "Hindwadi", "Mahantesh Nagar", "RPD Cross", "Nehru Nagar"
        ],
        "Bangalore": [
            "Marathahalli", "Whitefield", "Electronic City", "BTM Layout",
            "Jayanagar", "Rajajinagar", "Koramangala", "Yelahanka"
        ],
        "Pune": [
            "Kothrud", "Hadapsar", "Viman Nagar", "Wakad",
            "Hinjewadi", "Baner", "Aundh"
        ],
        "Hubli": [
            "Vidyanagar", "Keshwapur", "Gokul Road", "Navanagar", "Deshpande Nagar"
        ],
        "Mysore": [
            "Kuvempunagar", "Vijay Nagar", "Saraswathipuram", "Gokulam"
        ],
    }

    if ai_query:
        properties = properties.filter(
            Q(name__icontains=ai_query) |
            Q(location__icontains=ai_query) |
            Q(description__icontains=ai_query) |
            Q(city__icontains=ai_query) |
            Q(area__icontains=ai_query) |
            Q(ai_title__icontains=ai_query) |
            Q(ai_description__icontains=ai_query) |
            Q(ai_best_match__icontains=ai_query)
        )

    if location:
        properties = properties.filter(
            Q(location__icontains=location) |
            Q(name__icontains=location)
        )

    if city:
        properties = properties.filter(city__iexact=city)

    if area:
        properties = properties.filter(area__iexact=area)

    if search:
        properties = properties.filter(
            Q(name__icontains=search) |
            Q(location__icontains=search) |
            Q(description__icontains=search) |
            Q(city__icontains=search) |
            Q(area__icontains=search) |
            Q(ai_title__icontains=search) |
            Q(ai_description__icontains=search)
        )

    if gender:
        if gender == "boys":
            properties = properties.filter(gender_allowed__in=["Boys", "Both"])
        elif gender == "girls":
            properties = properties.filter(gender_allowed__in=["Girls", "Both"])
        elif gender == "both":
            properties = properties.filter(gender_allowed="Both")

    if budget:
        try:
            min_budget, max_budget_value = budget.split("-")
            properties = properties.filter(
                price__gte=int(min_budget),
                price__lte=int(max_budget_value)
            )
        except ValueError:
            pass

    if max_price:
        try:
            properties = properties.filter(price__lte=int(max_price))
        except ValueError:
            pass

    if wifi:
        properties = properties.filter(wifi=True)

    if food:
        properties = properties.filter(food=True)

    if ac:
        properties = properties.filter(ac=True)

    if room == "single":
        properties = properties.filter(single_bed__gt=0)

    if room == "double":
        properties = properties.filter(double_bed__gt=0)

    user_preferences = {
        "location": area or city or location or ai_query,
        "city": city,
        "area": area,
        "search": search,
        "max_price": int(max_price) if max_price.isdigit() else None,
        "wifi": bool(wifi),
        "food": bool(food),
        "ac": bool(ac),
        "room": room,
        "gender": gender,
        "budget": budget,
    }

    properties = recommend_properties(properties, user_preferences)

    wishlist_ids = list(
        Wishlist.objects.filter(user=request.user).values_list("property_id", flat=True)
    )

    context = {
        "properties": properties,
        "cities": list(city_areas.keys()),
        "city_areas": city_areas,
        "selected_city": city,
        "selected_area": area,
        "selected_search": search,
        "selected_location": location,
        "selected_gender": gender,
        "selected_budget": budget,
        "selected_price": max_price,
        "selected_wifi": wifi,
        "selected_food": food,
        "selected_ac": ac,
        "selected_room": room,
        "wishlist_ids": wishlist_ids,
        "ai_query": ai_query,
        "ai_banner_text": "Select city first, then choose area to get exact local property results.",
        "unread_count": get_unread_notifications_count(request.user),
    }

    return render(request, "modelapp/property_list.html", context)


# =====================================================
# PROPERTY DETAIL
# =====================================================

@login_required
def property_detail(request, id):
    create_payment_reminders_for_user(request.user)

    property_obj = get_object_or_404(Property, id=id)

    PropertyViewHistory.objects.get_or_create(user=request.user, property=property_obj)

    nearby_places = [
        {"name": "College", "distance": property_obj.nearby_college},
        {"name": "Hospital", "distance": property_obj.nearby_hospital},
        {"name": "Bus Stop", "distance": property_obj.nearby_bus_stop},
        {"name": "Railway Station", "distance": property_obj.nearby_railway},
        {"name": "Market", "distance": property_obj.nearby_market},
        {"name": "Food Place", "distance": property_obj.nearby_food},
        {"name": "Medical Store", "distance": property_obj.nearby_medical},
        {"name": "ATM", "distance": property_obj.nearby_atm},
    ]

    nearby_places = [place for place in nearby_places if place["distance"]]

    if request.method == "POST":
        rating = request.POST.get("rating")
        comment = request.POST.get("comment", "").strip()

        if rating and comment:
            Review.objects.update_or_create(
                user=request.user,
                property=property_obj,
                defaults={
                    "rating": int(rating),
                    "comment": comment,
                },
            )

            avg = property_obj.reviews.aggregate(Avg("rating"))["rating__avg"]
            property_obj.average_rating = round(avg, 1) if avg else 0
            property_obj.save()

            Notification.objects.create(
                user=request.user,
                message=f"Your review for {property_obj.name} was added successfully ⭐"
            )

            return redirect("modelapp:property_detail", id=id)

    reviews = property_obj.reviews.all().order_by("-created_at")

    is_wishlisted = Wishlist.objects.filter(
        user=request.user,
        property=property_obj
    ).exists()

    return render(request, "modelapp/property_detail.html", {
        "property": property_obj,
        "reviews": reviews,
        "is_wishlisted": is_wishlisted,
        "nearby_places": nearby_places,
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# BOOKING
# =====================================================

@login_required
def book_property(request, id):
    create_payment_reminders_for_user(request.user)

    property_obj = get_object_or_404(Property, id=id)

    months = 1
    rent_total = Decimal("0")
    food_total = Decimal("0")
    total = Decimal("0")

    if request.method == "POST":
        try:
            months = int(request.POST.get("months", 1))
            if months < 1:
                months = 1
        except ValueError:
            months = 1

        rent = safe_decimal(property_obj.price)
        deposit = safe_decimal(getattr(property_obj, "deposit_amount", 0))
        install = safe_decimal(getattr(property_obj, "installation_fee", 0))

        rent_total = rent * months
        food_total = Decimal("0")
        total = rent_total + deposit + install + food_total

        request.session["booking_total"] = float(total)
        request.session["booking_months"] = months
        request.session["rent_total"] = float(rent_total)
        request.session["food_total"] = float(food_total)
        request.session["booking_property_id"] = property_obj.id

        Notification.objects.create(
            user=request.user,
            message=f"You started booking for {property_obj.name} 🎉"
        )

    return render(request, "modelapp/book_property.html", {
        "property": property_obj,
        "months": months,
        "rent_total": rent_total,
        "food_total": food_total,
        "total": total,
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# PAYMENT
# =====================================================

@login_required
def payment_view(request, id):
    create_payment_reminders_for_user(request.user)

    property_obj = get_object_or_404(Property, id=id)

    checkin = request.GET.get("checkin", "-")

    try:
        duration = int(request.GET.get("duration", 1))
        if duration < 1:
            duration = 1
    except (TypeError, ValueError):
        duration = 1

    meal_plan = request.GET.get("meal_plan", "No Meals")

    meal_monthly_cost = safe_decimal(request.GET.get("meal_monthly_cost", 0))
    meal_cost = safe_decimal(request.GET.get("meal_cost", 0))
    room_rent_total = safe_decimal(request.GET.get("room_rent_total", 0))
    deposit_amount = safe_decimal(request.GET.get("deposit", 0))
    installation_fee = safe_decimal(request.GET.get("installation", 0))
    url_total = safe_decimal(request.GET.get("total", 0))

    if room_rent_total <= 0:
        room_rent_total = safe_decimal(property_obj.price) * duration

    if meal_cost <= 0 and meal_monthly_cost > 0:
        meal_cost = meal_monthly_cost * duration

    if deposit_amount <= 0:
        deposit_amount = safe_decimal(getattr(property_obj, "deposit_amount", 0))

    if installation_fee <= 0:
        installation_fee = safe_decimal(getattr(property_obj, "installation_fee", 0))

    calculated_total = room_rent_total + meal_cost + deposit_amount + installation_fee
    total = url_total if url_total > 0 else calculated_total

    remaining_amount_preview = total - deposit_amount
    if remaining_amount_preview < 0:
        remaining_amount_preview = Decimal("0")

    first_installment_preview = (remaining_amount_preview / Decimal("2")).quantize(Decimal("0.01"))
    second_installment_preview = remaining_amount_preview - first_installment_preview

    request.session["booking_checkin"] = checkin
    request.session["booking_duration"] = duration
    request.session["booking_meal_plan"] = meal_plan
    request.session["booking_meal_monthly_cost"] = float(meal_monthly_cost)
    request.session["booking_meal_cost"] = float(meal_cost)
    request.session["booking_room_rent_total"] = float(room_rent_total)
    request.session["booking_deposit"] = float(deposit_amount)
    request.session["booking_installation"] = float(installation_fee)
    request.session["booking_total"] = float(total)
    request.session["booking_property_id"] = property_obj.id

    upi_id = "sakshisambhaji740@okicici"

    if request.method == "POST":
        payment_option = request.POST.get("payment_option", "full")

        if payment_option == "full":
            selected_amount = total
            payment_status = "Pending"
            booking_status = "Pending"
            payment_message = f"Payment submitted for {property_obj.name}. Waiting for admin approval ✅"

        elif payment_option == "deposit":
            selected_amount = deposit_amount
            payment_status = "Partial"
            booking_status = "Pending"
            payment_message = f"Deposit payment submitted for {property_obj.name}. Waiting for admin approval 🏦"

        elif payment_option == "property":
            selected_amount = Decimal("0")
            payment_status = "Pending"
            booking_status = "Pending"
            payment_message = f"Pay at property selected for {property_obj.name} 🏠"

        else:
            selected_amount = total
            payment_status = "Pending"
            booking_status = "Pending"
            payment_message = f"Payment submitted for {property_obj.name}. Waiting for admin approval ✅"

        remaining_amount = total - selected_amount
        if remaining_amount < 0:
            remaining_amount = Decimal("0")

        Booking.objects.create(
            user=request.user,
            property=property_obj,
            total_amount=total,
            amount_paid=selected_amount,
            remaining_amount=remaining_amount,
            payment_option=payment_option,
            payment_status=payment_status,
            booking_status=booking_status,
        )

        current_month = timezone.now().strftime("%B %Y")
        due_date = timezone.now().date() + timedelta(days=30)

        monthly_payment = MonthlyPayment.objects.create(
            user=request.user,
            property=property_obj,
            month=current_month,
            rent_amount=room_rent_total + meal_cost + installation_fee,
            deposit_amount=deposit_amount,
            paid_amount=selected_amount,
            due_date=due_date,
            status="Paid" if remaining_amount == 0 else "Partially Paid",
        )

        if remaining_amount > 0 and payment_option == "deposit":
            first_due = timezone.now().date() + timedelta(days=15)
            second_due = timezone.now().date() + timedelta(days=30)

            first_installment = (remaining_amount / Decimal("2")).quantize(Decimal("0.01"))
            second_installment = remaining_amount - first_installment

            Installment.objects.create(
                monthly_payment=monthly_payment,
                title="1st Installment",
                amount=first_installment,
                due_date=first_due,
                status="Pending",
            )

            Installment.objects.create(
                monthly_payment=monthly_payment,
                title="2nd Installment",
                amount=second_installment,
                due_date=second_due,
                status="Pending",
            )

            PaymentNotification.objects.create(
                user=request.user,
                title="💳 Installment Plan Created",
                message=(
                    f"Remaining amount ₹{remaining_amount} divided into 2 installments: "
                    f"₹{first_installment} and ₹{second_installment}."
                ),
                notification_type="Reminder",
            )

        PaymentNotification.objects.create(
            user=request.user,
            title="✅ Payment Submitted",
            message=payment_message,
            notification_type="Success",
        )

        Notification.objects.create(
            user=request.user,
            message=payment_message,
        )

        request.session["payment_option"] = payment_option
        request.session["selected_amount"] = float(selected_amount)
        request.session["remaining_amount"] = float(remaining_amount)
        request.session["payment_status"] = payment_status

        return redirect("modelapp:payment_success", id=property_obj.id)

    return render(request, "modelapp/payment.html", {
        "property": property_obj,
        "checkin": checkin,
        "duration": duration,
        "meal_plan": meal_plan,
        "meal_monthly_cost": meal_monthly_cost,
        "meal_cost": meal_cost,
        "room_rent_total": room_rent_total,
        "deposit_amount": deposit_amount,
        "installation_fee": installation_fee,
        "total": total,
        "remaining_amount": remaining_amount_preview,
        "first_installment": first_installment_preview,
        "second_installment": second_installment_preview,
        "upi_id": upi_id,
        "payment_method": "UPI",
        "unread_count": get_unread_notifications_count(request.user),
    })

@login_required
def payment_success(request, id):
    property_obj = get_object_or_404(Property, id=id)

    return render(request, "modelapp/payment_success.html", {
        "property": property_obj,
        "payment_option": request.session.get("payment_option", "full"),
        "selected_amount": request.session.get("selected_amount", 0),
        "remaining_amount": request.session.get("remaining_amount", 0),
        "payment_status": request.session.get("payment_status", "Pending"),
        "checkin": request.session.get("booking_checkin", "-"),
        "duration": request.session.get("booking_duration", 1),
        "meal_plan": request.session.get("booking_meal_plan", "No Meals"),
        "meal_monthly_cost": request.session.get("booking_meal_monthly_cost", 0),
        "meal_cost": request.session.get("booking_meal_cost", 0),
        "room_rent_total": request.session.get("booking_room_rent_total", 0),
        "deposit_amount": request.session.get("booking_deposit", 0),
        "installation_fee": request.session.get("booking_installation", 0),
        "total": request.session.get("booking_total", 0),
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# MONTHLY PAYMENT HISTORY
# =====================================================

@login_required
def monthly_payment_history(request):
    create_payment_reminders_for_user(request.user)

    payments = (
        MonthlyPayment.objects
        .filter(user=request.user)
        .select_related("property")
        .order_by("-created_at")
    )

    return render(request, "modelapp/monthly_payment_history.html", {
        "payments": payments,
        "unread_count": get_unread_notifications_count(request.user),
    })


@login_required
def installment_history(request, payment_id):
    payment = get_object_or_404(
        MonthlyPayment,
        id=payment_id,
        user=request.user
    )

    installments = payment.installments.all().order_by("due_date")

    return render(request, "modelapp/installment_history.html", {
        "payment": payment,
        "installments": installments,
        "unread_count": get_unread_notifications_count(request.user),
    })


@login_required
def pay_installment(request, installment_id):
    installment = get_object_or_404(
        Installment,
        id=installment_id,
        monthly_payment__user=request.user
    )

    payment = installment.monthly_payment

    if request.method == "POST":
        if installment.status != "Paid":
            installment.status = "Paid"
            installment.paid_on = timezone.now()
            installment.save()

            payment.paid_amount = safe_decimal(payment.paid_amount) + safe_decimal(installment.amount)

            if payment.remaining_amount() <= 0:
                payment.status = "Paid"
            else:
                payment.status = "Partially Paid"

            payment.save()

            PaymentNotification.objects.create(
                user=request.user,
                title="Installment Paid",
                message=f"{installment.title} of ₹{installment.amount} paid successfully.",
                notification_type="Success",
            )

            Notification.objects.create(
                user=request.user,
                message=f"{installment.title} paid successfully ✅"
            )

            messages.success(request, "Installment paid successfully.")

        return redirect("modelapp:installment_history", payment_id=payment.id)

    return render(request, "modelapp/pay_installment.html", {
        "installment": installment,
        "payment": payment,
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# HISTORY
# =====================================================

@login_required
def view_history(request):
    create_payment_reminders_for_user(request.user)

    history = PropertyViewHistory.objects.filter(user=request.user).order_by("-viewed_at")

    seen = set()
    unique_properties = []

    for item in history:
        if item.property.id not in seen:
            unique_properties.append(item.property)
            seen.add(item.property.id)

    return render(request, "modelapp/view_history.html", {
        "properties": unique_properties,
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# CHATBOT
# =====================================================

def chatbot(request):
    message = request.GET.get("message", "").strip()

    if not message:
        return JsonResponse({
            "reply": "Hello! Ask me something like girls PG under 7000 with food and wifi 😊"
        })

    filters = parse_query(message)
    queryset = Property.objects.all()

    if filters.get("pg"):
        queryset = queryset.filter(property_type="PG")

    if filters.get("hostel"):
        queryset = queryset.filter(property_type="Hostel")

    if filters.get("male"):
        queryset = queryset.filter(gender_allowed__in=["Boys", "Both"])

    if filters.get("female"):
        queryset = queryset.filter(gender_allowed__in=["Girls", "Both"])

    if filters.get("wifi"):
        queryset = queryset.filter(wifi=True)

    if filters.get("food"):
        queryset = queryset.filter(food=True)

    if filters.get("ac"):
        queryset = queryset.filter(ac=True)

    if filters.get("parking"):
        queryset = queryset.filter(parking=True)

    if filters.get("price"):
        queryset = queryset.filter(price__lte=filters["price"])

    properties = list(queryset)

    if not properties:
        return JsonResponse({"reply": "No matching properties found 😕"})

    try:
        model, X = train_model(properties)
        user_vector = query_to_vector(filters)
        recommendations = get_recommendations(model, X, properties, user_vector)
    except Exception:
        recommendations = properties[:3]

    top_properties = recommendations[:3]

    reply_lines = ["Here are some matching properties 👇"]

    for p in top_properties:
        reply_lines.append(f"{p.name} - ₹{p.price} - {p.location}")

    return JsonResponse({"reply": "\n".join(reply_lines)})


# =====================================================
# WISHLIST
# =====================================================

@login_required
def add_to_wishlist(request, id):
    property_obj = get_object_or_404(Property, id=id)

    wishlist_item, created = Wishlist.objects.get_or_create(
        user=request.user,
        property=property_obj
    )

    if created:
        Notification.objects.create(
            user=request.user,
            message=f"{property_obj.name} added to your wishlist ❤️"
        )
        return JsonResponse({"status": "added", "property_name": property_obj.name})

    wishlist_item.delete()

    Notification.objects.create(
        user=request.user,
        message=f"{property_obj.name} removed from your wishlist ❌"
    )

    return JsonResponse({"status": "removed", "property_name": property_obj.name})


@login_required
def wishlist_view(request):
    create_payment_reminders_for_user(request.user)

    wishlist_items = (
        Wishlist.objects
        .filter(user=request.user)
        .select_related("property")
        .order_by("-added_at")
    )

    return render(request, "modelapp/wishlist.html", {
        "wishlist_items": wishlist_items,
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# NOTIFICATIONS
# =====================================================

@login_required
def notifications_view(request):
    create_payment_reminders_for_user(request.user)

    normal_notifications = Notification.objects.filter(
        user=request.user
    ).order_by("-created_at")

    payment_notifications = PaymentNotification.objects.filter(
        user=request.user
    ).order_by("-created_at")

    if request.GET.get("mark_read") == "1":
        normal_notifications.update(is_read=True)
        payment_notifications.update(is_read=True)
        messages.success(request, "All notifications marked as read.")
        return redirect("modelapp:notifications")

    unread_count = (
        normal_notifications.filter(is_read=False).count()
        + payment_notifications.filter(is_read=False).count()
    )

    return render(request, "modelapp/notifications.html", {
        "notifications": normal_notifications,
        "payment_notifications": payment_notifications,
        "unread_count": unread_count,
    })

# =====================================================
# OWNER PROPERTIES
# =====================================================

@login_required
def owner_properties(request):
    if not is_owner(request.user):
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    owner_properties_qs = Property.objects.filter(owner=request.user).order_by("-created_at")

    properties_with_stats = []

    for prop in owner_properties_qs:
        bookings = Booking.objects.filter(property=prop)
        reviews = Review.objects.filter(property=prop)
        views = PropertyViewHistory.objects.filter(property=prop).count()
        wishlist_count = Wishlist.objects.filter(property=prop).count()

        occupancy = 0

        if prop.total_rooms and prop.total_rooms > 0:
            occupancy = ((prop.total_rooms - prop.available_rooms) / prop.total_rooms) * 100

        properties_with_stats.append({
            "property": prop,
            "bookings_count": bookings.count(),
            "reviews_count": reviews.count(),
            "avg_rating": prop.average_rating,
            "views_count": views,
            "wishlist_count": wishlist_count,
            "occupancy": round(occupancy, 1),
        })

    return render(request, "modelapp/owner/properties.html", {
        "properties_with_stats": properties_with_stats,
        "total_properties": owner_properties_qs.count(),
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# ADD PROPERTY
# =====================================================

@login_required
def add_property(request):
    if not is_owner(request.user):
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    profile = getattr(request.user, "userprofile", None)

    if request.method == "POST":
        form = PropertyForm(request.POST, request.FILES)

        if form.is_valid():
            property_obj = form.save(commit=False)

            property_obj.owner = request.user
            property_obj.owner_name = request.user.get_full_name() or request.user.username
            property_obj.owner_phone = getattr(profile, "phone", "")

            property_obj.nearby_college = request.POST.get("nearby_college", "")
            property_obj.nearby_hospital = request.POST.get("nearby_hospital", "")
            property_obj.nearby_bus_stop = request.POST.get("nearby_bus_stop", "")
            property_obj.nearby_railway = request.POST.get("nearby_railway", "")
            property_obj.nearby_market = request.POST.get("nearby_market", "")
            property_obj.nearby_food = request.POST.get("nearby_food", "")
            property_obj.nearby_medical = request.POST.get("nearby_medical", "")
            property_obj.nearby_atm = request.POST.get("nearby_atm", "")
            property_obj.nearby_library = request.POST.get("nearby_library", "")
            property_obj.nearby_police = request.POST.get("nearby_police", "")
            property_obj.nearby_public_place = request.POST.get("nearby_public_place", "")
            property_obj.nearby_auto_stand = request.POST.get("nearby_auto_stand", "")

            property_obj.sharing_type = request.POST.get("sharing_type", "")
            property_obj.occupancy_limit = request.POST.get("occupancy_limit") or 0
            property_obj.checkin_time = request.POST.get("checkin_time") or None
            property_obj.checkout_time = request.POST.get("checkout_time") or None
            property_obj.maintenance_contact = request.POST.get("maintenance_contact", "")
            property_obj.upi_id = request.POST.get("upi_id", "")
            property_obj.payment_method = request.POST.get("payment_method", "UPI Only")
            property_obj.refund_policy = request.POST.get("refund_policy", "")
            property_obj.house_rules = request.POST.get("house_rules", "")

            property_obj.study_table = bool(request.POST.get("study_table"))
            property_obj.cleaning_service = bool(request.POST.get("cleaning_service"))
            property_obj.hot_water = bool(request.POST.get("hot_water"))
            property_obj.fridge = bool(request.POST.get("fridge"))
            property_obj.washing_machine = bool(request.POST.get("washing_machine"))
            property_obj.wardrobe = bool(request.POST.get("wardrobe"))
            property_obj.attached_bathroom = bool(request.POST.get("attached_bathroom"))
            property_obj.gym = bool(request.POST.get("gym"))
            property_obj.study_room = bool(request.POST.get("study_room"))

            property_obj.student_only = bool(request.POST.get("student_only"))
            property_obj.girls_safety_verified = bool(request.POST.get("girls_safety_verified"))
            property_obj.owner_verified = bool(request.POST.get("owner_verified"))
            property_obj.visitor_allowed = bool(request.POST.get("visitor_allowed"))
            property_obj.late_entry_allowed = bool(request.POST.get("late_entry_allowed"))
            property_obj.online_booking_allowed = bool(request.POST.get("online_booking_allowed"))

            property_obj.save()

            images = request.FILES.getlist("images")

            for image in images:
                PropertyImage.objects.create(property=property_obj, image=image)

            generate_ai_features(property_obj)

            Notification.objects.create(
                user=request.user,
                message=f"Your property '{property_obj.name}' was added successfully with AI smart features."
            )

            messages.success(request, f"Property '{property_obj.name}' added successfully with auto AI features!")

            return redirect("modelapp:owner_properties")

        messages.error(request, "Please correct the form errors.")

    else:
        form = PropertyForm()

    return render(request, "modelapp/owner/add_property.html", {
        "form": form,
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# EDIT PROPERTY
# =====================================================

@login_required
def edit_property(request, id):
    property_obj = get_object_or_404(Property, id=id)

    if property_obj.owner != request.user:
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    if request.method == "POST":
        form = PropertyForm(request.POST, request.FILES, instance=property_obj)

        if form.is_valid():
            property_obj = form.save(commit=False)

            property_obj.nearby_college = request.POST.get("nearby_college", "")
            property_obj.nearby_hospital = request.POST.get("nearby_hospital", "")
            property_obj.nearby_bus_stop = request.POST.get("nearby_bus_stop", "")
            property_obj.nearby_railway = request.POST.get("nearby_railway", "")
            property_obj.nearby_market = request.POST.get("nearby_market", "")
            property_obj.nearby_food = request.POST.get("nearby_food", "")
            property_obj.nearby_medical = request.POST.get("nearby_medical", "")
            property_obj.nearby_atm = request.POST.get("nearby_atm", "")
            property_obj.nearby_library = request.POST.get("nearby_library", "")
            property_obj.nearby_police = request.POST.get("nearby_police", "")
            property_obj.nearby_public_place = request.POST.get("nearby_public_place", "")
            property_obj.nearby_auto_stand = request.POST.get("nearby_auto_stand", "")

            property_obj.sharing_type = request.POST.get("sharing_type", "")
            property_obj.occupancy_limit = request.POST.get("occupancy_limit") or 0
            property_obj.checkin_time = request.POST.get("checkin_time") or None
            property_obj.checkout_time = request.POST.get("checkout_time") or None
            property_obj.maintenance_contact = request.POST.get("maintenance_contact", "")
            property_obj.upi_id = request.POST.get("upi_id", "")
            property_obj.payment_method = request.POST.get("payment_method", "UPI Only")
            property_obj.refund_policy = request.POST.get("refund_policy", "")
            property_obj.house_rules = request.POST.get("house_rules", "")

            property_obj.study_table = bool(request.POST.get("study_table"))
            property_obj.cleaning_service = bool(request.POST.get("cleaning_service"))
            property_obj.hot_water = bool(request.POST.get("hot_water"))
            property_obj.fridge = bool(request.POST.get("fridge"))
            property_obj.washing_machine = bool(request.POST.get("washing_machine"))
            property_obj.wardrobe = bool(request.POST.get("wardrobe"))
            property_obj.attached_bathroom = bool(request.POST.get("attached_bathroom"))
            property_obj.gym = bool(request.POST.get("gym"))
            property_obj.study_room = bool(request.POST.get("study_room"))

            property_obj.student_only = bool(request.POST.get("student_only"))
            property_obj.girls_safety_verified = bool(request.POST.get("girls_safety_verified"))
            property_obj.owner_verified = bool(request.POST.get("owner_verified"))
            property_obj.visitor_allowed = bool(request.POST.get("visitor_allowed"))
            property_obj.late_entry_allowed = bool(request.POST.get("late_entry_allowed"))
            property_obj.online_booking_allowed = bool(request.POST.get("online_booking_allowed"))

            property_obj.save()

            images = request.FILES.getlist("images")

            for image in images:
                PropertyImage.objects.create(property=property_obj, image=image)

            generate_ai_features(property_obj)

            messages.success(request, "Property updated successfully with refreshed AI features!")
            return redirect("modelapp:owner_properties")

        messages.error(request, "Please correct the form errors.")

    else:
        form = PropertyForm(instance=property_obj)

    return render(request, "modelapp/owner/edit_property.html", {
        "form": form,
        "property": property_obj,
        "images": property_obj.images.all(),
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# DELETE PROPERTY
# =====================================================

@login_required
def delete_property(request, id):
    property_obj = get_object_or_404(Property, id=id)

    if property_obj.owner != request.user:
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    if request.method == "POST":
        property_name = property_obj.name
        property_obj.delete()
        messages.success(request, f"Property '{property_name}' deleted successfully!")
        return redirect("modelapp:owner_properties")

    return render(request, "modelapp/owner/confirm_delete.html", {
        "property": property_obj,
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# OWNER BOOKINGS
# =====================================================

@login_required
def owner_bookings(request):
    if not is_owner(request.user):
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    bookings = (
        Booking.objects.filter(property__owner=request.user)
        .select_related("user", "property")
        .order_by("-created_at")
    )

    return render(request, "modelapp/owner/bookings.html", {
        "bookings": bookings,
        "total_bookings": bookings.count(),
        "completed_bookings": bookings.filter(booking_status="Confirmed").count(),
        "pending_bookings": bookings.filter(booking_status="Pending").count(),
        "unread_count": get_unread_notifications_count(request.user),
    })


@login_required
def approve_booking(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)

    if booking.property.owner != request.user:
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    if request.method == "POST":
        booking.booking_status = "Confirmed"
        booking.payment_status = "Paid"
        booking.save()

        Notification.objects.create(
            user=booking.user,
            message=f"Your booking for {booking.property.name} has been approved!"
        )

        PaymentNotification.objects.create(
            user=booking.user,
            title="Booking Approved",
            message=f"Your booking for {booking.property.name} has been approved by owner.",
            notification_type="Success",
        )

        if OwnerNotification:
            OwnerNotification.objects.create(
                owner=request.user,
                notification_type="booking",
                title="Booking Approved",
                message=f"You approved the booking for {booking.property.name}",
                related_booking=booking,
                related_property=booking.property
            )

        messages.success(request, "Booking approved successfully!")
        return redirect("modelapp:owner_bookings")

    return render(request, "modelapp/owner/confirm_approve.html", {
        "booking": booking,
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# OWNER EARNINGS
# =====================================================

@login_required
def owner_earnings(request):
    if not is_owner(request.user):
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    bookings = Booking.objects.filter(
        property__owner=request.user
    ).select_related("property", "user")

    total_earnings = sum(safe_decimal(b.amount_paid) for b in bookings)
    pending_payments = sum(
        safe_decimal(b.remaining_amount) for b in bookings if b.payment_status == "Pending"
    )
    completed_payments = bookings.filter(payment_status="Paid").count()

    last_12_months = []
    monthly_earnings = {}

    for i in range(11, -1, -1):
        date = timezone.now() - timedelta(days=30 * i)
        month_key = date.strftime("%Y-%m")
        last_12_months.append(month_key)
        monthly_earnings[month_key] = 0

    for booking in bookings:
        if booking.created_at:
            month_key = booking.created_at.strftime("%Y-%m")
            if month_key in monthly_earnings:
                monthly_earnings[month_key] += float(booking.amount_paid or 0)

    return render(request, "modelapp/owner/earnings.html", {
        "total_earnings": total_earnings,
        "pending_payments": pending_payments,
        "completed_payments": completed_payments,
        "bookings": bookings,
        "monthly_labels": json.dumps(last_12_months),
        "monthly_data": json.dumps([monthly_earnings.get(month, 0) for month in last_12_months]),
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# OWNER TENANTS
# =====================================================

@login_required
def owner_tenants(request):
    if Tenant is None:
        messages.error(request, "Tenant model is not available.")
        return redirect("modelapp:owner_dashboard")

    if not is_owner(request.user):
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    tenants = Tenant.objects.filter(
        property__owner=request.user
    ).select_related("property", "booking").order_by("-check_in_date")

    return render(request, "modelapp/owner/tenants.html", {
        "tenants": tenants,
        "active_tenants": tenants.filter(status="active").count(),
        "inactive_tenants": tenants.filter(status="inactive").count(),
        "total_tenants": tenants.count(),
        "unread_count": get_unread_notifications_count(request.user),
    })


@login_required
def add_tenant(request):
    if Tenant is None:
        messages.error(request, "Tenant model is not available.")
        return redirect("modelapp:owner_dashboard")

    if not is_owner(request.user):
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    if request.method == "POST":
        form = TenantForm(request.POST, request.FILES)

        if form.is_valid():
            tenant = form.save(commit=False)
            property_id = request.POST.get("property")
            property_obj = get_object_or_404(Property, id=property_id, owner=request.user)
            tenant.property = property_obj
            tenant.save()

            messages.success(request, f"Tenant '{tenant.name}' added successfully!")
            return redirect("modelapp:owner_tenants")

    else:
        form = TenantForm()

    owner_properties_qs = Property.objects.filter(owner=request.user)

    return render(request, "modelapp/owner/add_tenant.html", {
        "form": form,
        "properties": owner_properties_qs,
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# OWNER REVIEWS
# =====================================================

@login_required
def owner_reviews(request):
    if not is_owner(request.user):
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    reviews = Review.objects.filter(
        property__owner=request.user
    ).select_related("user", "property").order_by("-created_at")

    avg_rating = reviews.aggregate(Avg("rating"))["rating__avg"] or 0

    return render(request, "modelapp/owner/reviews.html", {
        "reviews": reviews,
        "avg_rating": round(avg_rating, 1),
        "total_reviews": reviews.count(),
        "positive_reviews": reviews.filter(rating__gte=4).count(),
        "unread_count": get_unread_notifications_count(request.user),
    })


@login_required
def reply_to_review(request, review_id):
    if ReviewReply is None:
        messages.error(request, "Review reply model is not available.")
        return redirect("modelapp:owner_reviews")

    review = get_object_or_404(Review, id=review_id)

    if review.property.owner != request.user:
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    if request.method == "POST":
        reply_text = request.POST.get("reply_text", "").strip()

        if reply_text:
            ReviewReply.objects.update_or_create(
                review=review,
                defaults={
                    "owner": request.user,
                    "reply_text": reply_text,
                }
            )

            Notification.objects.create(
                user=review.user,
                message=f"The owner of {review.property.name} replied to your review!"
            )

            messages.success(request, "Reply posted successfully!")
            return redirect("modelapp:owner_reviews")

    return render(request, "modelapp/owner/reply_review.html", {
        "review": review,
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# OWNER NOTIFICATIONS
# =====================================================

@login_required
def owner_notifications(request):
    if OwnerNotification is None:
        messages.error(request, "Owner notification model is not available.")
        return redirect("modelapp:owner_dashboard")

    if not is_owner(request.user):
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    notifications = OwnerNotification.objects.filter(owner=request.user).order_by("-created_at")
    unread_count = notifications.filter(is_read=False).count()

    if request.GET.get("mark_read"):
        notifications.update(is_read=True)
        unread_count = 0

    return render(request, "modelapp/owner/notifications.html", {
        "notifications": notifications,
        "unread_count": unread_count,
    })


# =====================================================
# OWNER ANALYTICS
# =====================================================

@login_required
def owner_analytics(request):
    if not is_owner(request.user):
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    owner_properties_qs = Property.objects.filter(owner=request.user)

    total_views = PropertyViewHistory.objects.filter(property__owner=request.user).count()
    total_wishlist = Wishlist.objects.filter(property__owner=request.user).count()
    total_bookings = Booking.objects.filter(property__owner=request.user).count()

    conversion_rate = (total_bookings / total_views * 100) if total_views > 0 else 0

    most_viewed = (
        PropertyViewHistory.objects
        .filter(property__owner=request.user)
        .values("property__name")
        .annotate(count=Count("id"))
        .order_by("-count")[:5]
    )

    most_viewed_labels = [p["property__name"] for p in most_viewed]
    most_viewed_data = [p["count"] for p in most_viewed]

    conversion_data = []

    for prop in owner_properties_qs:
        prop_views = PropertyViewHistory.objects.filter(property=prop).count()
        prop_bookings = Booking.objects.filter(property=prop).count()
        conv_rate = (prop_bookings / prop_views * 100) if prop_views > 0 else 0

        conversion_data.append({
            "name": prop.name,
            "conversion_rate": round(conv_rate, 1),
            "views": prop_views,
            "bookings": prop_bookings,
        })

    amenity_performance = []

    for prop in owner_properties_qs:
        amenities = []

        if prop.wifi:
            amenities.append("WiFi")
        if prop.food:
            amenities.append("Food")
        if prop.ac:
            amenities.append("AC")
        if prop.parking:
            amenities.append("Parking")
        if prop.cctv:
            amenities.append("CCTV")

        amenity_performance.append({
            "property": prop.name,
            "amenities": amenities,
            "rating": prop.average_rating,
        })

    return render(request, "modelapp/owner/analytics.html", {
        "total_views": total_views,
        "total_wishlist": total_wishlist,
        "total_bookings": total_bookings,
        "conversion_rate": round(conversion_rate, 1),
        "most_viewed_labels": json.dumps(most_viewed_labels),
        "most_viewed_data": json.dumps(most_viewed_data),
        "conversion_data": conversion_data,
        "amenity_performance": amenity_performance,
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# OWNER AI INSIGHTS
# =====================================================

@login_required
def owner_ai_insights(request):
    if not is_owner(request.user):
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    owner_properties_qs = Property.objects.filter(owner=request.user)

    insights = []
    recommendations = []

    for prop in owner_properties_qs:
        bookings = Booking.objects.filter(property=prop).count()
        avg_rating = prop.average_rating or 0

        similar_properties = Property.objects.filter(
            property_type=prop.property_type,
            city=prop.city,
            gender_allowed=prop.gender_allowed
        ).exclude(id=prop.id)

        if similar_properties.exists():
            avg_similar_price = similar_properties.aggregate(Avg("price"))["price__avg"] or 0
            price_diff = prop.price - avg_similar_price

            if price_diff > 1000:
                recommendations.append({
                    "property": prop.name,
                    "type": "pricing",
                    "message": f"Your rent ₹{prop.price} is higher than similar properties. Consider reducing price.",
                    "priority": "high" if price_diff > 2000 else "medium"
                })
            elif price_diff < -1000:
                recommendations.append({
                    "property": prop.name,
                    "type": "pricing",
                    "message": "Your rent is competitively priced.",
                    "priority": "low"
                })

        missing_amenities = []

        if not prop.wifi:
            missing_amenities.append("WiFi")
        if not prop.food:
            missing_amenities.append("Food")
        if not prop.ac:
            missing_amenities.append("AC")
        if not prop.parking:
            missing_amenities.append("Parking")

        if missing_amenities and bookings < 5:
            recommendations.append({
                "property": prop.name,
                "type": "amenity",
                "message": f"Adding {', '.join(missing_amenities)} could improve bookings.",
                "priority": "high"
            })

        occupancy = 0

        if prop.total_rooms and prop.total_rooms > 0:
            occupancy = ((prop.total_rooms - prop.available_rooms) / prop.total_rooms) * 100

        if occupancy < 50 and prop.available_rooms > 0:
            recommendations.append({
                "property": prop.name,
                "type": "occupancy",
                "message": f"Low occupancy {occupancy:.0f}%. Add discount or improve amenities.",
                "priority": "high"
            })

        if avg_rating >= 4.5:
            insights.append({
                "property": prop.name,
                "type": "positive",
                "message": f"Excellent rating {avg_rating}/5. Maintain quality."
            })
        elif avg_rating >= 3.5:
            insights.append({
                "property": prop.name,
                "type": "neutral",
                "message": f"Good rating {avg_rating}/5. Improve weak areas from reviews."
            })
        elif avg_rating > 0:
            insights.append({
                "property": prop.name,
                "type": "negative",
                "message": f"Low rating {avg_rating}/5. Focus on customer feedback."
            })

    return render(request, "modelapp/owner/ai_insights.html", {
        "insights": insights,
        "recommendations": recommendations,
        "total_insights": len(insights),
        "total_recommendations": len(recommendations),
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# PROMOTE PROPERTY
# =====================================================

@login_required
def promote_property(request, property_id):
    if PropertyPromotion is None:
        messages.error(request, "Property promotion model is not available.")
        return redirect("modelapp:owner_properties")

    property_obj = get_object_or_404(Property, id=property_id)

    if property_obj.owner != request.user:
        messages.error(request, "Access denied.")
        return redirect("modelapp:user_dashboard")

    if request.method == "POST":
        promotion_type = request.POST.get("promotion_type")
        days = int(request.POST.get("days", 30))

        end_date = timezone.now() + timedelta(days=days)

        PropertyPromotion.objects.update_or_create(
            property=property_obj,
            defaults={
                "promotion_type": promotion_type,
                "end_date": end_date,
                "is_active": True,
            }
        )

        messages.success(request, f"Property promoted as {promotion_type} for {days} days!")
        return redirect("modelapp:owner_properties")

    return render(request, "modelapp/owner/promote_property.html", {
        "property": property_obj,
        "unread_count": get_unread_notifications_count(request.user),
    })


# =====================================================
# ADMIN FLOATING AI CHATBOT
# =====================================================

@login_required
def admin_chatbot(request):
    if not (request.user.is_staff or request.user.is_superuser):
        return JsonResponse({
            "reply": "Access denied. Only admin can use this assistant."
        })

    message = request.GET.get("message", "").lower().strip()

    total_users = User.objects.count()
    total_properties = Property.objects.count()
    total_bookings = Booking.objects.count()
    total_wishlist = Wishlist.objects.count()
    total_reviews = Review.objects.count()

    unread_notifications = (
        Notification.objects.filter(is_read=False).count() +
        PaymentNotification.objects.filter(is_read=False).count()
    )

    paid_bookings = Booking.objects.filter(payment_status="Paid").count()
    pending_bookings = Booking.objects.filter(payment_status="Pending").count()
    partial_bookings = Booking.objects.filter(payment_status="Partial").count()
    failed_bookings = Booking.objects.filter(payment_status="Failed").count()

    total_revenue = sum(safe_decimal(booking.amount_paid) for booking in Booking.objects.all())

    properties_without_images = Property.objects.filter(images__isnull=True).distinct().count()

    properties_without_map = Property.objects.filter(
        Q(map_link="") | Q(map_link__isnull=True)
    ).count()

    low_rated_properties = Property.objects.filter(
        average_rating__gt=0,
        average_rating__lt=3
    ).count()

    high_price_properties = Property.objects.filter(price__gt=10000).count()

    pending_approvals = UserProfile.objects.filter(role__iexact="owner", is_verified=False).count()

    if not message:
        reply = (
            "Hello Admin 👋<br>"
            "Ask me about:<br>"
            "• today summary<br>"
            "• bookings<br>"
            "• revenue<br>"
            "• property quality<br>"
            "• pending approvals<br>"
            "• notifications<br>"
            "• reviews"
        )

    elif "summary" in message or "today" in message or "dashboard" in message:
        reply = (
            "📊 <b>Today Admin Summary</b><br><br>"
            f"Total Users: {total_users}<br>"
            f"Total Properties: {total_properties}<br>"
            f"Total Bookings: {total_bookings}<br>"
            f"Wishlist Items: {total_wishlist}<br>"
            f"Total Reviews: {total_reviews}<br>"
            f"Unread Notifications: {unread_notifications}<br>"
            f"Pending Owner Approvals: {pending_approvals}<br>"
            f"Total Revenue: ₹{total_revenue}"
        )

    elif "booking" in message or "bookings" in message:
        reply = (
            "📖 <b>Booking Report</b><br><br>"
            f"Total Bookings: {total_bookings}<br>"
            f"Paid Bookings: {paid_bookings}<br>"
            f"Pending Bookings: {pending_bookings}<br>"
            f"Partial Bookings: {partial_bookings}<br>"
            f"Failed Bookings: {failed_bookings}<br><br>"
            "<a href='/admin/modelapp/booking/'>Open Bookings</a>"
        )

    elif "revenue" in message or "earning" in message or "income" in message:
        reply = (
            "💰 <b>Revenue Report</b><br><br>"
            f"Total Revenue Collected: ₹{total_revenue}<br>"
            f"Paid Bookings: {paid_bookings}<br>"
            f"Pending Bookings: {pending_bookings}<br>"
            f"Partial Bookings: {partial_bookings}<br>"
            f"Failed Bookings: {failed_bookings}"
        )

    elif "property" in message or "quality" in message or "listing" in message:
        reply = (
            "🏠 <b>Property Quality Check</b><br><br>"
            f"Total Properties: {total_properties}<br>"
            f"Properties Without Images: {properties_without_images}<br>"
            f"Properties Without Map Link: {properties_without_map}<br>"
            f"Low Rated Properties: {low_rated_properties}<br>"
            f"High Price Properties: {high_price_properties}<br><br>"
            "Suggestion: Add clear images, map links, fair rent, and improve low-rated properties."
        )

    elif "approval" in message or "owner" in message:
        reply = (
            "🧾 <b>Owner Approval Report</b><br><br>"
            f"Pending Owner Approvals: {pending_approvals}<br><br>"
            "<a href='/admin/modelapp/userprofile/'>Open Owner Profiles</a>"
        )

    elif "notification" in message or "notifications" in message:
        reply = (
            "🔔 <b>Notification Report</b><br><br>"
            f"Unread Notifications: {unread_notifications}<br><br>"
            "<a href='/modelapp/notifications/'>Open Notifications</a>"
        )

    elif "review" in message or "rating" in message:
        reply = (
            "⭐ <b>Review Report</b><br><br>"
            f"Total Reviews: {total_reviews}<br>"
            f"Low Rated Properties: {low_rated_properties}<br><br>"
            "Suggestion: Check properties with low ratings and improve facilities."
        )

    elif "open bookings" in message:
        reply = "<a href='/admin/modelapp/booking/'>Click here to open Bookings</a>"

    elif "open properties" in message:
        reply = "<a href='/admin/modelapp/property/'>Click here to open Properties</a>"

    elif "open users" in message:
        reply = "<a href='/admin/modelapp/userprofile/'>Click here to open Users</a>"

    elif "help" in message:
        reply = (
            "🤖 <b>Admin AI Commands</b><br><br>"
            "Try these:<br>"
            "• Show today summary<br>"
            "• Show bookings<br>"
            "• Show revenue<br>"
            "• Check property quality<br>"
            "• Show pending approvals<br>"
            "• Show notifications<br>"
            "• Show reviews"
        )

    else:
        reply = (
            "🤖 I did not understand that clearly.<br><br>"
            "You can ask:<br>"
            "• today summary<br>"
            "• bookings<br>"
            "• revenue<br>"
            "• property quality<br>"
            "• pending approvals<br>"
            "• notifications<br>"
            "• reviews"
        )

    return JsonResponse({"reply": reply})