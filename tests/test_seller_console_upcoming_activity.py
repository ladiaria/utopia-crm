from datetime import datetime, timedelta

from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.backends.db import SessionStore
from django.test import RequestFactory, TestCase, override_settings
from django.utils.translation import override

from support.views.seller_console import seller_console_list_campaigns
from tests.factories import ActivityFactory, CampaignFactory, SellerFactory


@override_settings(SPECIAL_ROUTES_FOR_SELLERS_LIST=[])  # their routes belong to each installation
class TestSellerConsoleUpcomingActivity(TestCase):
    """
    The seller console shows the next scheduled call, not the oldest pending one (CRM-129).

    The view is called directly: a customization package can override its URL.
    """

    @classmethod
    def setUpTestData(cls):
        cls.seller = SellerFactory(user__groups=["Sellers"])
        cls.campaign = CampaignFactory(name="Campaign with calls")

    def activity(self, days, **kwargs):
        kwargs = {"seller": self.seller, "campaign": self.campaign, "status": "P", "activity_type": "C", **kwargs}
        return ActivityFactory(datetime=datetime.now() + timedelta(days=days), **kwargs)

    def console(self):
        request = RequestFactory().get("/")
        request.user = self.seller.user
        request.session = SessionStore()
        request._messages = FallbackStorage(request)
        with override("en"):
            return seller_console_list_campaigns(request).content.decode()

    def test_the_next_one_is_shown_and_not_an_overdue_one(self):
        self.activity(days=-10)
        self.activity(days=5)
        upcoming = self.activity(days=2)
        self.assertEqual(self.seller.upcoming_activity(), upcoming)
        self.assertIn("Next upcoming activity", self.console())

    def test_completed_ones_and_other_sellers_are_left_out(self):
        self.activity(days=1, status="C")
        self.activity(days=1, seller=SellerFactory())
        self.assertIsNone(self.seller.upcoming_activity())

    def test_with_only_overdue_ones_it_says_there_are_none_upcoming(self):
        self.activity(days=-10)
        content = self.console()
        self.assertIn("There are no upcoming activities", content)
        self.assertNotIn("Next upcoming activity", content)
        self.assertIn(self.campaign.name, content)  # the overdue one is still in «Activities to do»
        self.assertNotIn("Delayed", content)

    def test_an_activity_without_campaign_does_not_show_none(self):
        self.activity(days=2, campaign=None)
        content = self.console()
        self.assertIn("Next upcoming activity", content)
        self.assertNotIn("Campaign: None", content)
