from django.contrib.auth.models import Group, User
from django.contrib.messages import INFO, get_messages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.choices import CAMPAIGN_STATUS
from core.models import Activity, ContactCampaignStatus
from tests.factories import CampaignFactory, ContactFactory


class BulkDeleteCampaignStatusScopeTestCase(TestCase):
    """
    The bulk delete shows a summary first and deletes only on confirmation. By default it skips the contacts already
    worked in the campaign; the successful ones are deleted only when asked for explicitly.
    """

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="admin", is_staff=True)
        cls.user.groups.add(Group.objects.get_or_create(name="Admins")[0])
        cls.campaign = CampaignFactory()
        cls.not_worked = ContactFactory(name="Sin trabajar")
        cls.worked = ContactFactory(name="Trabajado")
        cls.successful = ContactFactory(name="Exitoso")
        cls.outside = ContactFactory(name="Fuera de la campaña")

    def setUp(self):
        self.client.force_login(self.user)
        self.statuses = {
            self.not_worked: ContactCampaignStatus.objects.create(
                contact=self.not_worked, campaign=self.campaign, status=CAMPAIGN_STATUS.NOT_YET_CONTACTED
            ),
            self.worked: ContactCampaignStatus.objects.create(
                contact=self.worked, campaign=self.campaign, status=CAMPAIGN_STATUS.CONTACTED, campaign_resolution="NI"
            ),
            self.successful: ContactCampaignStatus.objects.create(
                contact=self.successful,
                campaign=self.campaign,
                status=CAMPAIGN_STATUS.ENDED_WITH_CONTACT,
                campaign_resolution="S2",
            ),
        }
        self.activities = {
            contact: Activity.objects.create(
                contact=contact, campaign=self.campaign, activity_type="C", status="P", datetime=timezone.now()
            )
            for contact in self.statuses
        }

    def csv(self):
        contacts = [self.not_worked, self.worked, self.successful, self.outside]
        content = "contact_id\n" + "".join(f"{contact.id}\n" for contact in contacts)
        return SimpleUploadedFile("planilla.csv", content.encode(), content_type="text/csv")

    def preview(self, scope):
        url = reverse("bulk_delete_campaign_status")
        return self.client.post(url, {"csv_file": self.csv(), "campaign": self.campaign.id, "scope": scope})

    def delete(self, scope):
        preview = self.preview(scope)
        data = {**preview.context["confirm_form"].initial, "confirm": "1"}
        return self.client.post(reverse("bulk_delete_campaign_status"), data, follow=True)

    def remaining(self):
        return {
            contact
            for contact, status in self.statuses.items()
            if ContactCampaignStatus.objects.filter(pk=status.pk).exists()
        }

    def remaining_activities(self):
        return {
            contact for contact, activity in self.activities.items() if Activity.objects.filter(pk=activity.pk).exists()
        }

    def test_preview_deletes_nothing_and_summarizes(self):
        response = self.preview("not_worked")

        self.assertEqual(self.remaining(), set(self.statuses))
        self.assertEqual(self.remaining_activities(), set(self.statuses))
        context = response.context
        self.assertEqual([group["count"] for group in context["groups"]], [1, 1, 1])
        self.assertEqual([group["deleted"] for group in context["groups"]], [True, False, False])
        self.assertEqual(context["total"], 4)
        self.assertEqual(context["not_in_campaign"], 1)
        self.assertEqual(context["to_delete"], 1)
        self.assertEqual(context["skipped"], 2)
        self.assertEqual(context["activities_to_delete"], 1)

    def test_default_scope_is_not_worked(self):
        form = self.client.get(reverse("bulk_delete_campaign_status")).context["form"]

        self.assertEqual(form["scope"].value(), "not_worked")

    def test_not_worked_skips_worked_and_successful_and_their_activities(self):
        response = self.delete("not_worked")

        self.assertEqual(self.remaining(), {self.worked, self.successful})
        self.assertEqual(self.remaining_activities(), {self.worked, self.successful})
        skipped_messages = [str(m) for m in get_messages(response.wsgi_request) if m.level == INFO]
        self.assertEqual(len(skipped_messages), 1)
        self.assertTrue(skipped_messages[0].startswith("2 "))

    def test_not_successful_keeps_only_the_successful(self):
        self.delete("not_successful")

        self.assertEqual(self.remaining(), {self.successful})
        self.assertEqual(self.remaining_activities(), {self.successful})

    def test_all_deletes_everything(self):
        self.delete("all")

        self.assertEqual(self.remaining(), set())
        self.assertEqual(self.remaining_activities(), set())

    def test_a_contact_worked_after_the_preview_is_skipped(self):
        preview = self.preview("not_worked")
        ContactCampaignStatus.objects.filter(pk=self.statuses[self.not_worked].pk).update(
            status=CAMPAIGN_STATUS.CALLED_COULD_NOT_CONTACT
        )

        data = {**preview.context["confirm_form"].initial, "confirm": "1"}
        self.client.post(reverse("bulk_delete_campaign_status"), data)

        self.assertEqual(self.remaining(), set(self.statuses))

    def test_tampered_confirmation_deletes_nothing(self):
        data = {"campaign": self.campaign.id, "scope": "all", "contact_ids": "1,dos", "confirm": "1"}
        self.client.post(reverse("bulk_delete_campaign_status"), data)

        self.assertEqual(self.remaining(), set(self.statuses))
