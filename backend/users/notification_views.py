"""
users/notification_views.py
API endpoints for managing notifications, push subscriptions, and email preferences.
"""

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.conf import settings

from core.notification_models import (
    PushSubscription, NotificationPreference, NotificationLog
)
from core.notification_services import (
    EmailService, PushNotificationService, NotificationService
)
from .serializers import (
    PushSubscriptionSerializer,
    NotificationPreferenceSerializer,
    NotificationLogSerializer,
)


class PushSubscriptionViewSet(viewsets.ModelViewSet):
    """
    Manage web push notification subscriptions.
    
    POST /api/notifications/push-subscribe/ - Subscribe to push notifications
    DELETE /api/notifications/push-subscribe/{id}/ - Unsubscribe
    """
    serializer_class = PushSubscriptionSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return PushSubscription.objects.filter(user=self.request.user)
    
    def create(self, request, *args, **kwargs):
        """
        Subscribe user to push notifications.
        
        POST /api/notifications/push-subscribe/
        {
            "endpoint": "https://...",
            "p256dh": "...",
            "auth": "...",
            "device_type": "web"
        }
        """
        endpoint = request.data.get("endpoint")
        p256dh = request.data.get("p256dh")
        auth = request.data.get("auth")
        device_type = request.data.get("device_type", "web")
        
        if not all([endpoint, p256dh, auth]):
            return Response(
                {"error": "Missing required fields: endpoint, p256dh, auth"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        sub, created = PushNotificationService.subscribe_user(
            user=request.user,
            endpoint=endpoint,
            p256dh=p256dh,
            auth=auth,
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
            device_type=device_type,
        )
        
        serializer = self.get_serializer(sub)
        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )
    
    def destroy(self, request, pk=None):
        """
        Unsubscribe from push notifications.
        
        DELETE /api/notifications/push-subscribe/{endpoint}/
        """
        subscription = self.get_object()
        if subscription.user != request.user:
            return Response(
                {"error": "Not authorized"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        PushNotificationService.unsubscribe_user(
            user=request.user,
            endpoint=subscription.endpoint
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class NotificationPreferenceViewSet(viewsets.ViewSet):
    """
    Manage user notification preferences.
    
    GET /api/notifications/preferences/ - Get preferences
    PUT /api/notifications/preferences/ - Update preferences
    """
    permission_classes = [IsAuthenticated]
    
    def list(self, request):
        """Get user's notification preferences."""
        try:
            prefs = request.user.notification_preferences
        except NotificationPreference.DoesNotExist:
            # Create default preferences if not exists
            prefs = NotificationPreference.objects.create(user=request.user)
        
        serializer = NotificationPreferenceSerializer(prefs)
        return Response(serializer.data)
    
    @action(detail=False, methods=["put"])
    def update_preferences(self, request):
        """
        Update notification preferences.
        
        PUT /api/notifications/preferences/
        {
            "pipeline_completed_channel": "both",
            "receive_email_notifications": true,
            "quiet_hours_enabled": false
        }
        """
        try:
            prefs = request.user.notification_preferences
        except NotificationPreference.DoesNotExist:
            prefs = NotificationPreference.objects.create(user=request.user)
        
        serializer = NotificationPreferenceSerializer(
            prefs,
            data=request.data,
            partial=True
        )
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )
    
    @action(detail=False, methods=["post"])
    def test_email(self, request):
        """
        Send a test email to user.
        
        POST /api/notifications/preferences/test-email/
        """
        success, log = EmailService.send_templated_email(
            user=request.user,
            template_slug="test-email",
            context={
                "user_name": request.user.first_name or request.user.email,
            },
            notification_type="test"
        )
        
        return Response({
            "success": success,
            "message": "Test email sent successfully" if success else "Failed to send test email"
        })
    
    @action(detail=False, methods=["post"])
    def test_push(self, request):
        """
        Send a test push notification.
        
        POST /api/notifications/preferences/test-push/
        """
        success, notified, failed = PushNotificationService.send_push_notification(
            user=request.user,
            title="Test Notification",
            body="This is a test push notification from AutoAnalyst",
            data={"type": "test"}
        )
        
        return Response({
            "success": success,
            "notified": notified,
            "failed": failed,
            "message": f"Notification sent to {notified} device(s)" if success else "No active subscriptions"
        })


class NotificationLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    View notification history and logs.
    
    GET /api/notifications/logs/ - List notifications
    GET /api/notifications/logs/{id}/ - View detail
    """
    serializer_class = NotificationLogSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return NotificationLog.objects.filter(user=self.request.user).order_by("-created_at")
    
    @action(detail=False, methods=["get"])
    def recent(self, request):
        """Get recent notifications (last 10)."""
        logs = self.get_queryset()[:10]
        serializer = self.get_serializer(logs, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=["get"])
    def by_type(self, request):
        """Get notifications filtered by type."""
        notification_type = request.query_params.get("type")
        if not notification_type:
            return Response(
                {"error": "type parameter required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        logs = self.get_queryset().filter(notification_type=notification_type)
        serializer = self.get_serializer(logs, many=True)
        return Response(serializer.data)
