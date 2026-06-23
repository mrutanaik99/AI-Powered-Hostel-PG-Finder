from decimal import Decimal

from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone


# ==========================================
# MONTHLY PAYMENT MODEL
# ==========================================
class MonthlyPayment(models.Model):
    STATUS_CHOICES = (
        ("Pending", "Pending"),
        ("Paid", "Paid"),
        ("Overdue", "Overdue"),
        ("Partially Paid", "Partially Paid"),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    property = models.ForeignKey("Property", on_delete=models.CASCADE)

    month = models.CharField(max_length=20)
    rent_amount = models.DecimalField(max_digits=10, decimal_places=2)
    deposit_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    due_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Pending")
    late_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    def remaining_amount(self):
        return (self.rent_amount + self.deposit_amount + self.late_fee) - self.paid_amount

    def calculate_late_fee(self):
        today = timezone.now().date()

        if today > self.due_date and self.status != "Paid":
            overdue_days = (today - self.due_date).days
            self.late_fee = Decimal(overdue_days) * Decimal("100")
            self.status = "Overdue"
            self.save()

        return self.late_fee

    def __str__(self):
        return f"{self.user.username} - {self.month} - {self.status}"


# ==========================================
# INSTALLMENT MODEL
# ==========================================
class Installment(models.Model):
    STATUS_CHOICES = (
        ("Pending", "Pending"),
        ("Paid", "Paid"),
        ("Overdue", "Overdue"),
    )

    monthly_payment = models.ForeignKey(
        MonthlyPayment,
        on_delete=models.CASCADE,
        related_name="installments"
    )

    title = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    due_date = models.DateField()

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Pending")
    paid_on = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.title} - {self.status}"


# ==========================================
# PAYMENT NOTIFICATION MODEL
# ==========================================
class PaymentNotification(models.Model):
    NOTIFICATION_TYPES = (
        ("Reminder", "Reminder"),
        ("Success", "Success"),
        ("Warning", "Warning"),
        ("Overdue", "Overdue"),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=150)
    message = models.TextField()

    notification_type = models.CharField(
        max_length=20,
        choices=NOTIFICATION_TYPES,
        default="Reminder"
    )

    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


