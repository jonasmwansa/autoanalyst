# 🔌 Notification System Integration Guide

## How to Use Notifications in Your Code

### 1. Send Email Notification

```python
from core.notification_services import EmailService
from users.models import User

# Send verification email
user = User.objects.get(email="user@example.com")
success, log = EmailService.send_verification_email(
    user=user,
    token="verification-token-here"
)

if success:
    print("Email sent successfully!")
else:
    print(f"Email failed: {log.error_message}")
```

### 2. Send Push Notification

```python
from core.notification_services import PushNotificationService

# Send push to all devices for a user
success, notified, failed = PushNotificationService.send_push_notification(
    user=user,
    title="Pipeline Complete",
    body="Your analysis is ready!",
    data={
        "type": "pipeline_completed",
        "pipeline_run_id": "123",
        "action": "/pipeline/123"
    }
)

print(f"Notified {notified} devices, {failed} failed")
```

### 3. Send Both Email + Push (Recommended)

```python
from core.notification_services import NotificationService

# Sends to both email and push (based on user preferences)
results = NotificationService.notify_pipeline_completed(
    user=user,
    pipeline_run=pipeline_run_instance
)

print(f"Email sent: {results['email']}")
print(f"Push sent: {results['push']}")
```

### 4. Send Custom Notification

```python
from core.notification_services import EmailService

# Send custom email using a template
context = {
    "user_name": user.first_name or user.email,
    "action": "Data processing completed",
    "link": "https://autoanalyst.io/results/123"
}

success, log = EmailService.send_templated_email(
    user=user,
    template_slug="analysis-complete",  # Must exist in database
    context=context,
    notification_type="analysis_complete"
)
```

---

## Integration in Pipeline Execution

### In `pipeline/tasks.py` (Celery Task)

```python
from celery import shared_task
from pipeline.models import PipelineRun
from core.notification_services import NotificationService
import logging

logger = logging.getLogger(__name__)

@shared_task
def execute_pipeline(pipeline_run_id):
    """
    Execute a complete pipeline and notify user when done.
    """
    pipeline_run = PipelineRun.objects.get(id=pipeline_run_id)
    user = pipeline_run.dataset.created_by  # or however you track ownership
    
    try:
        # Update status
        pipeline_run.status = PipelineRun.Status.RUNNING
        pipeline_run.celery_task_id = execute_pipeline.request.id
        pipeline_run.save()
        
        # ── STAGE 1: Loading ──────────────────────────────────────────
        logger.info(f"Loading data for {pipeline_run.id}...")
        # ... your loading logic
        
        # ── STAGE 2: Cleaning ─────────────────────────────────────────
        logger.info(f"Cleaning data for {pipeline_run.id}...")
        # ... your cleaning logic
        
        # ── STAGE 3: Analysis ─────────────────────────────────────────
        logger.info(f"Analyzing data for {pipeline_run.id}...")
        # ... your analysis logic
        
        # ── STAGE 4: Findings ─────────────────────────────────────────
        logger.info(f"Extracting findings for {pipeline_run.id}...")
        # ... your findings logic
        
        # ── STAGE 5: Summary ──────────────────────────────────────────
        logger.info(f"Generating summary for {pipeline_run.id}...")
        # ... your summary logic
        
        # Mark as complete
        pipeline_run.status = PipelineRun.Status.COMPLETED
        pipeline_run.finished_at = timezone.now()
        pipeline_run.save()
        
        # ✅ NOTIFY USER - SUCCESS
        logger.info(f"Sending completion notification to {user.email}...")
        NotificationService.notify_pipeline_completed(
            user=user,
            pipeline_run=pipeline_run
        )
        
        return {"status": "completed", "run_id": str(pipeline_run.id)}
    
    except Exception as e:
        logger.exception(f"Pipeline execution failed: {str(e)}")
        
        # Mark as failed
        pipeline_run.status = PipelineRun.Status.FAILED
        pipeline_run.error_message = str(e)
        pipeline_run.finished_at = timezone.now()
        pipeline_run.save()
        
        # ❌ NOTIFY USER - FAILURE
        logger.error(f"Sending failure notification to {user.email}...")
        NotificationService.notify_pipeline_failed(
            user=user,
            pipeline_run=pipeline_run,
            error_message=str(e)
        )
        
        return {"status": "failed", "error": str(e)}
```

