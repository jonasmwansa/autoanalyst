"""
core/notification_services.py
Unified notification service for email and web push notifications.
"""

from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone
from django.conf import settings
from django.contrib.auth import get_user_model
import logging

from .notification_models import (
    PushSubscription, NotificationPreference, EmailTemplate,
    NotificationLog
)

logger = logging.getLogger(__name__)
User = get_user_model()


class EmailService:
    """
    Handles all email notifications.
    """
    
    @staticmethod
    def send_verification_email(user, token, request=None):
        """
        Send email verification link to user during signup.
        """
        context = {
            "user_name": user.first_name or user.email,
            "activation_link": f"{settings.FRONTEND_URL}/verify-email?token={token}",
            "frontend_url": settings.FRONTEND_URL,
        }
        
        return EmailService.send_templated_email(
            user=user,
            template_slug="email-verification",
            context=context,
            notification_type="email_verification"
        )
    
    @staticmethod
    def send_pipeline_completed_email(user, pipeline_run):
        """
        Notify user when pipeline analysis is complete.
        """
        context = {
            "user_name": user.first_name or user.email,
            "pipeline_name": pipeline_run.dataset.name if pipeline_run.dataset else "Your Pipeline",
            "run_id": pipeline_run.id,
            "duration_seconds": pipeline_run.duration_seconds,
            "results_link": f"{settings.FRONTEND_URL}/pipeline/{pipeline_run.id}",
            "status": pipeline_run.status,
        }
        
        return EmailService.send_templated_email(
            user=user,
            template_slug="pipeline-completed",
            context=context,
            notification_type="pipeline_completed"
        )
    
    @staticmethod
    def send_pipeline_failed_email(user, pipeline_run, error_message=""):
        """
        Notify user when pipeline execution fails.
        """
        context = {
            "user_name": user.first_name or user.email,
            "pipeline_name": pipeline_run.dataset.name if pipeline_run.dataset else "Your Pipeline",
            "run_id": pipeline_run.id,
            "error_message": error_message,
            "logs_link": f"{settings.FRONTEND_URL}/pipeline/{pipeline_run.id}/logs",
        }
        
        return EmailService.send_templated_email(
            user=user,
            template_slug="pipeline-failed",
            context=context,
            notification_type="pipeline_failed"
        )
    
    @staticmethod
    def send_team_invite_email(user, inviter_name, acceptance_link):
        """
        Send team invitation email.
        """
        context = {
            "user_name": user.first_name or user.email,
            "inviter_name": inviter_name,
            "acceptance_link": acceptance_link,
        }
        
        return EmailService.send_templated_email(
            user=user,
            template_slug="team-invitation",
            context=context,
            notification_type="team_invite"
        )
    
    @staticmethod
    def send_templated_email(user, template_slug, context, notification_type=""):
        """
        Send email using template from database.
        
        Args:
            user: User instance
            template_slug: EmailTemplate.slug to use
            context: Dict of context variables for template rendering
            notification_type: Type of notification for logging
        
        Returns:
            (success: bool, notification_log: NotificationLog)
        """
        try:
            # Check notification preferences
            try:
                prefs = user.notification_preferences
                if not prefs.should_notify(notification_type, channel="email"):
                    logger.info(f"Email notification {notification_type} disabled for {user.email}")
                    return False, None
            except NotificationPreference.DoesNotExist:
                pass
            
            # Get template
            try:
                template = EmailTemplate.objects.get(slug=template_slug, is_active=True)
            except EmailTemplate.DoesNotExist:
                logger.error(f"Email template '{template_slug}' not found")
                return False, None
            
            # Render template
            context.setdefault("site_url", settings.FRONTEND_URL)
            
            subject = template.subject.format(**context)
            html_content = template.html_content
            text_content = template.text_content
            
            # Send email
            email = EmailMultiAlternatives(
                subject=subject,
                body=text_content,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[user.email]
            )
            email.attach_alternative(html_content, "text/html")
            
            result = email.send()
            
            # Log notification
            notification_log = NotificationLog.objects.create(
                user=user,
                notification_type=notification_type or template_slug,
                channel="email",
                status=NotificationLog.NotificationStatus.SENT if result else NotificationLog.NotificationStatus.FAILED,
                recipient=user.email,
                subject=subject,
                message=text_content[:500],
                response_code=250 if result else None,
                context_data=context,
                sent_at=timezone.now() if result else None,
            )
            
            return bool(result), notification_log
        
        except Exception as e:
            logger.exception(f"Error sending email to {user.email}: {str(e)}")
            
            # Log failure
            notification_log = NotificationLog.objects.create(
                user=user,
                notification_type=notification_type,
                channel="email",
                status=NotificationLog.NotificationStatus.FAILED,
                recipient=user.email,
                message=f"Error sending email",
                error_message=str(e),
                context_data=context,
            )
            
            return False, notification_log


