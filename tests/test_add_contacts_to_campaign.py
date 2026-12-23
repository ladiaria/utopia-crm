from datetime import date, timedelta

from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from core.models import Contact, ContactCampaignStatus
from support.services.campaign_contacts import add_contacts_to_campaign
from tests.factories import CampaignFactory, ContactFactory, InvoiceFactory, UserFactory


class AddContactsToCampaignTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = UserFactory(groups=["Managers"])
        cls.campaign = CampaignFactory(name="Verano", active=True)
        cls.other = CampaignFactory(name="Otra", active=True)
        cls.inactive = CampaignFactory(name="Vieja", active=False)
        cls.ana, cls.beto, cls.caro = ContactFactory.create_batch(3)

    def setUp(self):
        self.client.force_login(self.manager)

    def in_campaign(self):
        """The contacts of the campaign, in the order they are handed to sellers."""
        return [ccs.contact for ccs in ContactCampaignStatus.objects.filter(campaign=self.campaign)]

    def tagged(self, tag="verano"):
        return set(Contact.objects.filter(tags__name=tag))

    def make_debtor(self, contact, **kwargs):
        InvoiceFactory(contact=contact, expiration_date=date.today() - timedelta(days=5), **kwargs)


class CsvTestCase(AddContactsToCampaignTestCase):
    url = "add_contacts_to_campaign"

    def upload(self, content, tag="Verano", **data):
        file = SimpleUploadedFile("lista.csv", content.encode("utf-8-sig"), content_type="text/csv")
        return self.client.post(reverse(self.url), {"csv_file": file, "campaign": self.campaign.pk, "tag": tag, **data})

    def test_adds_in_the_order_of_the_file_and_tags(self):
        response = self.upload(f"id;nombre\n{self.beto.pk};Beto\n{self.ana.pk};Ana\n\n{self.beto.pk};Beto\n")

        self.assertRedirects(response, reverse(self.url))
        self.assertEqual(self.in_campaign(), [self.beto, self.ana])
        self.assertEqual(self.tagged(), {self.ana, self.beto})
        ccs = ContactCampaignStatus.objects.get(campaign=self.campaign, contact=self.ana)
        self.assertEqual((ccs.status, ccs.seller, ccs.date_created), (1, None, date.today()))

    def test_only_the_ones_in_the_campaign_are_tagged(self):
        ContactCampaignStatus.objects.create(contact=self.ana, campaign=self.campaign, status=3)
        ContactCampaignStatus.objects.create(contact=self.beto, campaign=self.other)
        self.make_debtor(self.caro)

        self.upload(
            f"{self.ana.pk}\n{self.beto.pk}\n{self.caro.pk}\n", ignore_in_active_campaign="on", ignore_debtors="on"
        )

        self.assertEqual(self.in_campaign(), [self.ana])
        self.assertEqual(ContactCampaignStatus.objects.get(contact=self.ana).status, 3)
        self.assertEqual(self.tagged(), {self.ana})

    def test_a_contact_that_already_had_the_tag(self):
        self.ana.tags.add("verano")
        self.upload(f"{self.ana.pk}\n")

        self.assertEqual(self.ana.tags.count(), 1)

    def test_tells_what_was_not_added(self):
        response = self.upload(f"{self.ana.pk}\nhola\n99999999\n99999999999999\n")

        shown = [str(message) for message in get_messages(response.wsgi_request)]
        self.assertEqual(len(shown), 3)
        self.assertIn("99999999)", shown[1])
        self.assertIn("2", shown[2])

    def test_nothing_is_done_without_a_valid_tag_file_or_campaign(self):
        for content, data in (
            (f"{self.ana.pk}\n", {"tag": " "}),
            (f"{self.ana.pk}\n", {"tag": "uno,dos"}),
            (f"{self.ana.pk}\n", {"campaign": self.inactive.pk}),
            ("nombre\nAna\n", {}),
        ):
            with self.subTest(content=content, data=data):
                self.assertEqual(self.upload(content, **data).status_code, 200)
                self.assertEqual(self.in_campaign(), [])
                self.assertFalse(self.ana.tags.exists())

    def test_only_managers_and_admins(self):
        for groups, status_code in ((["Managers"], 200), (["Admins"], 200), (["Support", "Sellers"], 403)):
            with self.subTest(groups=groups):
                self.client.force_login(UserFactory(groups=groups))
                self.assertEqual(self.client.get(reverse(self.url)).status_code, status_code)


class ByTagTestCase(AddContactsToCampaignTestCase):
    def assign(self, tags, **data):
        return self.client.post(reverse("assign_campaigns"), {"tags": tags, "campaign": self.campaign.pk, **data})

    def test_a_contact_with_two_of_the_tags_counts_once(self):
        self.ana.tags.add("uno", "dos")
        self.beto.tags.add("dos")

        shown = [str(message) for message in get_messages(self.assign("uno, dos").wsgi_request)]

        self.assertEqual(set(self.in_campaign()), {self.ana, self.beto})
        self.assertEqual(len(shown), 1)
        self.assertIn("2", shown[0])

    def test_unknown_or_empty_tag(self):
        self.ana.tags.add("uno")
        for tags in ("uno,noexiste", "", " , "):
            with self.subTest(tags=tags):
                self.assertRedirects(self.assign(tags), reverse("assign_campaigns"))
                self.assertEqual(self.in_campaign(), [])


class ServiceTestCase(AddContactsToCampaignTestCase):
    def test_debtors_are_the_same_as_in_the_contact(self):
        self.make_debtor(self.ana)
        self.make_debtor(self.beto, paid=True)

        result = add_contacts_to_campaign([self.ana.pk, self.beto.pk, self.caro.pk], self.campaign, ignore_debtors=True)

        self.assertEqual(result.debtors, [c.pk for c in (self.ana, self.beto, self.caro) if c.is_debtor()])
        self.assertEqual(result.debtors, [self.ana.pk])

    def test_an_inactive_campaign_does_not_leave_the_contact_out(self):
        ContactCampaignStatus.objects.create(contact=self.ana, campaign=self.inactive)

        result = add_contacts_to_campaign([self.ana.pk], self.campaign, ignore_in_active_campaign=True)

        self.assertEqual(result.added, [self.ana.pk])

    def test_queries_do_not_grow_with_the_contacts(self):
        queries = []
        for amount in (1, 20):
            ids = [contact.pk for contact in ContactFactory.create_batch(amount)]
            with CaptureQueriesContext(connection) as captured:
                add_contacts_to_campaign(ids, self.campaign, "verano", True, True)
            queries.append(len(captured))
        # The first one also creates the tag
        self.assertLessEqual(queries[1], queries[0])
