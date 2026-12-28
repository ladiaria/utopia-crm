# coding=utf-8
from support import views, location
from support.views import (
    assign_campaigns,
    list_campaigns_with_no_seller,
    assign_seller,
    seller_console_list_campaigns,
    seller_console_special_routes,
    seller_console_never_paid_issues,
    scheduled_activities,
    edit_address,
    send_promo,
    update_promo,
    product_change,
    book_additional_product,
    add_retention_discount,
    partial_unsubscription,
    book_unsubscription,
    reactivate_subscription,
    edit_products,
    api_new_address,
    api_dynamic_prices,
    invoicing_issues,
    debtor_contacts,
    NewIssueView,
    new_scheduled_task_total_pause,
    new_scheduled_task_address_change,
    new_scheduled_task_partial_pause,
    edit_pause,
    view_issue,
    register_activity,
    edit_envelopes,
    upload_payment_certificate,
    campaign_statistics_list,
    CampaignStatisticsDetailView,
    AllCampaignsStatusExportView,
    campaign_statistics_per_seller,
    seller_performance_by_time,
    unsubscription_statistics,
    scheduled_task_filter,
    edit_address_complementary_information,
    upload_do_not_call_numbers,
    tag_contacts,
    not_contacted_campaign,
    api_get_addresses,
)
from . import apis
from support.views.contacts import ContactCampaignStatusEditView
from support.views.all_views import (
    CommunityConsoleView,
    CommunityManagerAssignView,
    CommunityManagerDashboardView,
    CommunityManagerOverviewView,
    IssueListView,
    SellerAttendanceCalendarView,
    SellerAttendanceFilterView,
    SellerAttendanceView,
)
from support.views.campaign_management import (
    AddContactsToCampaignView,
    bulk_delete_campaign_status,
    campaign_management_menu,
)
from support.views.bulk_reassign_status import bulk_reassign_issue_status
from support.views.community_manager_release import CommunityManagerReleaseIssuesView
from support.views.community_manager_reports import ClosedIssuesReportView, LatePaymentsReportView
from support.views.issue_history import IssueHistoryView
from support.views.issue_release_log import IssueReleaseLogDetailView, IssueReleaseLogListView
from support.views.seller_offboarding import (
    ReleaseSellerContactsByCampaignView,
    SellerOffboardingConfirmView,
    SellerOffboardingListView,
)
from support.views.shared_campaign_contacts import SharedCampaignContactsView

from django.urls import path, re_path