### In `pipeline/views.py` (API Views)

```python
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework import viewsets
from core.notification_services import PushNotificationService
from pipeline.models import PipelineRun
from pipeline.tasks import execute_pipeline

class PipelineRunViewSet(viewsets.ModelViewSet):
    queryset = PipelineRun.objects.all()
    serializer_class = PipelineRunSerializer
    permission_classes = [IsAuthenticated]
    
    @action(detail=True, methods=['post'])
    def execute(self, request, pk=None):
        """
        POST /api/pipeline/runs/{id}/execute/
        Start pipeline execution and queue async task
        """
        pipeline_run = self.get_object()
        
        # Queue the async task
        task = execute_pipeline.delay(str(pipeline_run.id))
        
        # Optional: Send immediate notification that pipeline started
        PushNotificationService.send_push_notification(
            user=request.user,
            title="Pipeline Started",
            body=f"Your analysis '{pipeline_run.dataset.name}' has started processing.",
            data={
                "type": "pipeline_started",
                "pipeline_run_id": str(pipeline_run.id)
            }
        )
        
        pipeline_run.celery_task_id = task.id
        pipeline_run.status = PipelineRun.Status.QUEUED
        pipeline_run.save()
        
        return Response({
            "status": "queued",
            "task_id": task.id,
            "message": "Pipeline queued for execution. You will receive a notification when complete."
        })
```

### In `users/views.py` (Registration)

```python
from core.notification_services import EmailService

class RegisterView(APIView):
    """
    POST /api/auth/register/
    Create a new user and send verification email
    """
    def post(self, request):
        email = request.data.get('email')
        password = request.data.get('password')
        
        # Create user
        user = User.objects.create_user(
            email=email,
            password=password,
            first_name=request.data.get('first_name', ''),
            last_name=request.data.get('last_name', '')
        )
        
        # Generate verification token
        token = user.generate_email_verification_token()
        
        # Send verification email
        success, log = EmailService.send_verification_email(user, token)
        
        return Response({
            "message": "User created. Check your email to verify your account.",
            "email_sent": success
        }, status=201)
    
    @action(detail=False, methods=['post'])
    def verify_email(self, request):
        """
        POST /api/auth/verify-email/
        Verify email with token
        """
        token = request.data.get('token')
        
        user = User.verify_email_token(token)
        if not user:
            return Response({"error": "Invalid token"}, status=400)
        
        user.email_verified = True
        user.save()
        
        return Response({"message": "Email verified successfully!"})
```

---

## Data Models Used

### PipelineRun (from pipeline/models.py)
```python
pipeline_run.id              # UUID
pipeline_run.dataset         # ForeignKey to Dataset
pipeline_run.status          # Status choice field
pipeline_run.celery_task_id  # Task ID
pipeline_run.created_at      # Creation timestamp
pipeline_run.finished_at     # Completion timestamp
pipeline_run.duration_seconds # Calculated property
pipeline_run.error_message   # If failed
```

### User (from users/models.py)
```python
user.email                      # Primary email
user.first_name                 # First name (or fallback to email)
user.receive_email_notifications # Preference toggle
user.notification_preferences   # OneToOne relation
user.push_subscriptions        # ForeignKey relation
```

---

## Template Data (EmailTemplate)

Create templates in Django admin or shell:

