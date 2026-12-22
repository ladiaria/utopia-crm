from datetime import date

from django.contrib.auth.models import Group, Permission, User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.choices import ACTIVITY_STATUS, CAMPAIGN_STATUS, CLOSED_CAMPAIGN_RESOLUTIONS
from core.groups import sync_groups
from core.models import Activity, ContactCampaignStatus, ContactProductHistory, SubscriptionProduct
from support.models import Issue, IssueStatus, SalesRecord, Seller
from support.services.seller_offboarding import offboard_seller, seller_offboarding_preview
from tests.factories import (
    AddressFactory,
    CampaignFactory,
    ContactFactory,
    ProductFactory,
    SubscriptionFactory,
)


class SellerOffboardingServiceTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        sync_groups(app_labels=["core"])
        cls.admin_user = User.objects.create_user(username="offboard-admin", password="x", is_staff=True)
        cls.admin_user.groups.add(Group.objects.get(name="Admins"))
        cls.seller_user = User.objects.create_user(username="seller-leaving", password="x", is_staff=True)
        cls.target_user = User.objects.create_user(username="seller-target", password="x", is_staff=True)
        cls.campaign = CampaignFactory(name="Active Campaign", active=True)
        cls.other_campaign = CampaignFactory(name="Second Active Campaign", active=True)
        cls.inactive_campaign = CampaignFactory(name="Inactive Campaign", active=False)
        cls.product = ProductFactory(type="S", digital=False)
        cls.open_issue_status = IssueStatus.objects.create(name="Open", is_terminal=False)
        cls.closed_issue_status = IssueStatus.objects.create(name="Closed", is_terminal=True)

    def setUp(self):
        self.seller = Seller.objects.create(name="Leaving Seller", internal=True, user=self.seller_user)
        self.target = Seller.objects.create(name="Target Seller", internal=True, user=self.target_user)
        self.external_seller = Seller.objects.create(name="External Seller", internal=False)

    def _ccs(self, status, resolution=None, campaign=None, contact=None, seller=None):
        return ContactCampaignStatus.objects.create(
            contact=contact or ContactFactory(),
            campaign=campaign or self.campaign,
            status=status,
            campaign_resolution=resolution,
            seller=seller if seller is not None else self.seller,
        )

    def _activity(self, contact, status=ACTIVITY_STATUS.PENDING, campaign=None, seller=None):
        return Activity.objects.create(
            contact=contact,
            campaign=campaign or self.campaign,
            seller=seller if seller is not None else self.seller,
            activity_type="C",
            status=status,
            datetime=timezone.now(),
        )

    def test_releases_open_statuses_and_in_progress_resolutions_leaves_closed_and_inactive_alone(self):
        releasable = [
            self._ccs(CAMPAIGN_STATUS.NOT_YET_CONTACTED, None),
            self._ccs(CAMPAIGN_STATUS.NOT_YET_CONTACTED, ""),
            self._ccs(CAMPAIGN_STATUS.CONTACTED, "SC"),
            self._ccs(CAMPAIGN_STATUS.CONTACTED, "SP"),
            self._ccs(CAMPAIGN_STATUS.CALLED_COULD_NOT_CONTACT, "CL"),
            self._ccs(CAMPAIGN_STATUS.CALLED_COULD_NOT_CONTACT, "NF"),
            self._ccs(CAMPAIGN_STATUS.SWITCH_TO_MORNING, "NF"),
            self._ccs(CAMPAIGN_STATUS.SWITCH_TO_AFTERNOON, None),
        ]
        untouched = [
            self._ccs(CAMPAIGN_STATUS.ENDED_WITH_CONTACT, "S2"),
            self._ccs(CAMPAIGN_STATUS.ENDED_WITHOUT_CONTACT, "CW"),
            # Even with an open status, a closing/sale resolution must never be released.
            self._ccs(CAMPAIGN_STATUS.CONTACTED, "S1"),
            # Open status on an inactive campaign must stay untouched.
            self._ccs(CAMPAIGN_STATUS.NOT_YET_CONTACTED, None, campaign=self.inactive_campaign),
        ]
        for code in CLOSED_CAMPAIGN_RESOLUTIONS:
            untouched.append(self._ccs(CAMPAIGN_STATUS.ENDED_WITH_CONTACT, code))

        result = offboard_seller(self.seller, done_by=self.admin_user)

        self.seller.refresh_from_db()
        self.assertFalse(self.seller.internal)
        self.assertCountEqual(result["released_ccs_ids"], [ccs.id for ccs in releasable])
        self.assertEqual(result["reassigned_ccs_ids"], [])
        self.assertEqual(result["reassigned_agenda_ids"], [])

        for ccs in releasable:
            ccs.refresh_from_db()
            self.assertIsNone(ccs.seller)
        for ccs in untouched:
            ccs.refresh_from_db()
            self.assertEqual(ccs.seller, self.seller)

    def test_reassigns_pending_agendas_and_matching_campaign_contacts_only_in_active_campaigns(self):
        contact_with_pending = ContactFactory()
        contact_with_delayed = ContactFactory()
        contact_with_completed = ContactFactory()
        contact_with_expired = ContactFactory()
        contact_inactive_camp = ContactFactory()

        ccs_pending = self._ccs(CAMPAIGN_STATUS.CONTACTED, "SC", contact=contact_with_pending)
        # Same contact in another active campaign WITHOUT a pending agenda must go to None, not target.
        ccs_pending_other_camp = self._ccs(
            CAMPAIGN_STATUS.NOT_YET_CONTACTED, None, campaign=self.other_campaign, contact=contact_with_pending
        )
        ccs_delayed = self._ccs(CAMPAIGN_STATUS.CALLED_COULD_NOT_CONTACT, "CL", contact=contact_with_delayed)
        ccs_completed = self._ccs(CAMPAIGN_STATUS.NOT_YET_CONTACTED, None, contact=contact_with_completed)
        ccs_expired = self._ccs(CAMPAIGN_STATUS.CALLED_COULD_NOT_CONTACT, "NF", contact=contact_with_expired)
        ccs_inactive = self._ccs(
            CAMPAIGN_STATUS.CONTACTED, "SC", campaign=self.inactive_campaign, contact=contact_inactive_camp
        )

        act_pending = self._activity(contact_with_pending, status=ACTIVITY_STATUS.PENDING)
        act_delayed = self._activity(contact_with_delayed, status=ACTIVITY_STATUS.DELAYED)
        act_completed = self._activity(contact_with_completed, status=ACTIVITY_STATUS.COMPLETED)
        act_expired = self._activity(contact_with_expired, status=ACTIVITY_STATUS.EXPIRED)
        act_inactive = self._activity(
            contact_inactive_camp, status=ACTIVITY_STATUS.PENDING, campaign=self.inactive_campaign
        )

        with self.assertLogs("support.services.seller_offboarding", level="INFO") as logs:
            result = offboard_seller(self.seller, agenda_seller=self.target, done_by=self.admin_user)

        self.assertCountEqual(result["reassigned_agenda_ids"], [act_pending.id, act_delayed.id])
        self.assertCountEqual(result["reassigned_ccs_ids"], [ccs_pending.id, ccs_delayed.id])
        self.assertCountEqual(result["released_ccs_ids"], [ccs_pending_other_camp.id, ccs_completed.id, ccs_expired.id])

        for act in (act_pending, act_delayed):
            act.refresh_from_db()
            self.assertEqual(act.seller, self.target)
        for act in (act_completed, act_expired, act_inactive):
            act.refresh_from_db()
            self.assertEqual(act.seller, self.seller)

        for ccs in (ccs_pending, ccs_delayed):
            ccs.refresh_from_db()
            self.assertEqual(ccs.seller, self.target)
        for ccs in (ccs_pending_other_camp, ccs_completed, ccs_expired):
            ccs.refresh_from_db()
            self.assertIsNone(ccs.seller)
        ccs_inactive.refresh_from_db()
        self.assertEqual(ccs_inactive.seller, self.seller)

        log_output = "\n".join(logs.output)
        self.assertIn(self.seller.name, log_output)
        self.assertIn(self.admin_user.username, log_output)
        self.assertIn(str(act_pending.id), log_output)
        self.assertIn(str(ccs_pending.id), log_output)

    def test_does_not_touch_sales_credit_or_history(self):
        contact = ContactFactory()
        address = AddressFactory(contact=contact)
        subscription = SubscriptionFactory(contact=contact)
        sp = SubscriptionProduct.objects.create(
            subscription=subscription, product=self.product, address=address, seller=self.seller
        )
        sales_record = SalesRecord.objects.create(
            seller=self.seller, subscription=subscription, price=100, campaign=self.campaign
        )
        history = ContactProductHistory.objects.create(
            contact=contact,
            subscription=subscription,
            product=self.product,
            campaign=self.campaign,
            status="A",
            seller=self.seller,
            date=date.today(),
        )
        self._ccs(CAMPAIGN_STATUS.NOT_YET_CONTACTED, None, contact=contact)

        offboard_seller(self.seller, done_by=self.admin_user)

        sp.refresh_from_db()
        sales_record.refresh_from_db()
        history.refresh_from_db()
        self.assertEqual(sp.seller, self.seller)
        self.assertEqual(sales_record.seller, self.seller)
        self.assertEqual(history.seller, self.seller)

    def test_validation_errors_roll_back_changes(self):
        contact = ContactFactory()
        ccs = self._ccs(CAMPAIGN_STATUS.CONTACTED, "SC", contact=contact)
        act = self._activity(contact, status=ACTIVITY_STATUS.PENDING)

        for bad_target in (None, self.seller, self.external_seller):
            with self.assertRaises(ValidationError):
                offboard_seller(self.seller, agenda_seller=bad_target, done_by=self.admin_user)

            self.seller.refresh_from_db()
            ccs.refresh_from_db()
            act.refresh_from_db()
            self.assertTrue(self.seller.internal)
            self.assertEqual(ccs.seller, self.seller)
            self.assertEqual(act.seller, self.seller)

    def test_preview_counts_open_issues_excluding_terminal(self):
        contact = ContactFactory()
        Issue.objects.create(
            contact=contact, date=date.today(), assigned_to=self.seller_user, status=self.open_issue_status
        )
        Issue.objects.create(
            contact=contact, date=date.today(), assigned_to=self.seller_user, status=self.closed_issue_status
        )
        preview = seller_offboarding_preview(self.seller)
        self.assertEqual(preview["open_issues_count"], 1)


class SellerOffboardingViewsTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        sync_groups(app_labels=["core"])
        cls.admin = User.objects.create_user(username="view-admin", password="x", is_staff=True)
        cls.admin.groups.add(Group.objects.get(name="Admins"))
        cls.manager = User.objects.create_user(username="view-manager", password="x", is_staff=True)
        cls.manager.groups.add(Group.objects.get(name="Managers"))
        cls.superuser = User.objects.create_superuser(username="view-super", email="super@example.com", password="x")
        cls.perm_user = User.objects.create_user(username="view-perm", password="x", is_staff=True)
        cls.perm_user.user_permissions.add(Permission.objects.get(codename="can_offboard_seller"))
        cls.non_admin = User.objects.create_user(username="view-staff", password="x", is_staff=True)
        cls.seller_user = User.objects.create_user(username="view-seller", password="x", is_staff=True)
        cls.campaign_a = CampaignFactory(name="Camp A", active=True)
        cls.campaign_b = CampaignFactory(name="Camp B", active=True)
        cls.open_status = IssueStatus.objects.create(name="Open", is_terminal=False)

    def setUp(self):
        self.seller = Seller.objects.create(name="Ana Vendedora", internal=True, user=self.seller_user)
        self.target = Seller.objects.create(name="Beto Destino", internal=True)
        self.inactive_seller = Seller.objects.create(name="Carlos Inactivo", internal=False)

    def test_permissions_require_can_offboard_seller_or_superuser(self):
        list_url = reverse("release_seller_contacts")
        confirm_url = reverse("release_seller_contacts", args=[self.seller.id])
        by_campaign_url = reverse("release_seller_contacts_by_campaign", args=[self.seller.id])
        by_campaign_exec_url = reverse("release_seller_contacts_by_campaign", args=[self.seller.id, self.campaign_a.id])
        menu_url = reverse("campaign_management")

        # Anonymous gets redirected to login
        self.assertEqual(self.client.get(list_url).status_code, 302)

        # Staff user without the permission gets 403 everywhere
        self.client.force_login(self.non_admin)
        for url in (list_url, confirm_url, by_campaign_url):
            self.assertEqual(self.client.get(url).status_code, 403)
        for url in (confirm_url, by_campaign_exec_url):
            self.assertEqual(self.client.post(url).status_code, 403)

        # User with the direct permission can access the offboarding views
        self.client.force_login(self.perm_user)
        for url in (list_url, confirm_url, by_campaign_url):
            self.assertEqual(self.client.get(url).status_code, 200)

        # Admins, Managers, and superusers have access and see the card in Campaign Management
        for allowed_user in (self.admin, self.manager, self.superuser):
            with self.subTest(user=allowed_user.username):
                self.client.force_login(allowed_user)
                for url in (list_url, confirm_url, by_campaign_url):
                    self.assertEqual(self.client.get(url).status_code, 200)
                self.assertContains(self.client.get(menu_url), list_url)

    def test_list_view_shows_all_active_internal_sellers_and_counts(self):
        # Seller with zero status-1 contacts (only status 3 and 6) must still appear.
        ContactCampaignStatus.objects.create(
            contact=ContactFactory(),
            campaign=self.campaign_a,
            status=CAMPAIGN_STATUS.CALLED_COULD_NOT_CONTACT,
            campaign_resolution="CL",
            seller=self.seller,
        )
        ContactCampaignStatus.objects.create(
            contact=ContactFactory(),
            campaign=self.campaign_b,
            status=CAMPAIGN_STATUS.SWITCH_TO_MORNING,
            seller=self.seller,
        )
        Activity.objects.create(
            contact=ContactFactory(),
            campaign=self.campaign_a,
            seller=self.seller,
            activity_type="C",
            status=ACTIVITY_STATUS.PENDING,
            datetime=timezone.now(),
        )

        self.client.force_login(self.admin)
        response = self.client.get(reverse("release_seller_contacts"))
        self.assertEqual(response.status_code, 200)

        sellers = {s.id: s for s in response.context["seller_list"]}
        self.assertIn(self.seller.id, sellers)
        self.assertIn(self.target.id, sellers)
        self.assertNotIn(self.inactive_seller.id, sellers)
        self.assertEqual(sellers[self.seller.id].open_contacts_count, 2)
        self.assertEqual(sellers[self.seller.id].pending_agendas_count, 1)
        self.assertEqual(sellers[self.target.id].open_contacts_count, 0)

    def test_confirm_get_does_not_mutate_and_shows_issues_link_post_executes(self):
        contact_pool = ContactFactory()
        contact_agenda = ContactFactory()
        ccs_pool = ContactCampaignStatus.objects.create(
            contact=contact_pool,
            campaign=self.campaign_a,
            status=CAMPAIGN_STATUS.CALLED_COULD_NOT_CONTACT,
            campaign_resolution="NF",
            seller=self.seller,
        )
        ccs_agenda = ContactCampaignStatus.objects.create(
            contact=contact_agenda,
            campaign=self.campaign_a,
            status=CAMPAIGN_STATUS.CONTACTED,
            campaign_resolution="SC",
            seller=self.seller,
        )
        agenda = Activity.objects.create(
            contact=contact_agenda,
            campaign=self.campaign_a,
            seller=self.seller,
            activity_type="C",
            status=ACTIVITY_STATUS.PENDING,
            datetime=timezone.now(),
        )
        Issue.objects.create(
            contact=contact_pool,
            date=date.today(),
            assigned_to=self.seller_user,
            status=self.open_status,
        )

        self.client.force_login(self.admin)
        url = reverse("release_seller_contacts", args=[self.seller.id])

        get_response = self.client.get(url)
        self.assertEqual(get_response.status_code, 200)
        self.assertContains(get_response, reverse("community_manager_overview"))

        self.seller.refresh_from_db()
        ccs_pool.refresh_from_db()
        ccs_agenda.refresh_from_db()
        agenda.refresh_from_db()
        self.assertTrue(self.seller.internal)
        self.assertEqual(ccs_pool.seller, self.seller)
        self.assertEqual(ccs_agenda.seller, self.seller)
        self.assertEqual(agenda.seller, self.seller)

        # POST without agenda_seller fails validation and leaves DB untouched.
        bad_post = self.client.post(url, {})
        self.assertEqual(bad_post.status_code, 200)
        self.seller.refresh_from_db()
        self.assertTrue(self.seller.internal)

        # POST with valid agenda_seller executes offboarding.
        good_post = self.client.post(url, {"agenda_seller": self.target.id}, follow=True)
        self.assertRedirects(good_post, reverse("release_seller_contacts"))
        self.seller.refresh_from_db()
        ccs_pool.refresh_from_db()
        ccs_agenda.refresh_from_db()
        agenda.refresh_from_db()
        self.assertFalse(self.seller.internal)
        self.assertIsNone(ccs_pool.seller)
        self.assertEqual(ccs_agenda.seller, self.target)
        self.assertEqual(agenda.seller, self.target)

        # Released contact with NF resolution appears in assign_to_seller count.
        distribute_response = self.client.get(reverse("assign_to_seller"))
        self.assertEqual(distribute_response.status_code, 200)
        campaigns = {c.id: c for c in distribute_response.context["campaign_list"]}
        self.assertEqual(campaigns[self.campaign_a.id].count, 1)

    def test_release_by_campaign_requires_post_and_keeps_agendas_and_seller_active(self):
        contact_free = ContactFactory()
        contact_agenda = ContactFactory()
        ccs_free = ContactCampaignStatus.objects.create(
            contact=contact_free,
            campaign=self.campaign_a,
            status=CAMPAIGN_STATUS.CALLED_COULD_NOT_CONTACT,
            campaign_resolution="CL",
            seller=self.seller,
        )
        ccs_agenda = ContactCampaignStatus.objects.create(
            contact=contact_agenda,
            campaign=self.campaign_a,
            status=CAMPAIGN_STATUS.CONTACTED,
            campaign_resolution="SC",
            seller=self.seller,
        )
        ccs_other = ContactCampaignStatus.objects.create(
            contact=ContactFactory(),
            campaign=self.campaign_b,
            status=CAMPAIGN_STATUS.NOT_YET_CONTACTED,
            seller=self.seller,
        )
        agenda = Activity.objects.create(
            contact=contact_agenda,
            campaign=self.campaign_a,
            seller=self.seller,
            activity_type="C",
            status=ACTIVITY_STATUS.PENDING,
            datetime=timezone.now(),
        )

        self.client.force_login(self.admin)
        exec_url = reverse("release_seller_contacts_by_campaign", args=[self.seller.id, self.campaign_a.id])

        # GET on execution endpoint must not mutate.
        get_response = self.client.get(exec_url)
        self.assertEqual(get_response.status_code, 405)
        ccs_free.refresh_from_db()
        self.assertEqual(ccs_free.seller, self.seller)

        post_response = self.client.post(exec_url)
        self.assertRedirects(post_response, reverse("release_seller_contacts_by_campaign", args=[self.seller.id]))

        self.seller.refresh_from_db()
        ccs_free.refresh_from_db()
        ccs_agenda.refresh_from_db()
        ccs_other.refresh_from_db()
        agenda.refresh_from_db()
        self.assertTrue(self.seller.internal)
        self.assertIsNone(ccs_free.seller)
        self.assertEqual(ccs_agenda.seller, self.seller)
        self.assertEqual(ccs_other.seller, self.seller)
        self.assertEqual(agenda.seller, self.seller)


class SellerAdminOffboardingTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.superuser = User.objects.create_superuser(username="seller-admin", password="x")

    def setUp(self):
        self.client.force_login(self.superuser)

    def test_internal_is_readonly_when_true_and_editable_on_add_or_inactive(self):
        active_seller = Seller.objects.create(name="Active Seller", internal=True)
        inactive_seller = Seller.objects.create(name="Inactive Seller", internal=False)

        add_response = self.client.get(reverse("admin:support_seller_add"))
        self.assertContains(add_response, 'name="internal"')

        inactive_response = self.client.get(reverse("admin:support_seller_change", args=[inactive_seller.id]))
        self.assertContains(inactive_response, 'name="internal"')

        active_url = reverse("admin:support_seller_change", args=[active_seller.id])
        active_response = self.client.get(active_url)
        self.assertNotContains(active_response, 'name="internal"')
        self.assertContains(active_response, reverse("release_seller_contacts", args=[active_seller.id]))

        # Even if someone posts internal="" directly, the readonly field ignores it.
        self.client.post(active_url, {"name": "Active Seller", "internal": ""})
        active_seller.refresh_from_db()
        self.assertTrue(active_seller.internal)