urlpatterns = [
    path("assign_campaigns/", assign_campaigns, name="assign_campaigns"),
    path("add_contacts_to_campaign/", AddContactsToCampaignView.as_view(), name="add_contacts_to_campaign"),
    path("assign_sellers/", list_campaigns_with_no_seller, name="assign_to_seller"),
    path("assign_sellers/<int:campaign_id>/", assign_seller, name="assign_sellers"),
    path(
        "seller_console/",
        seller_console_list_campaigns,
        name="seller_console_list_campaigns",
    ),
    path(
        "seller_console_manager/<int:seller_id>/",
        seller_console_list_campaigns,
        name="seller_console_list_campaigns_manager",
    ),
    path(
        "seller_console/<str:category>/<int:campaign_id>/",
        views.SellerConsoleView.as_view(),
        name="seller_console",
    ),
    re_path(r"^special_routes/(\d+)/$", seller_console_special_routes, name="seller_console_special_routes"),
    path("never_paid_issues/", seller_console_never_paid_issues, name="seller_console_never_paid_issues"),
    path("scheduled_activities/", scheduled_activities, name="scheduled_activities"),
    re_path(r"^edit_address/(\d+)/$", edit_address),
    re_path(r"^edit_address/(\d+)/(\d+)/$", edit_address),
    path("import/", views.ImportContactsView.as_view(), name="import_contacts"),
    path("send_promo/<int:contact_id>/", send_promo, name="send_promo"),
    path("update_promo/<int:subscription_id>/", update_promo, name="update_promo"),
    path(
        "contacts/<int:contact_id>/new_subscription/", views.SubscriptionCreateView.as_view(), name="new_subscription"
    ),
    path(
        "contacts/<int:contact_id>/edit_subscription/<int:subscription_id>/",
        views.SubscriptionUpdateView.as_view(),
        name="edit_subscription",
    ),
    path("product_change/<int:subscription_id>/", product_change, name="product_change"),
    path("additional_product/<int:subscription_id>/", book_additional_product, name="additional_product"),
    path("add_retention_discount/<int:subscription_id>/", add_retention_discount, name="add_retention_discount"),
    path("partial_unsubscription/<int:subscription_id>/", partial_unsubscription, name="partial_unsubscription"),
    path("book_unsubscription/<int:subscription_id>/", book_unsubscription, name="book_unsubscription"),
    path("reactivate_subscription/<int:subscription_id>/", reactivate_subscription, name="reactivate_subscription"),
    path("edit_products/<int:subscription_id>/", edit_products, name="edit_products"),
    path("contacts/", views.ContactListView.as_view(), name="contact_list"),
    path("contacts/<int:contact_id>/history", views.history_extended, name="history_extended"),
    path("api_new_address/<int:contact_id>/", api_new_address),
    path("api_dynamic_prices/", api_dynamic_prices),
    path("api_get_addresses/<int:contact_id>/", api_get_addresses, name="api_get_addresses"),
    # Issues
    path("community_console/", CommunityConsoleView.as_view(), name="community_console"),
    path("community_manager/", CommunityManagerDashboardView.as_view(), name="community_manager_dashboard"),
    path(
        "community_manager/assign/<int:sub_category_id>/",
        CommunityManagerAssignView.as_view(),
        name="community_manager_assign",
    ),
    path("community_manager/overview/", CommunityManagerOverviewView.as_view(), name="community_manager_overview"),
    path(
        "community_manager/release/<int:user_id>/",
        CommunityManagerReleaseIssuesView.as_view(),
        name="community_manager_release_issues",
    ),
    path("community_manager/history/", ClosedIssuesReportView.as_view(), name="community_manager_history"),
    path("community_manager/late_payments/", LatePaymentsReportView.as_view(), name="community_manager_late_payments"),
    path("community_manager/releases/", IssueReleaseLogListView.as_view(), name="issue_release_log_list"),
    path(
        "community_manager/releases/<int:release_log_id>/",
        IssueReleaseLogDetailView.as_view(),
        name="issue_release_log_detail",
    ),
    path("list_issues/", IssueListView.as_view(), name="list_issues"),
    path("bulk_reassign_issue_status/", bulk_reassign_issue_status, name="bulk_reassign_issue_status"),
    path("invoicing_issues/", invoicing_issues, name="invoicing_issues"),
    path("debtor_contacts/", debtor_contacts, name="debtor_contacts"),
    path("new_issue/<int:contact_id>/<str:category>/", NewIssueView.as_view(), name="new_issue"),
    re_path(
        r"^new_scheduled_task/total_pause/(\d+)/$",
        new_scheduled_task_total_pause,
        name="new_scheduled_task_total_pause",
    ),
    re_path(
        r"^new_scheduled_task/address_change/(\d+)/$",
        new_scheduled_task_address_change,
        name="new_scheduled_task_address_change",
    ),
    re_path(
        r"^new_scheduled_task/partial_pause/(\d+)/$",
        new_scheduled_task_partial_pause,
        name="new_scheduled_task_partial_pause",
    ),
    path("pause/<int:start_id>/edit/", edit_pause, name="edit_pause"),
    path("view_issue/<int:issue_id>/", view_issue, name="view_issue"),
    path("view_issue/<int:issue_id>/history/", IssueHistoryView.as_view(), name="issue_history"),
    path("register_activity/", register_activity, name="register_activity"),
    path("contacts/<int:pk>/edit/", views.ContactUpdateView.as_view(), name="edit_contact"),
    path("contacts/new/", views.ContactCreateView.as_view(), name="create_contact"),
    path("contacts/<int:pk>/", views.ContactDetailView.as_view(), name="contact_detail"),
    path(
        "contacts/<int:contact_id>/newsletters/overview/",
        views.contact_newsletters_overview,
        name="contact_newsletters_overview",
    ),
    path(
        "contacts/<int:contact_id>/newsletters/form/",
        views.contact_newsletters_form,
        name="contact_newsletters_form",
    ),
    path(
        "contacts/<int:contact_id>/newsletters/toggle/",
        views.contact_newsletter_toggle,
        name="contact_newsletter_toggle",
    ),
    re_path(r"^edit_envelopes/(\d+)/$", edit_envelopes, name="edit_envelopes"),
    re_path(r"^upload_payment_certificate/(\d+)/$", upload_payment_certificate, name="upload_payment_certificate"),
    path(
        "address_complementary_information/<int:address_id>/",
        edit_address_complementary_information,
        name="edit_address_complementary_information",
    ),
    path("campaign_statistics/", campaign_statistics_list, name="campaign_statistics_list"),
    path(
        "campaign_statistics/export_all/",
        AllCampaignsStatusExportView.as_view(),
        name="all_campaigns_status_export",
    ),
    re_path(
        r"^campaign_statistics/(?P<campaign_id>\d+)/$",
        CampaignStatisticsDetailView.as_view(),
        name="campaign_statistics_detail",
    ),
    re_path(
        r"^campaign_statistics/by_seller/(\d+)/$",
        campaign_statistics_per_seller,
        name="campaign_statistics_per_seller",
    ),
    path("campaign_statistics/performance_by_time/", seller_performance_by_time, name="seller_performance_by_time"),
    path("unsubscription_statistics/", unsubscription_statistics, name="unsubscription_statistics"),
    path("release_seller_contacts/", SellerOffboardingListView.as_view(), name="release_seller_contacts"),
    path(
        "release_seller_contacts/<int:seller_id>/",
        SellerOffboardingConfirmView.as_view(),
        name="release_seller_contacts",
    ),
    path(
        "release_seller_contacts_by_campaign/<int:seller_id>/",
        ReleaseSellerContactsByCampaignView.as_view(),
        name="release_seller_contacts_by_campaign",
    ),
    path(
        "release_seller_contacts_by_campaign/<int:seller_id>/<int:campaign_id>/",
        ReleaseSellerContactsByCampaignView.as_view(),
        name="release_seller_contacts_by_campaign",
    ),
    path("scheduled_task_filter/", scheduled_task_filter, name="scheduled_task_filter"),
    path("upload_do_not_call_numbers/", upload_do_not_call_numbers, name="upload_do_not_call_numbers"),
    path("tag_contacts/", tag_contacts, name="tag_contacts"),
    path("bulk_delete_campaign_status/", bulk_delete_campaign_status, name="bulk_delete_campaign_status"),
    path(
        "contacts_in_several_campaigns/",
        SharedCampaignContactsView.as_view(),
        name="shared_campaign_contacts",
    ),
    path("not_contacted_campaign/<int:campaign_id>/", not_contacted_campaign, name="not_contacted_campaign"),
    path(
        "campaign_status/<int:pk>/edit/",
        ContactCampaignStatusEditView.as_view(),
        name="edit_campaign_status",
    ),
    path("contacts/<int:contact_id>/agregar_direccion/", location.agregar_direccion, name="agregar_direccion"),
    path(
        "contacts/<int:contact_id>/direccion_guardada/<int:address_id>/",
        location.direccion_guardada,
        name="direccion_guardada",
    ),
    path(
        "contacts/<int:contact_id>/editar_direccion/<int:address_id>/",
        location.editar_direccion,
        name="editar_direccion",
    ),
    path(
        "contacts/<int:contact_id>/normalizar_direccion/<int:address_id>/",
        location.normalizar_direccion,
        name="normalizar_direccion",
    ),
    path(
        "ajax/sugerir_direccion_autocompletar/",
        location.sugerir_direccion_autocompletar,
        name="ajax_sugerir_direccion_autocompletar",
    ),
    path(
        "sales_record_filter/",
        views.SalesRecordFilterManagersView.as_view(),
        name="sales_record_filter",
    ),
    path(
        "my_sales/",
        views.SalesRecordFilterSellersView.as_view(),
        name="my_sales",
    ),
    path(
        "validate_sale/<int:pk>/",
        views.ValidateSubscriptionSalesRecord.as_view(),
        name="validate_sale",
    ),
    path(
        "validate_subscription/<int:pk>/",
        views.ValidateSubscriptionRedirectView.as_view(),
        name="validate_subscription",
    ),
    path(
        "subscription/<int:subscription_id>/add_sales_record/",
        views.SalesRecordCreateView.as_view(),
        name="add_sales_record",
    ),
    path(
        "subscription_end_date_list/",
        views.SubscriptionEndDateListView.as_view(),
        name="subscription_end_date_list",
    ),
    path(
        "contacts/<int:contact_id>/corporate-subscription/new/",
        views.CorporateSubscriptionCreateView.as_view(),
        name="create_corporate_subscription",
    ),
    path(
        "corporate-subscriptions/",
        views.CorporateSubscriptionListView.as_view(),
        name="corporate_subscription_list",
    ),
    path(
        "corporate-subscriptions/<int:subscription_id>/",
        views.CorporateSubscriptionDetailView.as_view(),
        name="corporate_subscription_detail",
    ),
    path(
        "subscription/<int:subscription_id>/affiliate/new/",
        views.AffiliateSubscriptionCreateView.as_view(),
        name="add_affiliate_subscription",
    ),
    path("contacts/<int:contact_id>/create_activity/", views.ActivityCreateView.as_view(), name="create_activity"),
    path("activity/<int:pk>/", views.ActivityDetailView.as_view(), name="activity_detail"),
    path("contact_invoices_htmx/<int:contact_id>/", views.contact_invoices_htmx, name="contact_invoices_htmx"),
    path(
        "contact_activities_htmx/<int:contact_id>/", views.contact_activities_htmx, name="contact_activities_htmx"
    ),
    path(
        "check_for_existing_contacts/",
        views.CheckForExistingContactsView.as_view(),
        name="check_for_existing_contacts",
    ),
    path("tag_analysis/", views.TagAnalysisView.as_view(), name="tag_analysis"),
    path(
        "last_read_articles/<int:contact_id>/",
        views.last_read_articles,
        name="last_read_articles",
    ),
    path(
        'contact/<int:contact_id>/create-free-subscription/',
        views.create_free_subscription,
        name='create_free_subscription',
    ),
    path(
        'subscription/<int:subscription_id>/update-free-subscription/',
        views.update_free_subscription,
        name='update_free_subscription',
    ),
    path("seller_attendance/", SellerAttendanceView.as_view(), name="seller_attendance"),
    path("seller_attendance/calendar/", SellerAttendanceCalendarView.as_view(), name="seller_attendance_calendar"),
    path("seller_attendance/filter/", SellerAttendanceFilterView.as_view(), name="seller_attendance_filter"),
    path("campaign_management/", campaign_management_menu, name="campaign_management"),
    path("email_takeovers/", views.EmailTakeoverQueueView.as_view(), name="email_takeover_queue"),
    path(
        "email_takeovers/<int:pk>/resolve/",
        views.EmailTakeoverResolveView.as_view(),
        name="email_takeover_resolve",
    ),
    path("email_takeovers/on_demand/", views.EmailTakeoverOnDemandView.as_view(), name="email_takeover_on_demand"),
]

# Api views
urlpatterns += [
    path("api/create_issue/", apis.create_issue_api, name="create_issue_api"),
]
