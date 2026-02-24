from django.db import models


class Student(models.Model):
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)
    is_blocked = models.BooleanField(default=False)
    block_reason = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class Authority(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "Authorities"


class Complaint(models.Model):
    CATEGORY_CHOICES = [
        ('classroom', 'Classroom'),
        ('garbage', 'Garbage'),
        ('ground', 'Ground'),
        ('water_issue', 'Water Issue'),
        ('restroom', 'Restroom'),
        ('staff_room', 'Staff Room'),
    ]
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('solved', 'Solved'),
    ]
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='complaints')
    title = models.CharField(max_length=255)
    description = models.TextField()
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)
    proof = models.ImageField(upload_to='proofs/', blank=True, null=True)
    # GPS Location fields for photo verification
    user_latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    user_longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    photo_latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    photo_longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    photo_timestamp = models.DateTimeField(null=True, blank=True)
    is_location_verified = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(blank=True, null=True)
    resolved_by = models.ForeignKey(Authority, on_delete=models.SET_NULL, null=True, blank=True, related_name='resolved_complaints')

    def __str__(self):
        return f"{self.title} - {self.student}"


class Comment(models.Model):
    complaint  = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name='comments')
    student    = models.ForeignKey(Student,   on_delete=models.SET_NULL, null=True, blank=True, related_name='comments')
    authority  = models.ForeignKey(Authority, on_delete=models.SET_NULL, null=True, blank=True, related_name='comments')
    text       = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    @property
    def author_name(self):
        if self.authority:
            return f"🏛️ {self.authority.name} (Authority)"
        elif self.student:
            return f"🎓 {self.student.first_name} {self.student.last_name}"
        return "Unknown"

    @property
    def is_authority_comment(self):
        return self.authority is not None


class DeletedRecord(models.Model):
    """Stores full details of deleted complaints and comments for authority records."""
    TYPE_CHOICES = [
        ('complaint', 'Complaint'),
        ('comment', 'Comment'),
    ]
    record_type     = models.CharField(max_length=20, choices=TYPE_CHOICES)
    deleted_by      = models.ForeignKey(Authority, on_delete=models.SET_NULL, null=True, related_name='deleted_records')
    # Student info snapshot
    student_name    = models.CharField(max_length=255)
    student_email   = models.EmailField()
    # Content snapshot
    complaint_title = models.CharField(max_length=255, blank=True)
    complaint_category = models.CharField(max_length=100, blank=True)
    complaint_desc  = models.TextField(blank=True)
    comment_text    = models.TextField(blank=True)
    reason          = models.TextField(blank=True, null=True)
    deleted_at      = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-deleted_at']

    def __str__(self):
        return f"{self.record_type} deleted at {self.deleted_at}"


class Report(models.Model):
    student     = models.ForeignKey(Student,   on_delete=models.CASCADE, related_name='reports')
    complaint   = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name='reports')
    reported_by = models.ForeignKey(Authority, on_delete=models.CASCADE, related_name='filed_reports')
    reason      = models.TextField()
    created_at  = models.DateTimeField(auto_now_add=True)


class StudentSettings(models.Model):
    """User preferences and settings for students."""
    THEME_CHOICES = [
        ('light', 'Light'),
        ('dark', 'Dark'),
        ('auto', 'Auto (System)'),
    ]
    ACCENT_CHOICES = [
        ('orange', 'Sunset Orange'),
        ('blue', 'Ocean Blue'),
        ('green', 'Forest Green'),
        ('purple', 'Royal Purple'),
        ('pink', 'Rose Pink'),
    ]
    DEFAULT_TAB_CHOICES = [
        ('all', 'All Complaints'),
        ('solved', 'Solved'),
        ('unsolved', 'Pending'),
    ]
    
    student = models.OneToOneField(Student, on_delete=models.CASCADE, related_name='settings')
    
    # Appearance
    theme = models.CharField(max_length=10, choices=THEME_CHOICES, default='light')
    accent_color = models.CharField(max_length=20, choices=ACCENT_CHOICES, default='orange')
    compact_view = models.BooleanField(default=False, help_text="Use compact table rows")
    
    # Privacy
    anonymous_complaints = models.BooleanField(default=False, help_text="Hide your name from other students")
    show_email_to_others = models.BooleanField(default=False, help_text="Allow other students to see your email")
    
    # Notifications
    email_on_status_change = models.BooleanField(default=True, help_text="Email when complaint status changes")
    email_on_new_comment = models.BooleanField(default=True, help_text="Email when new comment is added")
    email_weekly_digest = models.BooleanField(default=False, help_text="Weekly summary of campus complaints")
    
    # Dashboard
    default_tab = models.CharField(max_length=20, choices=DEFAULT_TAB_CHOICES, default='all')
    complaints_per_page = models.IntegerField(default=10, choices=[(5, '5'), (10, '10'), (20, '20'), (50, '50')])
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Settings for {self.student}"

    class Meta:
        verbose_name_plural = "Student Settings"
