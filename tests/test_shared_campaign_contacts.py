from datetime import date

from django.contrib.admin.models import CHANGE, DELETION, LogEntry
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from core.choices import CAMPAIGN_STATUS
from core.models import Activity, ContactCampaignStatus
from support.services.campaign_statuses import shared_campaign_statuses
from tests.factories import ActivityFactory, CampaignFactory, ContactFactory, SellerFactory, UserFactory


class SharedCampaignContactsTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = UserFactory(groups=["Managers"])
        cls.seller = SellerFactory(internal=True)
        cls.first = CampaignFactory(name="Primera", active=True, priority=3)
        cls.second = CampaignFactory(name="Segunda", active=True, priority=3)
        cls.inactive = CampaignFactory(name="Inactiva", active=False, priority=3)
        cls.contact = ContactFactory()
        cls.url = reverse("shared_campaign_contacts")

    def setUp(self):
        self.client.force_login(self.manager)

    def add(self, campaign, contact=None, status=CAMPAIGN_STATUS.NOT_YET_CONTACTED, **kwargs):
        return ContactCampaignStatus.objects.create(
            contact=contact or self.contact, campaign=campaign, status=status, **kwargs
        )

    def keep(self, campaign, contact=None, shown=None):
        contact = contact or self.contact
        shown = shown or [self.first, self.second]
        data = {f"keep-{contact.pk}": campaign.pk, f"shown-{contact.pk}": "-".join(str(c.pk) for c in shown)}
        return self.client.post(self.url, data, follow=True)


class ListTestCase(SharedCampaignContactsTestCase):
    def test_only_managers_and_admins_can_open_it(self):
        for groups, status_code in ((["Managers"], 200), (["Admins"], 200), (["Support", "Sellers"], 403)):
            with self.subTest(groups=groups):
                self.client.force_login(UserFactory(groups=groups))
                self.assertEqual(self.client.get(self.url).status_code, status_code)

    def test_lists_contacts_open_in_two_active_campaigns_only(self):
        self.add(self.first)
        self.add(self.second, status=CAMPAIGN_STATUS.CALLED_COULD_NOT_CONTACT, campaign_resolution="NF")
        closed = ContactFactory()
        self.add(self.first, closed)
        self.add(self.second, closed, status=CAMPAIGN_STATUS.ENDED_WITH_CONTACT, campaign_resolution="NI")
        in_inactive = ContactFactory()
        self.add(self.first, in_inactive)
        self.add(self.inactive, in_inactive)

        context = self.client.get(self.url).context
        self.assertEqual([item["contact"] for item in context["contacts"]], [self.contact])
        self.assertEqual([ccs.campaign for ccs in context["contacts"][0]["statuses"]], [self.first, self.second])

    def test_filters_by_campaigns(self):
        third = CampaignFactory(name="Tercera", active=True, priority=3)
        other = ContactFactory()
        self.add(self.first)
        self.add(self.second)
        self.add(self.first, other)
        self.add(third, other)

        def listed(*campaigns):
            response = self.client.get(self.url, {"campaigns": "-".join(str(c.pk) for c in campaigns)})
            return {item["contact"] for item in response.context["contacts"]}

        self.assertEqual(listed(), {self.contact, other})
        self.assertEqual(listed(self.first), {self.contact, other})
        self.assertEqual(listed(self.first, third), {other})
        self.assertEqual(listed(self.second, third), set())

    def test_number_of_queries_does_not_grow_with_the_contacts(self):
        def add_contacts(amount):
            for contact in ContactFactory.create_batch(amount):
                self.add(self.first, contact, seller=self.seller)
                self.add(self.second, contact)
                ActivityFactory(contact=contact, campaign=self.first, seller=self.seller, activity_type="C")

        add_contacts(1)
        with CaptureQueriesContext(connection) as few:
            self.client.get(self.url)
        add_contacts(15)
        with self.assertNumQueries(len(few)):
            self.client.get(self.url)


