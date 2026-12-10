from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.backends.db import SessionStore
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from support.views.seller_console import seller_console_list_campaigns
from tests.factories import SellerFactory, UserFactory


@override_settings(SPECIAL_ROUTES_FOR_SELLERS_LIST=[])  # their routes belong to each installation
class TestSellerConsoleOfAnotherSeller(TestCase):
    """
    Another seller's console (`seller_console_list_campaigns` with `seller_id`) is only for Managers (and Admins or
    superusers). It used to check «neither staff nor Managers», and since the view already requires staff, any seller
    could open any other seller's console (it/utopia-crm-ladiaria#237).

    The view is called directly: a customization package can override its URL.
    """

    @classmethod
    def setUpTestData(cls):
        cls.seller = SellerFactory(user__groups=["Sellers"])
        cls.other = SellerFactory(user__groups=["Sellers"])

    def get(self, user, seller_id=None):
        request = RequestFactory().get("/")
        request.user = user
        request.session = SessionStore()
        request._messages = FallbackStorage(request)
        return seller_console_list_campaigns(request, seller_id=seller_id)

    def test_a_seller_cannot_open_another_sellers_console(self):
        response = self.get(self.seller.user, self.other.pk)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("home"))

    def test_a_seller_opens_their_own_console(self):
        response = self.get(self.seller.user)
        self.assertEqual(response.status_code, 200)

    def test_a_manager_opens_another_sellers_console(self):
        response = self.get(UserFactory(groups=["Managers"]), self.other.pk)
        self.assertEqual(response.status_code, 200)

    def test_an_admin_opens_another_sellers_console(self):
        response = self.get(UserFactory(groups=["Admins"]), self.other.pk)
        self.assertEqual(response.status_code, 200)
