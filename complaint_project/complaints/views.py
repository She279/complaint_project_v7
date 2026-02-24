from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from django.http import JsonResponse
from .models import Student, Authority, Complaint, Comment, DeletedRecord, Report, StudentSettings
from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS
from datetime import datetime, timedelta
from decimal import Decimal
import math
import io
import re


def get_student(request):
    sid = request.session.get('student_id')
    if sid:
        try:
            return Student.objects.get(id=sid)
        except Student.DoesNotExist:
            pass
    return None


def get_authority(request):
    aid = request.session.get('authority_id')
    if aid:
        try:
            return Authority.objects.get(id=aid)
        except Authority.DoesNotExist:
            pass
    return None


# ── GPS Photo Validation Helpers ──────────────────────────────────────────────
def get_exif_data(image_file):
    """Extract EXIF data from an image file."""
    try:
        image_file.seek(0)
        img = Image.open(image_file)
        exif_data = {}
        if hasattr(img, '_getexif') and img._getexif():
            for tag_id, value in img._getexif().items():
                tag = TAGS.get(tag_id, tag_id)
                exif_data[tag] = value
        image_file.seek(0)
        return exif_data
    except Exception:
        return {}


def get_gps_coordinates(exif_data):
    """Extract GPS coordinates from EXIF data."""
    if 'GPSInfo' not in exif_data:
        return None, None
    
    gps_info = exif_data['GPSInfo']
    gps_data = {}
    for key, val in gps_info.items():
        decode = GPSTAGS.get(key, key)
        gps_data[decode] = val
    
    if 'GPSLatitude' not in gps_data or 'GPSLongitude' not in gps_data:
        return None, None
    
    def convert_to_degrees(value):
        """Convert GPS coordinates to degrees."""
        try:
            d = float(value[0])
            m = float(value[1])
            s = float(value[2])
            return d + (m / 60.0) + (s / 3600.0)
        except (TypeError, IndexError, ValueError):
            return None
    
    lat = convert_to_degrees(gps_data['GPSLatitude'])
    lon = convert_to_degrees(gps_data['GPSLongitude'])
    
    if lat is None or lon is None:
        return None, None
    
    if gps_data.get('GPSLatitudeRef', 'N') == 'S':
        lat = -lat
    if gps_data.get('GPSLongitudeRef', 'E') == 'W':
        lon = -lon
    
    return lat, lon


def get_photo_timestamp(exif_data):
    """Extract timestamp from EXIF data."""
    for tag in ['DateTimeOriginal', 'DateTime', 'DateTimeDigitized']:
        if tag in exif_data:
            try:
                dt_str = exif_data[tag]
                return datetime.strptime(dt_str, '%Y:%m:%d %H:%M:%S')
            except (ValueError, TypeError):
                continue
    return None