class DecideTestCase(SharedCampaignContactsTestCase):
    def test_a_contact_nobody_called_is_removed_from_the_other_campaign(self):
        kept = self.add(self.first, seller=self.seller)
        left = self.add(self.second)

        self.keep(self.first)

        self.assertFalse(ContactCampaignStatus.objects.filter(pk=left.pk).exists())
        kept.refresh_from_db()
        self.assertEqual((kept.status, kept.seller), (CAMPAIGN_STATUS.NOT_YET_CONTACTED, self.seller))
        self.assertFalse(shared_campaign_statuses().exists())
        log = LogEntry.objects.get(object_id=str(left.pk))
        self.assertEqual((log.user, log.action_flag), (self.manager, DELETION))

    def test_a_contact_already_called_is_closed_in_the_other_campaign(self):
        self.add(self.first)
        unanswered = self.add(self.second, status=CAMPAIGN_STATUS.CALLED_COULD_NOT_CONTACT, campaign_resolution="NF")
        third = CampaignFactory(name="Tercera", active=True, priority=3)
        answered = self.add(third, status=CAMPAIGN_STATUS.CONTACTED, campaign_resolution="SC")

        self.keep(self.first, shown=[self.first, self.second, third])

        unanswered.refresh_from_db()
        answered.refresh_from_db()
        self.assertEqual(
            (unanswered.status, unanswered.campaign_resolution), (CAMPAIGN_STATUS.ENDED_WITHOUT_CONTACT, "CW")
        )
        self.assertEqual((answered.status, answered.campaign_resolution), (CAMPAIGN_STATUS.ENDED_WITH_CONTACT, "CW"))
        self.assertEqual(LogEntry.objects.filter(action_flag=CHANGE).count(), 2)

    def test_deletes_only_the_pending_activities_of_the_other_campaign(self):
        self.add(self.first)
        self.add(self.second)
        kept = ActivityFactory(contact=self.contact, campaign=self.first, activity_type="C", status="P")
        done = ActivityFactory(contact=self.contact, campaign=self.second, activity_type="C", status="C")
        ActivityFactory(contact=self.contact, campaign=self.second, activity_type="C", status="P")

        self.keep(self.first)

        self.assertEqual(set(Activity.objects.filter(contact=self.contact)), {kept, done})

    def test_a_contact_closed_meanwhile_in_the_chosen_campaign_is_skipped(self):
        self.add(self.first, status=CAMPAIGN_STATUS.ENDED_WITH_CONTACT, campaign_resolution="S2")
        left = self.add(self.second)

        self.keep(self.first)

        self.assertTrue(ContactCampaignStatus.objects.filter(pk=left.pk).exists())

    def test_a_sale_made_meanwhile_in_the_other_campaign_is_not_touched(self):
        self.add(self.first)
        sale = self.add(self.second, status=CAMPAIGN_STATUS.ENDED_WITH_CONTACT, campaign_resolution="S2")

        self.keep(self.first)

        sale.refresh_from_db()
        self.assertEqual(sale.campaign_resolution, "S2")

    def test_a_campaign_that_was_not_shown_is_not_touched(self):
        third = CampaignFactory(name="Tercera", active=True, priority=3)
        self.add(self.first)
        self.add(self.second)
        entered_later = self.add(third)

        self.keep(self.first)

        self.assertTrue(ContactCampaignStatus.objects.filter(pk=entered_later.pk).exists())

    def test_contacts_without_a_choice_stay_as_they_are(self):
        self.add(self.first)
        self.add(self.second)

        self.client.post(self.url, {f"shown-{self.contact.pk}": f"{self.first.pk}-{self.second.pk}"})

        self.assertEqual(self.contact.contactcampaignstatus_set.count(), 2)

    def test_support_cannot_decide(self):
        self.add(self.first)
        self.add(self.second)
        self.client.force_login(UserFactory(groups=["Support"]))

        self.assertEqual(self.keep(self.first).status_code, 403)
        self.assertEqual(self.contact.contactcampaignstatus_set.count(), 2)


