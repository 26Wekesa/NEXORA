from django.urls import path

from .views import (
    about, contact, faq, home, legal, portfolio, portfolio_detail, services,
    staff_dashboard, staff_customers, staff_projects, staff_project_detail,
    staff_orders, staff_order_detail, staff_payments, staff_products,
    staff_portfolio, staff_workspace,
)

app_name = 'core'

urlpatterns = [
    path('', home, name='home'),
    path('about/', about, name='about'),
    path('services/', services, name='services'),
    path('portfolio/', portfolio, name='portfolio'),
    path('portfolio/<slug:slug>/', portfolio_detail, name='portfolio_detail'),
    path('contact/', contact, name='contact'),
    path('faq/', faq, name='faq'),
    path('legal/<slug:page>/', legal, name='legal'),
    path('staff/dashboard/', staff_dashboard, name='staff_dashboard'),
    path('staff/customers/', staff_customers, name='staff_customers'),
    path('staff/projects/', staff_projects, name='staff_projects'),
    path('staff/projects/<str:reference_number>/', staff_project_detail, name='staff_project_detail'),
    path('staff/orders/', staff_orders, name='staff_orders'),
    path('staff/orders/<str:order_number>/', staff_order_detail, name='staff_order_detail'),
    path('staff/payments/', staff_payments, name='staff_payments'),
    path('staff/products/', staff_products, name='staff_products'),
    path('staff/portfolio/', staff_portfolio, name='staff_portfolio'),
    path('staff/categories/', staff_workspace, {'module_title': 'Product categories', 'active_module': 'categories'}, name='staff_categories'),
    path('staff/active-projects/', staff_workspace, {'module_title': 'Active projects', 'active_module': 'active-projects'}, name='staff_active_projects'),
    path('staff/quotations/', staff_workspace, {'module_title': 'Quotations', 'active_module': 'quotations'}, name='staff_quotations'),
    path('staff/services/', staff_workspace, {'module_title': 'Services', 'active_module': 'services'}, name='staff_services'),
    path('staff/downloads/', staff_workspace, {'module_title': 'Downloads and licenses', 'active_module': 'downloads'}, name='staff_downloads'),
    path('staff/support/', staff_workspace, {'module_title': 'Support tickets', 'active_module': 'support'}, name='staff_support'),
    path('staff/notifications/', staff_workspace, {'module_title': 'Notifications', 'active_module': 'notifications'}, name='staff_notifications'),
    path('staff/reports/', staff_workspace, {'module_title': 'Reports and analytics', 'active_module': 'reports'}, name='staff_reports'),
    path('staff/team/', staff_workspace, {'module_title': 'Staff management', 'active_module': 'team'}, name='staff_team'),
    path('staff/content/', staff_workspace, {'module_title': 'Website content', 'active_module': 'content'}, name='staff_content'),
    path('staff/settings/', staff_workspace, {'module_title': 'Settings', 'active_module': 'settings'}, name='staff_settings'),
]