def calculate_distance(lat1, lon1, lat2, lon2):
    """Calculate distance between two GPS coordinates in meters using Haversine formula."""
    R = 6371000  # Earth's radius in meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    
    a = math.sin(delta_phi/2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    return R * c


def validate_photo_location(proof_file, user_lat, user_lon, max_distance=500, max_age_minutes=30):
    """
    Validate that the photo was taken at the user's current location and is recent.
    Returns: (is_valid, error_message, photo_lat, photo_lon, photo_timestamp)
    """
    if not proof_file:
        return True, None, None, None, None  # No photo to validate
    
    exif_data = get_exif_data(proof_file)
    
    # Get photo GPS coordinates
    photo_lat, photo_lon = get_gps_coordinates(exif_data)
    
    # Get photo timestamp
    photo_timestamp = get_photo_timestamp(exif_data)
    
    # If no GPS data in photo, we can't verify location
    if photo_lat is None or photo_lon is None:
        return False, "📍 Photo must have GPS location data. Please enable location services and take a new photo with your camera.", None, None, photo_timestamp
    
    # Validate location match
    if user_lat is not None and user_lon is not None:
        distance = calculate_distance(float(user_lat), float(user_lon), photo_lat, photo_lon)
        if distance > max_distance:
            return False, f"📍 Photo location doesn't match your current location (distance: {int(distance)}m). Please take a photo at the actual problem location.", photo_lat, photo_lon, photo_timestamp
    
    # Validate timestamp (photo should be recent)
    if photo_timestamp:
        now = datetime.now()
        age_minutes = (now - photo_timestamp).total_seconds() / 60
        if age_minutes > max_age_minutes:
            return False, f"⏰ Photo is too old ({int(age_minutes)} minutes ago). Please take a current photo of the problem.", photo_lat, photo_lon, photo_timestamp
        if age_minutes < -5:  # Photo timestamp in future (more than 5 mins tolerance for clock differences)
            return False, "⏰ Photo timestamp appears invalid. Please take a new photo.", photo_lat, photo_lon, photo_timestamp
    
    return True, None, photo_lat, photo_lon, photo_timestamp


# ── Home ──────────────────────────────────────────────────────────────────────
def home(request):
    return render(request, 'complaints/home.html')


# ── Email Validation Helper ───────────────────────────────────────────────────
def is_valid_email(email):
    """Check if email has valid format."""
    if not email or '@' not in email:
        return False
    # Basic email pattern check
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


# ── Student Auth ──────────────────────────────────────────────────────────────
def student_signup(request):
    if request.method == 'POST':
        first_name = request.POST.get('first_name', '').strip()
        last_name  = request.POST.get('last_name',  '').strip()
        email      = request.POST.get('email',      '').strip()
        password   = request.POST.get('password',   '').strip()
        
        # Validate email format
        if not is_valid_email(email):
            messages.error(request, 'Please enter a valid email address (e.g., example@domain.com).')
            return render(request, 'complaints/student_signup.html')
        
        if Student.objects.filter(email=email).exists():
            messages.error(request, 'This email is already registered.')
            return render(request, 'complaints/student_signup.html')
        student = Student.objects.create(first_name=first_name, last_name=last_name,
                               email=email, password=password)
        # Auto-login after signup
        request.session.flush()
        request.session['student_id'] = student.id
        request.session['student_name'] = f"{student.first_name} {student.last_name}"
        messages.success(request, '🎉 Welcome to CampusVoice! Your account has been created.')
        return redirect('student_dashboard')
    return render(request, 'complaints/student_signup.html')


def student_login(request):
    if request.method == 'POST':
        email    = request.POST.get('email',    '').strip()
        password = request.POST.get('password', '').strip()
        
        # Validate email format
        if not is_valid_email(email):
            messages.error(request, 'Please enter a valid email address.')
            return render(request, 'complaints/student_login.html')
        
        try:
            student = Student.objects.get(email=email, password=password)
            if student.is_blocked:
                messages.error(request,
                    '🚫 Your account has been blocked by the authority. '
                    'Reason: ' + (student.block_reason or 'Unnecessary complaint.') +
                    ' — Contact authority for clarification.')
                return render(request, 'complaints/student_login.html')
            request.session.flush()
            request.session['student_id']   = student.id
            request.session['student_name'] = f"{student.first_name} {student.last_name}"
            return redirect('student_dashboard')
        except Student.DoesNotExist:
            messages.error(request, 'Invalid email or password.')
    return render(request, 'complaints/student_login.html')


def student_logout(request):
    request.session.flush()
    return redirect('home')


# ── Authority Auth ────────────────────────────────────────────────────────────
def authority_signup(request):
    if request.method == 'POST':
        name     = request.POST.get('name',     '').strip()
        email    = request.POST.get('email',    '').strip()
        password = request.POST.get('password', '').strip()
        
        # Validate email format
        if not is_valid_email(email):
            messages.error(request, 'Please enter a valid email address (e.g., example@domain.com).')
            return render(request, 'complaints/authority_signup.html')
        
        if Authority.objects.filter(email=email).exists():
            messages.error(request, 'This email is already registered.')
            return render(request, 'complaints/authority_signup.html')
        authority = Authority.objects.create(name=name, email=email, password=password)
        # Auto-login after signup
        request.session.flush()
        request.session['authority_id'] = authority.id
        request.session['authority_name'] = authority.name
        messages.success(request, '🎉 Welcome! Your authority account has been created.')
        return redirect('authority_dashboard')
    return render(request, 'complaints/authority_signup.html')


def authority_login(request):
    if request.method == 'POST':
        email    = request.POST.get('email',    '').strip()
        password = request.POST.get('password', '').strip()
        
        # Validate email format
        if not is_valid_email(email):
            messages.error(request, 'Please enter a valid email address.')
            return render(request, 'complaints/authority_login.html')
        
        try:
            authority = Authority.objects.get(email=email, password=password)
            request.session.flush()
            request.session['authority_id']   = authority.id
            request.session['authority_name'] = authority.name
            return redirect('authority_dashboard')
        except Authority.DoesNotExist:
            messages.error(request, 'Invalid email or password.')
    return render(request, 'complaints/authority_login.html')


def authority_logout(request):
    request.session.flush()
    return redirect('home')


# ── Student Dashboard ─────────────────────────────────────────────────────────
def student_dashboard(request):
    student = get_student(request)
    if not student:
        return redirect('student_login')
    tab = request.GET.get('tab', 'all')
    all_complaints = Complaint.objects.select_related('student').filter(
        student__is_blocked=False).order_by('-created_at')
    solved   = all_complaints.filter(status='solved')
    unsolved = all_complaints.filter(status='pending')
    my_count = Complaint.objects.filter(student=student).count()
    return render(request, 'complaints/student_dashboard.html', {
        'student': student,
        'all_complaints': all_complaints,
        'solved_complaints': solved,
        'unsolved_complaints': unsolved,
        'my_complaints_count': my_count,
        'tab': tab,
    })


# ── File Complaint ────────────────────────────────────────────────────────────
def file_complaint(request):
    if get_authority(request):
        messages.error(request, 'Authorities cannot file complaints.')
        return redirect('authority_dashboard')
    student = get_student(request)
    if not student:
        return redirect('student_login')
    if request.method == 'POST':
        title       = request.POST.get('title',       '').strip()
        description = request.POST.get('description', '').strip()
        category    = request.POST.get('category',    '').strip()
        proof       = request.FILES.get('proof')
        
        # Get user's current GPS coordinates from form
        user_lat = request.POST.get('user_latitude')
        user_lon = request.POST.get('user_longitude')
        
        # Convert to Decimal if provided
        try:
            user_lat = Decimal(user_lat) if user_lat else None
            user_lon = Decimal(user_lon) if user_lon else None
        except (ValueError, TypeError):
            user_lat = user_lon = None
        
        # Validate photo if provided
        photo_lat = photo_lon = photo_timestamp = None
        is_location_verified = False
        
        if proof:
            is_valid, error_msg, photo_lat, photo_lon, photo_timestamp = validate_photo_location(
                proof, user_lat, user_lon, max_distance=500, max_age_minutes=30
            )
            
            if not is_valid:
                messages.error(request, error_msg)
                return render(request, 'complaints/file_complaint.html', {
                    'student': student,
                    'categories': Complaint.CATEGORY_CHOICES,
                    'form_data': {'title': title, 'description': description, 'category': category},
                })
            
            is_location_verified = True
        
        # Create complaint with GPS data
        Complaint.objects.create(
            student=student,
            title=title,
            description=description,
            category=category,
            proof=proof,
            user_latitude=user_lat,
            user_longitude=user_lon,
            photo_latitude=Decimal(str(photo_lat)) if photo_lat else None,
            photo_longitude=Decimal(str(photo_lon)) if photo_lon else None,
            photo_timestamp=photo_timestamp,
            is_location_verified=is_location_verified
        )
        messages.success(request, '✅ Complaint filed successfully!')
        return redirect('student_dashboard')
    return render(request, 'complaints/file_complaint.html', {
        'student': student,
        'categories': Complaint.CATEGORY_CHOICES,
    })


# ── Edit Complaint ────────────────────────────────────────────────────────────
def edit_complaint(request, complaint_id):
    student = get_student(request)
    if not student:
        return redirect('student_login')
    complaint = get_object_or_404(Complaint, id=complaint_id, student=student)
    if complaint.status == 'solved':
        messages.error(request, 'Solved complaints cannot be edited.')
        return redirect('student_dashboard')
    if request.method == 'POST':
        complaint.title       = request.POST.get('title',       '').strip()
        complaint.description = request.POST.get('description', '').strip()
        complaint.category    = request.POST.get('category',    '').strip()
        if request.FILES.get('proof'):
            complaint.proof = request.FILES.get('proof')
        complaint.save()
        messages.success(request, '✏️ Complaint updated!')
        return redirect('student_dashboard')
    return render(request, 'complaints/edit_complaint.html', {
        'student': student, 'complaint': complaint,
        'categories': Complaint.CATEGORY_CHOICES,
    })


# ── Delete Complaint (student own pending) ────────────────────────────────────
def delete_complaint(request, complaint_id):
    student = get_student(request)
    if not student:
        return redirect('student_login')
    complaint = get_object_or_404(Complaint, id=complaint_id, student=student, status='pending')
    complaint.delete()
    messages.success(request, '🗑️ Complaint deleted.')
    return redirect('student_dashboard')


# ── Complaint Detail + Comments ───────────────────────────────────────────────
def complaint_detail(request, complaint_id):
    student   = get_student(request)
    authority = get_authority(request)
    if not student and not authority:
        return redirect('student_login')

    complaint = get_object_or_404(Complaint, id=complaint_id, status='solved')
    comments  = complaint.comments.select_related('student', 'authority').all()

    if request.method == 'POST':
        text = request.POST.get('comment', '').strip()
        if text:
            if authority:
                Comment.objects.create(complaint=complaint, authority=authority, text=text)
            elif student:
                Comment.objects.create(complaint=complaint, student=student, text=text)
            messages.success(request, '💬 Comment posted!')
        if authority:
            return redirect('authority_complaint_detail', complaint_id=complaint_id)
        return redirect('complaint_detail', complaint_id=complaint_id)

    return render(request, 'complaints/complaint_detail.html', {
        'student': student, 'authority': authority,
        'complaint': complaint, 'comments': comments,
    })


# ── Edit Comment ──────────────────────────────────────────────────────────────
def edit_comment(request, comment_id):
    student   = get_student(request)
    authority = get_authority(request)
    comment   = get_object_or_404(Comment, id=comment_id)
    complaint_id = comment.complaint_id

    can_edit = (
        (authority and comment.authority and comment.authority.id == authority.id) or
        (student and comment.student and comment.student.id == student.id)
    )
    if not can_edit:
        messages.error(request, 'You can only edit your own comments.')
        if authority:
            return redirect('authority_complaint_detail', complaint_id=complaint_id)
        return redirect('complaint_detail', complaint_id=complaint_id)

    if request.method == 'POST':
        text = request.POST.get('text', '').strip()
        if text:
            comment.text = text
            comment.save()
            messages.success(request, '✏️ Comment updated.')
        if authority:
            return redirect('authority_complaint_detail', complaint_id=complaint_id)
        return redirect('complaint_detail', complaint_id=complaint_id)

    return render(request, 'complaints/edit_comment.html', {
        'comment': comment, 'student': student, 'authority': authority,
    })


# ── Delete Comment ────────────────────────────────────────────────────────────
def delete_comment(request, comment_id):
    student   = get_student(request)
    authority = get_authority(request)
    comment   = get_object_or_404(Comment, id=comment_id)
    complaint_id = comment.complaint_id

    can_delete = (
        authority or
        (student and comment.student and comment.student.id == student.id)
    )
    if not can_delete:
        messages.error(request, 'You can only delete your own comments.')
        return redirect('complaint_detail', complaint_id=complaint_id)

    # Save to DeletedRecord before deleting
    if comment.student:
        sname = f"{comment.student.first_name} {comment.student.last_name}"
        semail = comment.student.email
    else:
        sname = comment.authority.name if comment.authority else 'Unknown'
        semail = comment.authority.email if comment.authority else ''

    DeletedRecord.objects.create(
        record_type='comment',
        deleted_by=authority,
        student_name=sname,
        student_email=semail,
        complaint_title=comment.complaint.title,
        complaint_category=comment.complaint.get_category_display(),
        comment_text=comment.text,
        reason='Deleted by authority' if authority else 'Deleted by student',
    )
    comment.delete()
    messages.success(request, '🗑️ Comment deleted and recorded.')

    if authority:
        return redirect('authority_complaint_detail', complaint_id=complaint_id)
    return redirect('complaint_detail', complaint_id=complaint_id)


# ── Authority Dashboard ───────────────────────────────────────────────────────
def authority_dashboard(request):
    authority = get_authority(request)
    if not authority:
        return redirect('authority_login')

    tab = request.GET.get('tab', 'all')
    all_complaints = Complaint.objects.select_related('student').filter(
        student__is_blocked=False).order_by('-created_at')
    solved   = all_complaints.filter(status='solved')
    unsolved = all_complaints.filter(status='pending')

    # Reported — blocked students
    reported_complaints = Complaint.objects.select_related('student').filter(
        student__is_blocked=True).order_by('-created_at')
    reported_comments = Comment.objects.select_related(
        'student', 'authority', 'complaint').filter(
        student__isnull=False, student__is_blocked=True).order_by('-created_at')

    # Comments tab — active students + authority
    recent_comments = Comment.objects.select_related(
        'student', 'authority', 'complaint').filter(
        complaint__student__is_blocked=False).order_by('-created_at')[:50]

    # Deleted records
    deleted_records = DeletedRecord.objects.select_related('deleted_by').all()[:50]

    return render(request, 'complaints/authority_dashboard.html', {
        'authority': authority,
        'all_complaints': all_complaints,
        'solved_complaints': solved,
        'unsolved_complaints': unsolved,
        'recent_comments': recent_comments,
        'reported_complaints': reported_complaints,
        'reported_comments': reported_comments,
        'deleted_records': deleted_records,
        'tab': tab,
    })


def mark_solved(request, complaint_id):
    authority = get_authority(request)
    if not authority:
        return redirect('authority_login')
    complaint = get_object_or_404(Complaint, id=complaint_id)
    complaint.status      = 'solved'
    complaint.resolved_at = timezone.now()
    complaint.resolved_by = authority
    complaint.save()
    messages.success(request, f'✅ "{complaint.title}" marked as solved.')
    return redirect('authority_dashboard')


# ── Authority Delete Complaint (saves record) ─────────────────────────────────
def authority_delete_complaint(request, complaint_id):
    authority = get_authority(request)
    if not authority:
        return redirect('authority_login')
    complaint = get_object_or_404(Complaint, id=complaint_id)

    if request.method == 'POST':
        reason = request.POST.get('reason', '').strip()
        # Save full record before deleting
        DeletedRecord.objects.create(
            record_type='complaint',
            deleted_by=authority,
            student_name=f"{complaint.student.first_name} {complaint.student.last_name}",
            student_email=complaint.student.email,
            complaint_title=complaint.title,
            complaint_category=complaint.get_category_display(),
            complaint_desc=complaint.description,
            reason=reason,
        )
        complaint.delete()
        messages.success(request, '🗑️ Complaint deleted and saved to records.')
        return redirect('authority_dashboard')

    return render(request, 'complaints/authority_delete_complaint.html', {
        'complaint': complaint,
    })


# ── Report & Block Student ────────────────────────────────────────────────────
def report_student(request, complaint_id):
    authority = get_authority(request)
    if not authority:
        return redirect('authority_login')
    complaint = get_object_or_404(Complaint, id=complaint_id)
    student   = complaint.student

    if request.method == 'POST':
        reason = request.POST.get('reason', '').strip()
        if reason:
            Report.objects.create(complaint=complaint, student=student,
                                  reported_by=authority, reason=reason)
            student.is_blocked   = True
            student.block_reason = reason
            student.save()
            messages.success(request, f'🚫 "{student}" has been blocked.')
        return redirect('authority_dashboard')

    return render(request, 'complaints/report_student.html', {
        'complaint': complaint, 'student': student,
    })


# ── Student Settings ──────────────────────────────────────────────────────────
def student_settings(request):
    student = get_student(request)
    if not student:
        return redirect('student_login')
    
    # Get or create settings for this student
    settings, created = StudentSettings.objects.get_or_create(student=student)
    
    if request.method == 'POST':
        section = request.POST.get('section', '')
        
        if section == 'appearance':
            settings.theme = request.POST.get('theme', 'light')
            settings.accent_color = request.POST.get('accent_color', 'orange')
            settings.compact_view = request.POST.get('compact_view') == 'on'
            settings.save()
            # Store theme in session for immediate effect
            request.session['theme'] = settings.theme
            request.session['accent_color'] = settings.accent_color
            messages.success(request, '🎨 Appearance settings updated!')
            
        elif section == 'privacy':
            settings.anonymous_complaints = request.POST.get('anonymous_complaints') == 'on'
            settings.show_email_to_others = request.POST.get('show_email_to_others') == 'on'
            settings.save()
            messages.success(request, '🔒 Privacy settings updated!')
            
        elif section == 'notifications':
            settings.email_on_status_change = request.POST.get('email_on_status_change') == 'on'
            settings.email_on_new_comment = request.POST.get('email_on_new_comment') == 'on'
            settings.email_weekly_digest = request.POST.get('email_weekly_digest') == 'on'
            settings.save()
            messages.success(request, '🔔 Notification preferences saved!')
            
        elif section == 'dashboard':
            settings.default_tab = request.POST.get('default_tab', 'all')
            settings.complaints_per_page = int(request.POST.get('complaints_per_page', 10))
            settings.save()
            messages.success(request, '📊 Dashboard preferences saved!')
            
        elif section == 'profile':
            first_name = request.POST.get('first_name', '').strip()
            last_name = request.POST.get('last_name', '').strip()
            email = request.POST.get('email', '').strip()
            
            if first_name and last_name and email:
                # Check if email is taken by another user
                if Student.objects.exclude(id=student.id).filter(email=email).exists():
                    messages.error(request, '❌ This email is already in use.')
                else:
                    student.first_name = first_name
                    student.last_name = last_name
                    student.email = email
                    student.save()
                    # Update session
                    request.session['student_name'] = f"{first_name} {last_name}"
                    messages.success(request, '👤 Profile updated successfully!')
            else:
                messages.error(request, '❌ All profile fields are required.')
                
        elif section == 'password':
            current_password = request.POST.get('current_password', '')
            new_password = request.POST.get('new_password', '')
            confirm_password = request.POST.get('confirm_password', '')
            
            if current_password != student.password:
                messages.error(request, '❌ Current password is incorrect.')
            elif len(new_password) < 6:
                messages.error(request, '❌ New password must be at least 6 characters.')
            elif new_password != confirm_password:
                messages.error(request, '❌ New passwords do not match.')
            else:
                student.password = new_password
                student.save()
                messages.success(request, '🔐 Password changed successfully!')
        
        return redirect('student_settings')
    
    return render(request, 'complaints/student_settings.html', {
        'student': student,
        'settings': settings,
    })


# ── Auto-Categorize Image API ─────────────────────────────────────────────────
from django.views.decorators.csrf import csrf_exempt
import json

@csrf_exempt
def auto_categorize_image(request):
    """
    API endpoint to automatically categorize a complaint based on uploaded image.
    Returns the predicted category using AI image classification.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'POST method required'}, status=405)
    
    # Check if user is logged in as student
    student = get_student(request)
    if not student:
        return JsonResponse({'error': 'Authentication required'}, status=401)
    
    # Get uploaded image
    image_file = request.FILES.get('image')
    description = request.POST.get('description', '')
    
    if not image_file:
        return JsonResponse({'error': 'No image provided'}, status=400)
    
    try:
        # Import the classifier
        from .image_classifier import auto_categorize
        
        # Classify the image
        result = auto_categorize(image_file=image_file, description=description)
        
        # Map category to display name
        category_names = {
            'classroom': 'Classroom',
            'garbage': 'Garbage',
            'ground': 'Ground',
            'water_issue': 'Water Issue',
            'restroom': 'Restroom',
            'staff_room': 'Staff Room',
        }
        
        return JsonResponse({
            'success': True,
            'category': result['category'],
            'category_name': category_names.get(result['category'], result['category']),
            'confidence': round(result['confidence'] * 100, 1),
            'method': result['method'],
            'details': result['details'][:5]  # Limit details
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e),
            'category': 'classroom',  # Default fallback
            'category_name': 'Classroom',
            'confidence': 0,
            'method': 'error'
        })