class AssignSellersNoticeTestCase(SharedCampaignContactsTestCase):
    """The contacts open in another active campaign are left out of the distribution unless asked for."""

    def setUp(self):
        super().setUp()
        self.shared = self.add(self.first)
        self.add(self.second)
        self.alone = self.add(self.first, ContactFactory())
        self.assign_url = reverse("assign_sellers", args=[self.first.pk])

    def assign(self, amount, **data):
        self.client.post(self.assign_url, {f"seller-{self.seller.pk}": amount, **data})
        return set(self.first.contactcampaignstatus_set.filter(seller=self.seller))

    def test_shows_who_is_in_another_campaign(self):
        context = self.client.get(self.assign_url).context

        self.assertEqual((context["campaign"].count, context["shared_count"]), (1, 1))
        self.assertEqual(context["shared_contacts"][0]["contact"], self.contact)
        self.assertEqual(context["shared_contacts"][0]["statuses"][0].campaign, self.second)

    def test_left_out_by_default(self):
        self.assertEqual(self.assign(1), {self.alone})
        self.assertEqual(self.assign(1), {self.alone})

    def test_assigned_when_asked_for(self):
        self.assertEqual(self.assign(2), set())
        self.assertEqual(self.assign(2, include_shared="on"), {self.shared, self.alone})

    def test_closed_contacts_are_not_distributed(self):
        self.add(self.first, ContactFactory(), status=CAMPAIGN_STATUS.ENDED_WITHOUT_CONTACT, campaign_resolution="CW")

        self.assertEqual(self.client.get(self.assign_url).context["regular_count"], 2)


class AssignSellersDistributionTestCase(SharedCampaignContactsTestCase):
    def setUp(self):
        super().setUp()
        self.other_seller = SellerFactory(internal=True)
        self.assign_url = reverse("assign_sellers", args=[self.first.pk])

    def assign(self, amount, other_amount, shift=""):
        data = {f"seller-{self.seller.pk}": amount, f"seller-{self.other_seller.pk}": other_amount}
        return self.client.post(f"{self.assign_url}{shift}", data)

    def test_hands_out_one_by_one_in_order(self):
        added = [self.add(self.first, ContactFactory()) for _ in range(5)]
        ContactCampaignStatus.objects.update(last_action_date=date(2026, 1, 1))

        self.assign(1, 3)

        for ccs in added:
            ccs.refresh_from_db()
        self.assertEqual(
            [ccs.seller for ccs in added],
            [self.seller, self.other_seller, self.other_seller, self.other_seller, None],
        )
        for ccs in added[:4]:
            self.assertEqual((ccs.date_assigned, ccs.last_action_date), (date.today(), date.today()))
        self.assertEqual((added[4].date_assigned, added[4].last_action_date), (None, date(2026, 1, 1)))

        sellers = self.client.get(self.assign_url).context["seller_list"]
        self.assertEqual({s.pk: s.contacts for s in sellers}, {self.seller.pk: 1, self.other_seller.pk: 3})

    def test_only_a_shift_change_goes_back_to_not_yet_contacted(self):
        morning = self.add(self.first, ContactFactory(), status=CAMPAIGN_STATUS.SWITCH_TO_MORNING)
        called = self.add(self.first, ContactFactory(), status=CAMPAIGN_STATUS.CALLED_COULD_NOT_CONTACT)

        self.assign(1, 0, shift="?shift=mo")
        self.assign(1, 0)

        morning.refresh_from_db()
        called.refresh_from_db()
        self.assertEqual((morning.seller, morning.status), (self.seller, CAMPAIGN_STATUS.NOT_YET_CONTACTED))
        self.assertEqual((called.seller, called.status), (self.seller, CAMPAIGN_STATUS.CALLED_COULD_NOT_CONTACT))

    def test_queries_do_not_grow_with_the_contacts(self):
        queries = []
        for amount in (1, 10):
            for _ in range(amount * 2):
                self.add(self.first, ContactFactory())
            with CaptureQueriesContext(connection) as captured:
                self.assign(amount, amount)
            queries.append(len(captured))
        self.assertEqual(queries[0], queries[1])


class SamePriorityConsoleTestCase(SharedCampaignContactsTestCase):
    def test_campaigns_with_the_same_priority_do_not_hide_the_contact(self):
        in_first = self.add(self.first, seller=self.seller)
        in_second = self.add(self.second, seller=self.seller)

        self.assertEqual(list(self.first.get_not_contacted(self.seller.pk)), [in_first])
        self.assertEqual(list(self.second.get_not_contacted(self.seller.pk)), [in_second])

    def test_a_higher_priority_campaign_reserves_the_contact(self):
        urgent = CampaignFactory(active=True, priority=1)
        self.add(urgent)
        self.add(self.first, seller=self.seller)

        self.assertFalse(self.first.get_not_contacted(self.seller.pk).exists())