# ==========================================
# PROPERTY MODEL
# ==========================================
class Property(models.Model):
    PROPERTY_TYPE_CHOICES = [
        ("Hostel", "Hostel"),
        ("PG", "PG"),
        ("Room", "Room"),
    ]

    GENDER_CHOICES = [
        ("Boys", "Boys"),
        ("Girls", "Girls"),
        ("Both", "Both"),
    ]

    MEAL_TYPE_CHOICES = [
        ("Veg", "Veg"),
        ("Non-Veg", "Non-Veg"),
        ("Both", "Both"),
        ("No Food", "No Food"),
    ]

    name = models.CharField(max_length=200)
    property_type = models.CharField(max_length=20, choices=PROPERTY_TYPE_CHOICES)

    city = models.CharField(max_length=100, blank=True, null=True)
    area = models.CharField(max_length=100, blank=True, null=True)
    location = models.CharField(max_length=255)

    price = models.DecimalField(max_digits=10, decimal_places=2)
    gender_allowed = models.CharField(max_length=10, choices=GENDER_CHOICES)
    description = models.TextField()

    wifi = models.BooleanField(default=False)
    food = models.BooleanField(default=False)
    ac = models.BooleanField(default=False)

    single_bed = models.PositiveIntegerField(default=0)
    double_bed = models.PositiveIntegerField(default=0)
    total_rooms = models.PositiveIntegerField(default=0)
    available_rooms = models.PositiveIntegerField(default=0)

    attached_bathroom = models.BooleanField(default=False)
    common_bathroom = models.BooleanField(default=False)

    meal_type = models.CharField(
        max_length=20,
        choices=MEAL_TYPE_CHOICES,
        default="No Food"
    )

    cctv = models.BooleanField(default=False)
    security_guard = models.BooleanField(default=False)
    biometric_entry = models.BooleanField(default=False)

    laundry = models.BooleanField(default=False)
    parking = models.BooleanField(default=False)
    power_backup = models.BooleanField(default=False)

    water_supply = models.BooleanField(default=True)
    electricity_supply = models.BooleanField(default=True)

    deposit_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    installation_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    map_link = models.URLField(blank=True, null=True)

    nearby_college = models.CharField(max_length=255, blank=True, null=True)
    nearby_hospital = models.CharField(max_length=255, blank=True, null=True)
    nearby_bus_stop = models.CharField(max_length=255, blank=True, null=True)
    nearby_railway = models.CharField(max_length=255, blank=True, null=True)
    nearby_market = models.CharField(max_length=255, blank=True, null=True)
    nearby_food = models.CharField(max_length=255, blank=True, null=True)
    nearby_medical = models.CharField(max_length=255, blank=True, null=True)
    nearby_atm = models.CharField(max_length=255, blank=True, null=True)
    nearby_library = models.CharField(max_length=255, blank=True, null=True)
    nearby_police = models.CharField(max_length=255, blank=True, null=True)
    nearby_public_place = models.CharField(max_length=255, blank=True, null=True)
    nearby_auto_stand = models.CharField(max_length=255, blank=True, null=True)

    study_table = models.BooleanField(default=False)
    cleaning_service = models.BooleanField(default=False)
    hot_water = models.BooleanField(default=False)
    fridge = models.BooleanField(default=False)
    washing_machine = models.BooleanField(default=False)
    wardrobe = models.BooleanField(default=False)
    gym = models.BooleanField(default=False)
    study_room = models.BooleanField(default=False)

    sharing_type = models.CharField(max_length=100, blank=True, null=True)
    occupancy_limit = models.PositiveIntegerField(default=0)
    checkin_time = models.TimeField(blank=True, null=True)
    checkout_time = models.TimeField(blank=True, null=True)
    maintenance_contact = models.CharField(max_length=15, blank=True, null=True)
    upi_id = models.CharField(max_length=100, blank=True, null=True)
    payment_method = models.CharField(max_length=100, blank=True, null=True)
    refund_policy = models.CharField(max_length=150, blank=True, null=True)
    house_rules = models.TextField(blank=True, null=True)

    student_only = models.BooleanField(default=False)
    girls_safety_verified = models.BooleanField(default=False)
    owner_verified = models.BooleanField(default=False)
    visitor_allowed = models.BooleanField(default=False)
    late_entry_allowed = models.BooleanField(default=False)
    online_booking_allowed = models.BooleanField(default=True)

    ai_title = models.CharField(max_length=255, blank=True, null=True)
    ai_rent_suggestion = models.CharField(max_length=100, blank=True, null=True)
    ai_safety_score = models.CharField(max_length=100, blank=True, null=True)
    ai_listing_quality = models.CharField(max_length=100, blank=True, null=True)
    ai_description = models.TextField(blank=True, null=True)
    ai_nearby_suggestion = models.CharField(max_length=255, blank=True, null=True)
    ai_best_match = models.CharField(max_length=100, blank=True, null=True)

    ai_price_estimator = models.BooleanField(default=False)
    ai_smart_recommendation = models.BooleanField(default=False)
    ai_auto_description = models.BooleanField(default=False)
    ai_photo_quality_check = models.BooleanField(default=False)
    ai_duplicate_check = models.BooleanField(default=False)
    ai_trust_badge = models.BooleanField(default=False)
    ai_area_demand_check = models.BooleanField(default=False)
    ai_booking_prediction = models.BooleanField(default=False)
    ai_student_match_score = models.BooleanField(default=False)

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    owner_name = models.CharField(max_length=100, blank=True, null=True)
    owner_phone = models.CharField(max_length=15, blank=True, null=True)
    owner_whatsapp = models.CharField(max_length=15, blank=True, null=True)

    average_rating = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        city_name = self.city if self.city else "No City"
        area_name = self.area if self.area else "No Area"
        return f"{self.name} ({city_name} - {area_name})"