```python
from core.notification_models import EmailTemplate

# Email verification template
EmailTemplate.objects.create(
    slug="email-verification",
    subject="Verify Your AutoAnalyst Email",
    html_content="""
        <h1>Welcome {{user_name}}!</h1>
        <p>Please verify your email address by clicking the link below:</p>
        <a href="{{activation_link}}">Verify Email</a>
        <p>If you didn't sign up, please ignore this email.</p>
    """,
    text_content="""
        Welcome {{user_name}}!
        Click here to verify: {{activation_link}}
    """
)

# Pipeline completed template
EmailTemplate.objects.create(
    slug="pipeline-completed",
    subject="Your Pipeline Analysis is Ready!",
    html_content="""
        <h1>Analysis Complete</h1>
        <p>Hi {{user_name}},</p>
        <p>Your pipeline "{{pipeline_name}}" has finished processing!</p>
        <p>Processing time: {{duration_seconds}} seconds</p>
        <p><a href="{{results_link}}">View Results</a></p>
        <p>Status: {{status}}</p>
    """,
    text_content="Your analysis is complete. View results: {{results_link}}"
)

# Pipeline failed template
EmailTemplate.objects.create(
    slug="pipeline-failed",
    subject="Pipeline Execution Failed",
    html_content="""
        <h1>Analysis Failed</h1>
        <p>Hi {{user_name}},</p>
        <p>Your pipeline "{{pipeline_name}}" failed during execution:</p>
        <p><strong>Error:</strong> {{error_message}}</p>
        <p><a href="{{logs_link}}">View Logs</a></p>
    """,
    text_content="Pipeline failed. View logs: {{logs_link}}"
)

# Team invitation template
EmailTemplate.objects.create(
    slug="team-invitation",
    subject="You're Invited to {{team_name}}!",
    html_content="""
        <h1>Team Invitation</h1>
        <p>Hi {{user_name}},</p>
        <p>{{inviter_name}} invited you to join their team on AutoAnalyst!</p>
        <p><a href="{{acceptance_link}}">Accept Invitation</a></p>
    """,
    text_content="Accept invitation: {{acceptance_link}}"
)
```

---

## API Endpoints Available

### Push Subscriptions
- `POST /api/notifications/push-subscribe/` - Subscribe device
- `DELETE /api/notifications/push-subscribe/{id}/` - Unsubscribe

### Notification Preferences
- `GET /api/notifications/preferences/` - Get preferences
- `PUT /api/notifications/preferences/` - Update preferences
- `POST /api/notifications/preferences/test-email/` - Send test email
- `POST /api/notifications/preferences/test-push/` - Send test push

### Notification Logs
- `GET /api/notifications/logs/` - List all notifications
- `GET /api/notifications/logs/{id}/` - View detail
- `GET /api/notifications/logs/recent/` - Last 10 notifications
- `GET /api/notifications/logs/by_type/?type=pipeline_completed` - Filter

---

## Frontend Integration (React)

### Subscribe to Push Notifications

```javascript
// Frontend push subscription code
async function subscribeToPushNotifications() {
  const registration = await navigator.serviceWorker.ready;
  
  const vapidPublicKey = VAPID_PUBLIC_KEY; // From server
  
  const subscription = await registration.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: urlBase64ToUint8Array(vapidPublicKey)
  });
  
  // Send subscription to backend
  await fetch('/api/notifications/push-subscribe/', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      endpoint: subscription.endpoint,
      p256dh: subscription.getKey('p256dh'),
      auth: subscription.getKey('auth'),
      device_type: 'web'
    })
  });
}
```

---

## Testing

Use the test script:
```bash
python manage.py shell < test_notifications.py
```

This will verify:
- ✅ All models accessible
- ✅ Email configuration
- ✅ Push notification configuration
- ✅ Send test email
- ✅ Send test push
- ✅ Notification logging

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Email not sending | Check EMAIL_HOST_USER + EMAIL_HOST_PASSWORD in .env |
| Push not working | Generate VAPID keys: `python -m pywebpush --gen-keys` |
| Template not found | Create templates in Django admin or shell |
| User not notified | Check NotificationPreference.should_notify() |
| Logs show errors | Check NotificationLog model for details |

---

## Production Checklist

- [ ] VAPID keys generated and added to .env
- [ ] Email credentials configured
- [ ] Google Sheets/Drive credentials added (if using)
- [ ] Email templates created
- [ ] Notification preferences created for existing users
- [ ] Pipeline tasks updated to call notification service
- [ ] Frontend service worker configured for push
- [ ] Test notifications sent successfully
- [ ] Logs reviewed for any errors
