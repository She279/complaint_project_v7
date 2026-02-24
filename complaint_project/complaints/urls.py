from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),

    # Student auth
    path('student/signup/',  views.student_signup, name='student_signup'),
    path('student/login/',   views.student_login,  name='student_login'),
    path('student/logout/',  views.student_logout, name='student_logout'),

    # Student actions
    path('student/dashboard/',                           views.student_dashboard, name='student_dashboard'),
    path('student/file-complaint/',                      views.file_complaint,    name='file_complaint'),
    path('student/complaint/<int:complaint_id>/edit/',   views.edit_complaint,    name='edit_complaint'),
    path('student/complaint/<int:complaint_id>/delete/', views.delete_complaint,  name='delete_complaint'),
    path('student/complaint/<int:complaint_id>/',        views.complaint_detail,  name='complaint_detail'),
    path('student/settings/',                            views.student_settings,  name='student_settings'),

    # Authority auth
    path('authority/signup/', views.authority_signup, name='authority_signup'),
    path('authority/login/',  views.authority_login,  name='authority_login'),
    path('authority/logout/', views.authority_logout, name='authority_logout'),

    # Authority actions
    path('authority/dashboard/',                              views.authority_dashboard,        name='authority_dashboard'),
    path('authority/mark-solved/<int:complaint_id>/',         views.mark_solved,                name='mark_solved'),
    path('authority/delete-complaint/<int:complaint_id>/',    views.authority_delete_complaint,  name='authority_delete_complaint'),
    path('authority/report/<int:complaint_id>/',              views.report_student,             name='report_student'),
    path('authority/complaint/<int:complaint_id>/comments/',  views.complaint_detail,           name='authority_complaint_detail'),

    # Comments (both portals)
    path('comment/<int:comment_id>/edit/',   views.edit_comment,   name='edit_comment'),
    path('comment/<int:comment_id>/delete/', views.delete_comment, name='delete_comment'),
    
    # API endpoints
    path('api/auto-categorize/', views.auto_categorize_image, name='auto_categorize_image'),
]