# ==========================================
# USER PROFILE MODEL
# ==========================================
class UserProfile(models.Model):
    ROLE_CHOICES = [
        ("user", "User"),
        ("owner", "Owner"),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    phone = models.CharField(max_length=15, unique=True)
    aadhaar_number = models.CharField(max_length=12, unique=True)
    id_proof = models.ImageField(upload_to="id_proofs/")
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default="user")
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.role}"


# ==========================================
# PROPERTY IMAGE MODEL
# ==========================================
class PropertyImage(models.Model):
    property = models.ForeignKey(
        Property,
        on_delete=models.CASCADE,
        related_name="images"
    )
    image = models.ImageField(upload_to="property_images/")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Image for {self.property.name}"


# ==========================================
# PROPERTY VIEW HISTORY
# ==========================================
class PropertyViewHistory(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    property = models.ForeignKey(Property, on_delete=models.CASCADE)
    viewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "property")

    def __str__(self):
        return f"{self.user.username} viewed {self.property.name}"


# ==========================================
# REVIEW MODEL
# ==========================================
class Review(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    property = models.ForeignKey(
        Property,
        on_delete=models.CASCADE,
        related_name="reviews"
    )
    rating = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.property.name} ({self.rating}/5)"


# ==========================================
# WISHLIST MODEL
# ==========================================
class Wishlist(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    property = models.ForeignKey(
        Property,
        on_delete=models.CASCADE,
        related_name="wishlisted_by"
    )
    added_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.property.name}"


# ==========================================
# NOTIFICATION MODEL
# ==========================================
class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    message = models.CharField(max_length=255)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.message


# ==========================================
# BOOKING MODEL
# ==========================================
class Booking(models.Model):
    PAYMENT_OPTION_CHOICES = [
        ("full", "Full Payment"),
        ("deposit", "Deposit Only"),
        ("property", "Pay at Property"),
    ]

    PAYMENT_STATUS_CHOICES = [
        ("Paid", "Paid"),
        ("Partial", "Partial"),
        ("Pending", "Pending"),
    ]

    BOOKING_STATUS_CHOICES = [
        ("Confirmed", "Confirmed"),
        ("Deposit Paid", "Deposit Paid"),
        ("Pay at Property", "Pay at Property"),
        ("Pending", "Pending"),
        ("Failed", "Failed"),
        ("Cancelled", "Cancelled"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    property = models.ForeignKey(Property, on_delete=models.CASCADE)

    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    amount_paid = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    remaining_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    payment_option = models.CharField(
        max_length=20,
        choices=PAYMENT_OPTION_CHOICES,
        default="full"
    )

    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default="Pending"
    )

    booking_status = models.CharField(
        max_length=30,
        choices=BOOKING_STATUS_CHOICES,
        default="Pending"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user} - {self.property.name} - {self.payment_option}"


# ==========================================
# PAYMENT DETAILS MODEL
# ==========================================
class PaymentDetails(models.Model):
    PAYMENT_METHOD_CHOICES = [
        ("UPI", "UPI"),
        ("Card", "Credit/Debit Card"),
        ("Bank Transfer", "Bank Transfer"),
        ("Wallet", "Digital Wallet"),
    ]

    booking = models.OneToOneField(
        Booking,
        on_delete=models.CASCADE,
        related_name="payment_details"
    )

    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHOD_CHOICES,
        default="UPI"
    )

    transaction_id = models.CharField(max_length=100, unique=True, blank=True, null=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_date = models.DateTimeField(auto_now_add=True)
    payment_proof = models.ImageField(upload_to="payment_proofs/", blank=True, null=True)

    def __str__(self):
        return f"Payment for {self.booking} - ₹{self.amount}"


# ==========================================
# TENANT MODEL
# ==========================================
class Tenant(models.Model):
    TENANT_STATUS_CHOICES = [
        ("active", "Active"),
        ("left", "Left"),
        ("inactive", "Inactive"),
    ]

    property = models.ForeignKey(
        Property,
        on_delete=models.CASCADE,
        related_name="tenants"
    )

    booking = models.OneToOneField(
        Booking,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tenant"
    )

    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=15)
    aadhaar_number = models.CharField(max_length=12, blank=True, null=True)
    id_proof = models.ImageField(upload_to="tenant_id_proofs/", blank=True, null=True)

    check_in_date = models.DateField()
    check_out_date = models.DateField(blank=True, null=True)

    status = models.CharField(
        max_length=20,
        choices=TENANT_STATUS_CHOICES,
        default="active"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.property.name} ({self.status})"