class PushNotificationService:
    """
    Handles web push notifications via VAPID protocol.
    """
    
    @staticmethod
    def send_push_notification(user, title, body, data=None, icon=None):
        """
        Send push notification to all subscribed devices for a user.
        
        Args:
            user: User instance
            title: Notification title
            body: Notification body/message
            data: Additional data dict
            icon: Icon URL
        
        Returns:
            (success: bool, subscriptions_notified: int, failed: int)
        """
        if not settings.PUSH_NOTIFICATION_ENABLED:
            logger.warning("Push notifications not enabled (no VAPID keys)")
            return False, 0, 0
        
        # Check preferences
        try:
            prefs = user.notification_preferences
            # Determine notification type from content if possible
            should_notify = True
        except NotificationPreference.DoesNotExist:
            should_notify = True
        
        if not should_notify:
            return False, 0, 0
        
        subscriptions = PushSubscription.objects.filter(
            user=user,
            is_active=True
        )
        
        if not subscriptions.exists():
            logger.info(f"No push subscriptions for user {user.email}")
            return False, 0, 0
        
        success_count = 0
        failure_count = 0
        
        try:
            from pywebpush import webpush, WebPushException
        except ImportError:
            logger.error("pywebpush not installed")
            return False, 0, len(list(subscriptions))
        
        for sub in subscriptions:
            try:
                webpush(
                    subscription_info={
                        "endpoint": sub.endpoint,
                        "keys": {
                            "p256dh": sub.p256dh,
                            "auth": sub.auth,
                        }
                    },
                    data=f'{{"title": "{title}", "body": "{body}", "data": {data or {}}}}',
                    vapid_private_key=settings.VAPID_PRIVATE_KEY,
                    vapid_claims={
                        "sub": settings.DEFAULT_FROM_EMAIL,
                        "aud": sub.endpoint,
                        "exp": timezone.now().timestamp() + 86400,
                    }
                )
                
                sub.last_used = timezone.now()
                sub.save(update_fields=["last_used"])
                success_count += 1
                
            except WebPushException as e:
                failure_count += 1
                logger.error(f"Web push failed for {sub.user.email}: {str(e)}")
                
                # Deactivate subscription if 404/410 (gone)
                if e.response and e.response.status_code in (404, 410):
                    sub.is_active = False
                    sub.save(update_fields=["is_active"])
        
        return success_count > 0, success_count, failure_count
    
    @staticmethod
    def subscribe_user(user, endpoint, p256dh, auth, user_agent="", device_type="web"):
        """
        Register a new push notification subscription for a user.
        
        Returns:
            (subscription: PushSubscription, created: bool)
        """
        subscription, created = PushSubscription.objects.update_or_create(
            user=user,
            endpoint=endpoint,
            defaults={
                "p256dh": p256dh,
                "auth": auth,
                "user_agent": user_agent,
                "device_type": device_type,
                "is_active": True,
                "last_used": timezone.now(),
            }
        )
        
        logger.info(f"Push subscription {'created' if created else 'updated'} for {user.email}")
        return subscription, created
    
    @staticmethod
    def unsubscribe_user(user, endpoint):
        """
        Deactivate a push subscription.
        """
        try:
            sub = PushSubscription.objects.get(user=user, endpoint=endpoint)
            sub.is_active = False
            sub.save(update_fields=["is_active"])
            logger.info(f"Push subscription deactivated for {user.email}")
            return True
        except PushSubscription.DoesNotExist:
            return False


class NotificationService:
    """
    Unified notification orchestrator.
    Routes notifications to email and/or push based on user preferences.
    """
    
    @staticmethod
    def notify_pipeline_completed(user, pipeline_run):
        """
        Notify user that pipeline execution completed.
        """
        # Send email
        email_result = EmailService.send_pipeline_completed_email(user, pipeline_run)
        
        # Send push notification
        push_result = PushNotificationService.send_push_notification(
            user=user,
            title="Pipeline Complete",
            body=f"Your pipeline '{pipeline_run.dataset.name if pipeline_run.dataset else 'Analysis'}' has finished processing.",
            data={
                "type": "pipeline_completed",
                "pipeline_run_id": str(pipeline_run.id),
                "action": f"/pipeline/{pipeline_run.id}"
            }
        )
        
        return {
            "email": email_result[0],
            "push": push_result[0],
        }
    
    @staticmethod
    def notify_pipeline_failed(user, pipeline_run, error_message=""):
        """
        Notify user that pipeline execution failed.
        """
        # Send email
        email_result = EmailService.send_pipeline_failed_email(user, pipeline_run, error_message)
        
        # Send push notification
        push_result = PushNotificationService.send_push_notification(
            user=user,
            title="Pipeline Failed",
            body=f"Your pipeline '{pipeline_run.dataset.name if pipeline_run.dataset else 'Analysis'}' failed with an error.",
            data={
                "type": "pipeline_failed",
                "pipeline_run_id": str(pipeline_run.id),
                "action": f"/pipeline/{pipeline_run.id}/logs"
            }
        )
        
        return {
            "email": email_result[0],
            "push": push_result[0],
        }
