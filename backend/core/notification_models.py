"""
core/notification_models.py
Models for web push notifications and notification subscriptions
"""

from django.db import models
from django.contrib.auth import get_user_model
from core.models import BaseModel

User = get_user_model()


class PushSubscription(BaseModel):
    """
    Stores browser web push notification subscriptions (FCM/VAPID).
    Users subscribe via service worker.
    """
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="push_subscriptions")
    
    # Web push protocol details
    endpoint = models.URLField(max_length=2000, unique=True)
    p256dh = models.TextField()  # Elliptic curve Diffie-Hellman public key
    auth = models.CharField(max_length=100)  # Authentication secret
    
    # Device info
    user_agent = models.TextField(blank=True)
    device_type = models.CharField(
        max_length=50,
        choices=[("web", "Web Browser"), ("mobile", "Mobile App"), ("desktop", "Desktop App")],
        default="web"
    )
    is_active = models.BooleanField(default=True)
    last_used = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Push Subscription"
        unique_together = [["user", "endpoint"]]
    
    def __str__(self):
        return f"{self.user.email} - {self.device_type}"


class NotificationPreference(BaseModel):
    """
    User notification preferences for different event types.
    """
    class NotificationType(models.TextChoices):
        PIPELINE_STARTED = "pipeline_started", "Pipeline Started"
        PIPELINE_COMPLETED = "pipeline_completed", "Pipeline Completed"
        PIPELINE_FAILED = "pipeline_failed", "Pipeline Failed"
        ANALYSIS_READY = "analysis_ready", "Analysis Ready"
        TEAM_INVITE = "team_invite", "Team Invitation"
        SYSTEM_ALERT = "system_alert", "System Alert"
        REPORT_GENERATED = "report_generated", "Report Generated"
    
    class Channel(models.TextChoices):
        EMAIL = "email", "Email"
        PUSH = "push", "Push Notification"
        BOTH = "both", "Email & Push"
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="notification_preferences")
    
    # Channel preferences per notification type
    pipeline_started_channel = models.CharField(max_length=20, choices=Channel.choices, default=Channel.EMAIL)
    pipeline_completed_channel = models.CharField(max_length=20, choices=Channel.choices, default=Channel.BOTH)
    pipeline_failed_channel = models.CharField(max_length=20, choices=Channel.choices, default=Channel.BOTH)
    analysis_ready_channel = models.CharField(max_length=20, choices=Channel.choices, default=Channel.BOTH)
    team_invite_channel = models.CharField(max_length=20, choices=Channel.choices, default=Channel.EMAIL)
    system_alert_channel = models.CharField(max_length=20, choices=Channel.choices, default=Channel.BOTH)
    report_generated_channel = models.CharField(max_length=20, choices=Channel.choices, default=Channel.BOTH)
    
    # General preferences
    quiet_hours_enabled = models.BooleanField(default=False)
    quiet_hours_start = models.TimeField(null=True, blank=True)  # e.g., 22:00
    quiet_hours_end = models.TimeField(null=True, blank=True)    # e.g., 08:00
    
    # Frequency preferences
    digest_frequency = models.CharField(
        max_length=20,
        choices=[("instant", "Instant"), ("hourly", "Hourly"), ("daily", "Daily"), ("weekly", "Weekly")],
        default="instant"
    )
    
    class Meta:
        verbose_name = "Notification Preference"
    
    def __str__(self):
        return f"Notification preferences for {self.user.email}"
    
    def should_notify(self, notification_type, channel="push"):
        """
        Check if notification should be sent based on preferences.
        """
        if not self.user.receive_email_notifications:
            return False
        
        # Map notification type to preference field
        preference_map = {
            "pipeline_started": self.pipeline_started_channel,
            "pipeline_completed": self.pipeline_completed_channel,
            "pipeline_failed": self.pipeline_failed_channel,
            "analysis_ready": self.analysis_ready_channel,
            "team_invite": self.team_invite_channel,
            "system_alert": self.system_alert_channel,
            "report_generated": self.report_generated_channel,
        }
        
        pref_channel = preference_map.get(notification_type, self.Channel.EMAIL)
        
        if channel == "push":
            return pref_channel in (self.Channel.PUSH, self.Channel.BOTH)
        elif channel == "email":
            return pref_channel in (self.Channel.EMAIL, self.Channel.BOTH)
        
        return True


class EmailTemplate(models.Model):
    """
    Reusable email templates for different notification events.
    """
    slug = models.SlugField(unique=True)  # e.g., 'pipeline-completed', 'team-invite'
    subject = models.CharField(max_length=500)
    html_content = models.TextField()  # HTML email body
    text_content = models.TextField()  # Fallback plain text version
    
    description = models.CharField(max_length=500, blank=True)
    is_active = models.BooleanField(default=True)
    
    # Template variables expected: {{ user_name }}, {{ action }}, {{ link }}, etc.
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ["slug"]
    
    def __str__(self):
        return f"{self.slug} - {self.subject}"


class NotificationLog(models.Model):
    """
    Log of all notifications sent (for debugging and audit trail).
    """
    class NotificationStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"
        BOUNCED = "bounced", "Bounced"
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notification_logs")
    notification_type = models.CharField(max_length=50)
    channel = models.CharField(max_length=20, choices=[("email", "Email"), ("push", "Push")])
    status = models.CharField(max_length=20, choices=NotificationStatus.choices, default=NotificationStatus.PENDING)
    
    recipient = models.CharField(max_length=255)  # email or endpoint
    subject = models.CharField(max_length=500, blank=True)
    message = models.TextField()
    
    response_code = models.IntegerField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    
    # Context data
    context_data = models.JSONField(default=dict, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["status", "-created_at"]),
        ]
    
    def __str__(self):
        return f"{self.notification_type} → {self.recipient} ({self.status})"