# ==========================================
# REVIEW REPLY MODEL
# ==========================================
class ReviewReply(models.Model):
    review = models.OneToOneField(
        Review,
        on_delete=models.CASCADE,
        related_name="owner_reply"
    )

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    reply_text = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Reply to review on {self.review.property.name}"


# ==========================================
# PROPERTY PROMOTION MODEL
# ==========================================
class PropertyPromotion(models.Model):
    PROMOTION_TYPE_CHOICES = [
        ("highlight", "Highlight Featured"),
        ("premium", "Premium Listing"),
        ("boost", "Visibility Boost"),
    ]

    property = models.OneToOneField(
        Property,
        on_delete=models.CASCADE,
        related_name="promotion"
    )

    promotion_type = models.CharField(
        max_length=20,
        choices=PROMOTION_TYPE_CHOICES
    )

    is_active = models.BooleanField(default=True)
    start_date = models.DateTimeField(auto_now_add=True)
    end_date = models.DateTimeField()
    boost_factor = models.FloatField(default=1.0)

    def __str__(self):
        return f"{self.property.name} - {self.promotion_type}"


# ==========================================
# OWNER NOTIFICATION MODEL
# ==========================================
class OwnerNotification(models.Model):
    NOTIFICATION_TYPE_CHOICES = [
        ("booking", "New Booking"),
        ("wishlist", "Wishlist Added"),
        ("cancellation", "Booking Cancelled"),
        ("payment", "Payment Received"),
        ("review", "New Review"),
        ("tenant", "Tenant Added"),
        ("system", "System Message"),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="owner_notifications"
    )

    notification_type = models.CharField(
        max_length=20,
        choices=NOTIFICATION_TYPE_CHOICES
    )

    title = models.CharField(max_length=255)
    message = models.TextField()

    related_booking = models.ForeignKey(
        Booking,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    related_property = models.ForeignKey(
        Property,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} for {self.owner.username}"


# ==========================================
# OCCUPANCY TREND MODEL
# ==========================================
class OccupancyTrend(models.Model):
    property = models.ForeignKey(
        Property,
        on_delete=models.CASCADE,
        related_name="occupancy_trends"
    )

    month_year = models.CharField(max_length=7)
    occupancy_percentage = models.FloatField()
    bookings_count = models.PositiveIntegerField()
    views_count = models.PositiveIntegerField()
    avg_stay_duration = models.FloatField()
    predicted_next_month_occupancy = models.FloatField(blank=True, null=True)

    def __str__(self):
        return f"{self.property.name} - {self.month_year}"


# ==========================================
# AMENITY PERFORMANCE MODEL
# ==========================================
class AmenityPerformance(models.Model):
    property = models.ForeignKey(
        Property,
        on_delete=models.CASCADE,
        related_name="amenity_performance"
    )

    amenity_name = models.CharField(max_length=100)
    property_count_with_amenity = models.PositiveIntegerField()
    booking_conversion_rate = models.FloatField()
    avg_rating_with_amenity = models.FloatField()
    recommendation_count = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.amenity_name} performance for {self.property.name}"
