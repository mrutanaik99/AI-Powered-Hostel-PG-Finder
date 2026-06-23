from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group
from django.utils.html import format_html
from .models import CustomUser, Feedback, Message


# -------------------------------
# Admin Site Branding
# -------------------------------
admin.site.site_header = "StayFinder AI Admin"
admin.site.site_title = "StayFinder Dashboard"
admin.site.index_title = "Welcome to StayFinder AI Powered Admin Panel"


# -------------------------------
# Custom User Admin
# -------------------------------
@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    model = CustomUser

    list_display = (
        'email',
        'name',
        'gender',
        'contact',
        'ai_user_status',
        'is_staff',
        'is_active',
    )

    list_filter = (
        'is_staff',
        'is_active',
        'gender',
    )

    search_fields = (
        'email',
        'name',
        'contact',
        'username',
    )

    ordering = ('email',)

    fieldsets = (
        ('Login Details', {
            'fields': (
                'username',
                'email',
                'password',
            )
        }),

        ('Personal Information', {
            'fields': (
                'name',
                'contact',
                'age',
                'gender',
            )
        }),

        ('Admin Permissions', {
            'fields': (
                'is_staff',
                'is_superuser',
                'is_active',
                'groups',
                'user_permissions',
            )
        }),

        ('Important Dates', {
            'fields': (
                'last_login',
                'date_joined',
            )
        }),
    )

    readonly_fields = (
        'last_login',
        'date_joined',
    )

    def ai_user_status(self, obj):
        if obj.is_superuser:
            return format_html(
                '<span style="color:#dc2626;font-weight:bold;">Super Admin</span>'
            )

        if obj.is_staff:
            return format_html(
                '<span style="color:green;font-weight:bold;">Admin</span>'
            )

        return format_html(
            '<span style="color:#2563eb;font-weight:bold;">User</span>'
        )

    ai_user_status.short_description = "AI Role Status"


# -------------------------------
# Feedback Admin
# -------------------------------
@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'short_message',
        'ai_feedback_status',
        'created_at',
        'resolved',
    )

    list_filter = (
        'resolved',
        'created_at',
    )

    search_fields = (
        'user__name',
        'user__email',
        'message',
    )

    ordering = ('-created_at',)

    actions = [
        'mark_resolved',
        'mark_unresolved',
    ]

    readonly_fields = (
        'created_at',
    )

    def short_message(self, obj):
        if obj.message:
            return obj.message[:50] + "..." if len(obj.message) > 50 else obj.message
        return "No message"

    short_message.short_description = "Feedback"

    def ai_feedback_status(self, obj):
        if obj.resolved:
            return format_html(
                '<span style="color:green;font-weight:bold;">Resolved</span>'
            )

        return format_html(
            '<span style="color:red;font-weight:bold;">Needs Attention</span>'
        )

    ai_feedback_status.short_description = "AI Status"

    def mark_resolved(self, request, queryset):
        updated = queryset.update(resolved=True)
        self.message_user(request, f"{updated} feedback(s) marked as resolved.")

    mark_resolved.short_description = "Mark selected feedback as resolved"

    def mark_unresolved(self, request, queryset):
        updated = queryset.update(resolved=False)
        self.message_user(request, f"{updated} feedback(s) marked as unresolved.")

    mark_unresolved.short_description = "Mark selected feedback as unresolved"


# -------------------------------
# Message Admin
# -------------------------------
@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'sender',
        'receiver',
        'short_text',
        'ai_message_type',
        'timestamp',
        'is_group_message',
    )

    search_fields = (
        'sender__email',
        'receiver__email',
        'text',
    )

    list_filter = (
        'is_group_message',
        'timestamp',
    )

    readonly_fields = (
        'timestamp',
    )

    ordering = ('-timestamp',)

    def short_text(self, obj):
        if obj.text:
            return obj.text[:60] + "..." if len(obj.text) > 60 else obj.text
        return "No message"

    short_text.short_description = "Message"

    def ai_message_type(self, obj):
        if obj.is_group_message:
            return format_html(
                '<span style="color:#9333ea;font-weight:bold;">Group Chat</span>'
            )

        return format_html(
            '<span style="color:#2563eb;font-weight:bold;">Private Chat</span>'
        )

    ai_message_type.short_description = "AI Message Type"


# -------------------------------
# Remove Group from Admin
# -------------------------------
try:
    admin.site.unregister(Group)
except admin.sites.NotRegistered:
    pass