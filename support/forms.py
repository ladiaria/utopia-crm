from datetime import date

from django.utils.translation import gettext_lazy as _, ngettext
from django import forms
from django.conf import settings
from django.db.models import Q
from django.forms import ValidationError
from django.contrib.auth.models import User
from django.utils.module_loading import import_string
from django.utils.safestring import mark_safe
from django.utils import timezone

from phonenumber_field.formfields import PhoneNumberField
from phonenumber_field.widgets import RegionalPhoneNumberWidget

from core.models import (
    Contact,
    ContactCampaignStatus,
    Product,
    Subscription,
    Address,
    Campaign,
    SubscriptionProduct,
    Activity,
    State,
    IdDocumentType,
    regex_alphanumeric_msg,
)
from core.forms import EmailValidationForm
from core.choices import ADDRESS_TYPE_CHOICES, get_activity_types
from core.signals import alphanumeric
from core.utils import logistics_is_installed, read_uploaded_csv_rows

from .models import Seller, Issue, IssueStatus, IssueSubcategory, SalesRecord
from .choices import BULK_DELETE_CAMPAIGN_STATUS_SCOPE, get_issue_categories


def get_blocking_not_delivered_issue(contact, category):
    """
    Returns the open "not delivered" service issue that forbids creating a logistics issue for this contact, or None.
    Only applies when settings.ISSUE_BLOCK_LOGISTICS_IF_NOT_DELIVERED_OPEN is enabled. A customization package can leave
    some issues out with settings.ISSUE_NOT_DELIVERED_BLOCK_FILTER.
    """
    if not (getattr(settings, "ISSUE_BLOCK_LOGISTICS_IF_NOT_DELIVERED_OPEN", False) and contact and category == "L"):
        return None
    issues = contact.issue_set.filter(
        category="S", sub_category__slug=settings.ISSUE_SUBCATEGORY_NOT_DELIVERED
    ).exclude(status__is_terminal=True)
    filter_path = getattr(settings, "ISSUE_NOT_DELIVERED_BLOCK_FILTER", None)
    if filter_path:
        issues = import_string(filter_path)(issues)
    return issues.order_by("-id").first()


def issue_allows_distributor(category, sub_category):
    """
    Whether an issue of this category and subcategory can record a distributor and role.
    Applies to all Logistics issues and to Service subcategories listed in settings.ISSUE_DISTRIBUTOR_SUBCATEGORIES.
    """
    if not logistics_is_installed():
        return False
    if category == "L":
        return True
    if category == "S" and sub_category is not None:
        return sub_category.slug in getattr(settings, "ISSUE_DISTRIBUTOR_SUBCATEGORIES", [])
    return False


def _configure_distributor_field(field, current_distributor_id=None):
    if not logistics_is_installed():
        field.queryset = field.queryset.none()
        return
    from logistics.models import Distributor

    qs = Distributor.objects.filter(active=True)
    if current_distributor_id:
        qs = Distributor.objects.filter(Q(active=True) | Q(pk=current_distributor_id))
    field.queryset = qs.order_by("name")


def _clean_distributor_fields(cleaned_data, category, sub_category):
    if not issue_allows_distributor(category, sub_category):
        cleaned_data["distributor"] = None
        cleaned_data["distributor_role"] = ""
    elif not cleaned_data.get("distributor"):
        cleaned_data["distributor_role"] = ""


class SellerForm(forms.ModelForm):
    class Meta:
        model = Seller
        fields = '__all__'

    def clean_user(self):
        user = self.cleaned_data.get("user")

        if user and self.instance:
            s = Seller.objects.filter(user=user).exclude(pk=self.instance.pk)
            if s:
                seller = s[0]
                msg = _("This user is already set in seller {}".format(seller))
                raise forms.ValidationError(msg)

        return user


class NewPauseScheduledTaskForm(forms.Form):
    subscription = forms.ModelChoiceField(
        Subscription.objects.all(), label=_("Subscription"), widget=forms.Select(attrs={"class": "form-control"})
    )
    date_1 = forms.DateField(
        label=_("Stops receiving on"),
        widget=forms.DateTimeInput(attrs={"class": "datepicker form-control float-right", "autocomplete": "off"}),
    )
    date_2 = forms.DateField(
        label=_("Receives again on"),
        widget=forms.DateTimeInput(attrs={"class": "datepicker form-control float-right", "autocomplete": "off"}),
    )
    activity_type = forms.ChoiceField(
        label=_("Activity type"),
        widget=forms.Select(attrs={"class": "form-control"}),
        choices=get_activity_types(),
    )

    def clean(self):
        date_1 = self.cleaned_data.get("date_1")
        date_2 = self.cleaned_data.get("date_2")

        if date_1 and date_2 and not date_2 > date_1:
            raise forms.ValidationError(_("The pause must end after it starts."))


class PartialPauseTaskForm(forms.Form):
    date_1 = forms.DateField(
        widget=forms.DateTimeInput(attrs={"class": "datepicker form-control float-right", "autocomplete": "off"}),
        label=_("Stops receiving on"),
    )
    date_2 = forms.DateField(
        widget=forms.DateTimeInput(attrs={"class": "datepicker form-control float-right", "autocomplete": "off"}),
        label=_("Receives again on"),
    )
    activity_type = forms.ChoiceField(
        label=_("Activity type"),
        widget=forms.Select(attrs={"class": "form-control"}),
        choices=get_activity_types(),
    )

    def clean(self):
        date_1 = self.cleaned_data.get("date_1")
        date_2 = self.cleaned_data.get("date_2")

        if date_1 and date_2 and not date_2 > date_1:
            raise forms.ValidationError(_("The pause must end after it starts."))


class NewAddressChangeScheduledTaskForm(forms.Form):
    date_1 = forms.DateField(
        label=_("Date"),
        widget=forms.DateTimeInput(attrs={"class": "datepicker form-control float-right", "autocomplete": "off"}),
    )
    contact_address = forms.ModelChoiceField(
        Address.objects.all(),
        label=_("Existing address"),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    new_address = forms.BooleanField(
        label=_("New address"), required=False, widget=forms.CheckboxInput(attrs={"class": "form-check-input"})
    )
    new_address_1 = forms.CharField(
        label=_("Address 1"), required=False, widget=forms.TextInput(attrs={"class": "form-control"})
    )
    new_address_2 = forms.CharField(
        label=_("Address 2"), required=False, widget=forms.TextInput(attrs={"class": "form-control"})
    )
    new_address_city = forms.CharField(
        label=_("City"), required=False, widget=forms.TextInput(attrs={"class": "form-control"})
    )
    new_address_state = forms.ModelChoiceField(
        queryset=State.objects.all(),
        label=_("State"),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    new_address_notes = forms.CharField(
        label=_("Notes"), required=False, widget=forms.TextInput(attrs={"class": "form-control"})
    )
    new_address_type = forms.ChoiceField(
        label=_("Address type"),
        required=False,
        choices=ADDRESS_TYPE_CHOICES,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    activity_type = forms.ChoiceField(
        label=_("Activity type"),
        widget=forms.Select(attrs={"class": "form-control"}),
        choices=get_activity_types(),
    )
    new_label_message = forms.CharField(
        label=_("Label message"),
        max_length=40,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    new_special_instructions = forms.CharField(
        label=_("Special instructions"), required=False, widget=forms.TextInput(attrs={"class": "form-control"})
    )

    def clean(self):
        new_address = self.cleaned_data.get("new_address")
        new_address_1 = self.cleaned_data.get("new_address_1")
        new_address_city = self.cleaned_data.get("new_address_city")
        new_address_state = self.cleaned_data.get("new_address_state")
        contact_address = self.cleaned_data.get("contact_address")

        if not (new_address or contact_address):
            raise forms.ValidationError(_("Please select an existing address or create a new one."))

        if new_address and not (new_address_1 and new_address_city and new_address_state):
            raise forms.ValidationError(
                _("Please complete the new address first line, city and state if new address is selected")
            )


class NewPromoForm(EmailValidationForm):
    name = forms.CharField(label=_("Name"), widget=forms.TextInput(attrs={"class": "form-control"}))
    last_name = forms.CharField(
        label=_("Last name"), widget=forms.TextInput(attrs={"class": "form-control"}), required=False
    )
    phone = PhoneNumberField(
        label=_("Phone"),
        empty_value="",
        required=False,
        widget=RegionalPhoneNumberWidget(attrs={"class": "form-control"}),
    )
    mobile = PhoneNumberField(
        label=_("Mobile"),
        empty_value="",
        required=False,
        widget=RegionalPhoneNumberWidget(attrs={"class": "form-control"}),
    )
    notes = forms.CharField(
        label=_("Notes"),
        empty_value=None,
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": "4"}),
    )
    email = forms.EmailField(
        label=_("Email"), empty_value=None, required=False, widget=forms.EmailInput(attrs={"class": "form-control"})
    )
    start_date = forms.DateField(
        label=_("Start date"),
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"class": "datepicker form-control", "autocomplete": "off"}),
    )
    end_date = forms.DateField(
        label=_("End date"),
        required=True,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"class": "datepicker form-control", "autocomplete": "off"}),
    )
    default_address = forms.ModelChoiceField(
        label=_("Default address"),
        queryset=Address.objects.all(),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    def __init__(self, *args, **kwargs):
        self.contact = kwargs.pop("contact", None)
        super().__init__(*args, **kwargs)

    def clean_email(self):
        """Validate that email is unique, excluding the current contact."""
        email = self.cleaned_data.get("email")

        if email:
            from core.models import Contact

            # Check if another contact already has this email
            existing_contact = (
                Contact.objects.filter(email=email).exclude(pk=self.contact.pk if self.contact else None).first()
            )
            if existing_contact:
                raise forms.ValidationError(
                    _("This email is already registered to another contact (ID: %(contact_id)s)."),
                    params={"contact_id": existing_contact.id},
                    code="duplicate_email",
                )

        return email

    def clean(self):
        self.email_extra_clean(super().clean())


class NewSubscriptionForm(EmailValidationForm, forms.ModelForm):

    def __init__(self, *args, **kwargs):
        contact = kwargs.pop("contact")
        super().__init__(*args, **kwargs)
        if contact:
            self.fields["billing_address"].queryset = Address.objects.filter(contact=contact)

    class Meta:
        model = Subscription
        fields = (
            "contact",
            "name",
            "last_name",
            "phone",
            "mobile",
            "notes",
            "email",
            "id_document_type",
            "id_document",
            "frequency",
            "payment_type",
            "start_date",
            "end_date",
            "billing_address",
            "billing_name",
            "billing_phone",
            "billing_email",
            "default_address",
            "send_bill_copy_by_email",
            "billing_id_doc",
            "rut",
        )
        widgets = {
            "contact": forms.HiddenInput(),
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "mobile": forms.TextInput(attrs={"class": "form-control"}),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": "4"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "id_document": forms.TextInput(attrs={"class": "form-control"}),
            "frequency": forms.Select(attrs={"class": "form-control"}),
            "payment_type": forms.Select(attrs={"class": "form-control"}),
            "start_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"class": "datepicker form-control", "autocomplete": "off"},
            ),
            "end_date": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"class": "datepicker form-control", "autocomplete": "off"},
            ),
            "billing_address": forms.Select(attrs={"class": "form-control"}),
            "billing_name": forms.TextInput(attrs={"class": "form-control"}),
            "billing_id_doc": forms.TextInput(attrs={"class": "form-control"}),
            "rut": forms.TextInput(attrs={"class": "form-control"}),
            "billing_phone": forms.TextInput(attrs={"class": "form-control"}),
            "billing_email": forms.TextInput(attrs={"class": "form-control"}),
            "default_address": forms.Select(attrs={"class": "form-control"}),
            "send_bill_copy_by_email": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

        labels = {
            "name": _("Name"),
            "last_name": _("Last name"),
            "phone": _("Phone"),
            "mobile": _("Mobile"),
            "notes": _("Notes"),
            "email": _("Email"),
            "id_document": _("ID Document"),
            "frequency": _("Frequency"),
            "payment_type": _("Payment type"),
            "start_date": _("Start date"),
            "end_date": _("End date"),
            "billing_address": _("Billing address"),
            "billing_name": _("Billing name"),
            "rut": _("Unique Taxpayer ID"),
            "billing_id_doc": _("Billing ID Document"),
            "billing_phone": _("Billing phone"),
            "billing_email": _("Billing email"),
            "default_address": _("Default address"),
            "send_bill_copy_by_email": _("Send bill copy by email"),
        }

    name = forms.CharField(widget=forms.TextInput(attrs={"class": "form-control"}), label="Nombre")
    last_name = forms.CharField(
        widget=forms.TextInput(attrs={"class": "form-control"}), label="Apellido", required=False
    )
    phone = PhoneNumberField(
        empty_value="", widget=RegionalPhoneNumberWidget(attrs={"class": "form-control"}), label="Teléfono"
    )
    mobile = PhoneNumberField(
        empty_value="",
        required=False,
        widget=RegionalPhoneNumberWidget(attrs={"class": "form-control"}),
        label="Celular",
    )
    notes = forms.CharField(
        empty_value=None,
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": "4"}),
        label="Observaciones",
    )
    register_activity = forms.CharField(
        empty_value=None,
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": "1"}),
        label="Registrar actividad",
    )
    email = forms.EmailField(
        empty_value=None,
        required=False,
        widget=forms.EmailInput(attrs={"class": "form-control"}),
        label="Correo electrónico",
    )
    id_document_type = forms.ModelChoiceField(
        required=False,
        queryset=IdDocumentType.objects.all(),
        widget=forms.Select(attrs={"class": "form-control"}),
        label="Tipo de documento",
    )
    id_document = forms.CharField(
        empty_value=None,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
        label="Documento de identidad",
    )
    default_address = forms.ModelChoiceField(
        Address.objects.all(),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
        label="Aplicar dirección a todos los productos. Podrás cambiarlas una por una luego.",
    )
    send_bill_copy_by_email = forms.BooleanField(
        label="Enviar factura por correo electrónico",
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )

    def clean_name(self):
        data = self.cleaned_data["name"].strip()
        if not alphanumeric.match(data):
            raise ValidationError(regex_alphanumeric_msg)
        return data

    def clean_email(self):
        email = self.cleaned_data.get("email")
        if email:
            email = email.lower()
        return email

    def clean(self):
        cleaned_data = super().clean()
        email = self.email_extra_clean(cleaned_data)
        if email:
            contact_id, id_document = cleaned_data.get("contact").id, cleaned_data.get("id_document")

            if Contact.objects.filter(email=email).exclude(id=contact_id).exists():
                c = Contact.objects.filter(email=email).exclude(id=contact_id).first()
                url = f'<a href="{c.get_absolute_url()}" target="_blank">Abrir en otra pestaña</a>'
                raise ValidationError(mark_safe(f"Este email ya existe en otro contacto (id: {c.id}). {url}"))

            if id_document and Contact.objects.filter(id_document=id_document).exclude(id=contact_id).exists():
                c = Contact.objects.filter(id_document=id_document).exclude(id=contact_id).first()
                url = f'<a href="{c.get_absolute_url()}" target="_blank">Abrir en otra pestaña</a>'
                raise ValidationError(
                    mark_safe(f"Este documento de identidad ya existe en otro contacto (id: {c.id}). {url}")
                )


class UserFullNameChoiceField(forms.ModelChoiceField):
    """ModelChoiceField that displays users as 'Full Name (username)'"""

    def label_from_instance(self, obj):
        full_name = obj.get_full_name()
        if full_name:
            return f"{full_name} ({obj.username})"
        return obj.username


class IssueStartForm(forms.ModelForm):
    """
    Used when you want to start an issue to track logistics, what used to be 'Claims
    """

    contact = forms.ModelChoiceField(
        label=_("Contact"),
        queryset=Contact.objects,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    date = forms.DateField(
        label=_("Date"),
        initial=date.today,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"class": "datepicker form-control", "autocomplete": "off"}),
    )

    widget = forms.Select(attrs={"class": "form-control"})
    product = forms.ModelChoiceField(
        label=_("Product"),
        queryset=Product.objects.filter(type__in=["S", "O"]),
        widget=forms.Select(attrs={"class": "form-control"}),
        required=False,
    )
    subscription_product = forms.ModelChoiceField(
        label=_("Subscription Product"),
        queryset=SubscriptionProduct.objects.all(),
        widget=forms.Select(attrs={"class": "form-control"}),
        required=False,
    )
    subscription = forms.ModelChoiceField(
        label=_("Subscription"),
        queryset=Subscription.objects.all(),
        widget=forms.Select(attrs={"class": "form-control"}),
        required=False,
    )
    sub_category = forms.ModelChoiceField(
        label=_("Sub Category (Required)"),
        queryset=IssueSubcategory.objects.all(),
        widget=forms.Select(attrs={"class": "form-control", "autocomplete": "off"}),
    )
    activity_type = forms.ChoiceField(
        label=_("Activity Type (Required)"),
        widget=forms.Select(attrs={"class": "form-control"}),
        choices=[('', _('Select an activity type'))] + list(get_activity_types()),
        required=True,
    )
    status = forms.ModelChoiceField(
        label=_("Status"),
        required=False,
        queryset=IssueStatus.objects.all(),
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    assigned_to = UserFullNameChoiceField(
        label=_("Assigned to"),
        required=False,
        queryset=User.objects.filter(is_staff=True).order_by('username'),
        widget=forms.Select(attrs={"class": "form-control", "autocomplete": "off"}),
    )
    contact_address = forms.ModelChoiceField(
        label=_("Address"),
        queryset=Address.objects.all(),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    new_address = forms.BooleanField(
        label=_("New address"), required=False, widget=forms.CheckboxInput(attrs={"class": "form-check-input"})
    )
    new_address_1 = forms.CharField(
        label=_("Address"), required=False, widget=forms.TextInput(attrs={"class": "form-control"})
    )
    new_address_2 = forms.CharField(
        label=_("Address 2"), required=False, widget=forms.TextInput(attrs={"class": "form-control"})
    )
    new_address_city = forms.CharField(
        label=_("City"), required=False, widget=forms.TextInput(attrs={"class": "form-control"})
    )
    new_address_state = forms.ModelChoiceField(
        label=_("State"),
        queryset=State.objects.all(),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    new_address_notes = forms.CharField(
        label=_("Notes"), required=False, widget=forms.TextInput(attrs={"class": "form-control"})
    )
    new_address_type = forms.ChoiceField(
        label=_("Address Type"),
        required=False,
        choices=ADDRESS_TYPE_CHOICES,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    resolution = forms.ModelChoiceField(
        required=False, queryset=None, widget=forms.Select(attrs={"class": "form-control"}), label=_("Resolution")
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Initialize resolution queryset as empty - will be filtered by JavaScript
        from .models import IssueResolution

        self.fields['resolution'].queryset = IssueResolution.objects.all()
        _configure_distributor_field(self.fields['distributor'])

    def clean(self):
        dict_categories = dict(get_issue_categories())
        category = self.cleaned_data.get("category")
        sub_category = self.cleaned_data.get("sub_category")
        if sub_category:
            if sub_category.category == "I" and category == "M":
                pass
            elif sub_category.category and sub_category.category != category:
                msg = _("{} is not a subcategory of {}").format(sub_category, dict_categories[category])
                self.add_error("sub_category", forms.ValidationError(msg))

        # The view saves the issue for the contact in its initial data, not for the hidden contact field: check that one
        contact = self.initial.get("contact") or self.cleaned_data.get("contact")
        blocking_issue = get_blocking_not_delivered_issue(contact, category)
        if blocking_issue:
            raise forms.ValidationError(
                _(
                    "This contact has an open 'not delivered' service issue (#{}): a logistics issue can't be "
                    "created until it is closed."
                ).format(blocking_issue.id)
            )

        _clean_distributor_fields(self.cleaned_data, category, sub_category)

        return self.cleaned_data

    class Meta:
        model = Issue
        widgets = {
            "notes": forms.Textarea(attrs={"class": "form-control"}),
            "subscription_product": forms.Select(attrs={"class": "form-control"}),
            "subscription": forms.Select(attrs={"class": "form-control"}),
            "category": forms.HiddenInput(attrs={"class": "form-control"}),
            "copies": forms.NumberInput(attrs={"class": "form-control"}),
            "envelope": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "distributor": forms.Select(attrs={"class": "form-control"}),
            "distributor_role": forms.Select(attrs={"class": "form-control"}),
        }
        fields = (
            "contact",
            "category",
            "date",
            "sub_category",
            "notes",
            "copies",
            "subscription_product",
            "product",
            "assigned_to",
            "subscription",
            "status",
            "envelope",
            "resolution",
            "distributor",
            "distributor_role",
        )


class IssueChangeForm(forms.ModelForm):
    """
    Used when you want to start an issue to track logistics, what used to be 'Claims'
    """

    sub_category = forms.ModelChoiceField(
        label=_("Subcategory"),
        required=False,
        queryset=IssueSubcategory.objects.all(),
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    contact = forms.ModelChoiceField(queryset=Contact.objects, widget=forms.TextInput)
    next_action_date = forms.DateField(
        label=_("Next action date"),
        required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"class": "form-control", "type": "date"}),
    )
    resolution = forms.ModelChoiceField(
        required=False, queryset=None, widget=forms.Select(attrs={"class": "form-control"}), label=_("Resolution")
    )
    assigned_to = UserFullNameChoiceField(
        label=_("Assigned to"),
        required=False,
        queryset=User.objects.filter(is_staff=True).order_by('username'),
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Initialize resolution queryset as empty - will be filtered by JavaScript
        from .models import IssueResolution

        self.fields['resolution'].queryset = IssueResolution.objects.all()
        self.fields['copies'].required = False
        current_distributor_id = self.instance.distributor_id if self.instance and self.instance.pk else None
        _configure_distributor_field(self.fields['distributor'], current_distributor_id=current_distributor_id)

    def clean(self):
        cleaned_data = super().clean()
        category = self.instance.category if self.instance else None
        _clean_distributor_fields(cleaned_data, category, cleaned_data.get("sub_category"))
        return cleaned_data

    class Meta:
        model = Issue
        widgets = {
            "contact": forms.Textarea(attrs={"class": "form-control"}),
            "progress": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "answer_1": forms.Select(attrs={"class": "form-control"}),
            "answer_2": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "status": forms.Select(attrs={"class": "form-control"}),
            "envelope": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "copies": forms.TextInput(attrs={"class": "form-control"}),
            "resolution": forms.Select(attrs={"class": "form-control"}),
            "distributor": forms.Select(attrs={"class": "form-control"}),
            "distributor_role": forms.Select(attrs={"class": "form-control"}),
        }
        fields = (
            "contact",
            "sub_category",
            "status",
            "progress",
            "answer_1",
            "answer_2",
            "next_action_date",
            "assigned_to",
            "envelope",
            "copies",
            "resolution",
            "distributor",
            "distributor_role",
        )


class InvoicingIssueChangeForm(forms.ModelForm):
    """
    Used when you want to start an issue to track logistics, what used to be 'Claims'
    """

    sub_category = forms.ModelChoiceField(
        label=_("Subcategory"),
        required=False,
        queryset=IssueSubcategory.objects.filter(category='I'),
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    contact = forms.ModelChoiceField(queryset=Contact.objects, widget=forms.TextInput)
    next_action_date = forms.DateField(
        label=_("Next action date"),
        required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"class": "form-control", "type": "date"}),
    )
    resolution = forms.ModelChoiceField(
        label=_("Resolution"),
        required=False,
        queryset=None,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    assigned_to = UserFullNameChoiceField(
        label=_("Assigned to"),
        required=False,
        queryset=User.objects.filter(is_staff=True).order_by('username'),
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Initialize resolution queryset as empty - will be filtered by JavaScript
        from .models import IssueResolution

        self.fields['resolution'].queryset = IssueResolution.objects.all()

    class Meta:
        model = Issue
        widgets = {
            "contact": forms.Textarea(attrs={"class": "form-control"}),
            "progress": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "answer_1": forms.Select(attrs={"class": "form-control"}),
            "answer_2": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "status": forms.Select(attrs={"class": "form-control"}),
            "envelope": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "resolution": forms.Select(attrs={"class": "form-control"}),
        }
        fields = (
            "contact",
            "sub_category",
            "status",
            "progress",
            "answer_1",
            "answer_2",
            "next_action_date",
            "assigned_to",
            "envelope",
            "resolution",
        )


SELECT_CONTACT_FOR_ISSUE_TYPE_CHOICES = (
    ("L", _("Logistics")),
    ("S04", _("Pause")),
    ("S05", _("Change address")),
)


class NewAddressForm(forms.Form):
    address_1 = forms.CharField(widget=forms.TextInput(attrs={"class": "form-control"}))
    address_2 = forms.CharField(required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    address_city = forms.CharField(required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    address_state = forms.ModelChoiceField(
        queryset=State.objects.all(), required=False, widget=forms.Select(attrs={"class": "form-control"})
    )
    address_notes = forms.CharField(required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    address_type = forms.ChoiceField(
        label=_("Address type"),
        required=False,
        choices=ADDRESS_TYPE_CHOICES,
        widget=forms.Select(attrs={"class": "form-control"}),
    )


class NewActivityForm(forms.ModelForm):
    class Meta:
        model = Activity
        fields = (
            "contact",
            "direction",
            "activity_type",
            "notes",
        )
        widgets = {
            "contact": forms.TextInput(attrs={"class": "form-control d-none"}),
            "direction": forms.Select(attrs={"class": "form-control"}),
            "activity_type": forms.Select(attrs={"class": "form-control"}),
            "notes": forms.TextInput(attrs={"class": "form-control"}),
        }


class CreateActivityForm(forms.ModelForm):
    datetime = forms.DateTimeField(
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        input_formats=['%Y-%m-%dT%H:%M'],
        label=_("Date and time"),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["datetime"].required = True
        self.fields["activity_type"].required = True
        self.fields["datetime"].initial = timezone.now().strftime("%Y-%m-%dT%H:%M")
        self.fields["status"].initial = "C"
        self.fields["direction"].initial = "I"
        self.fields["topic"].required = False
        self.fields["response"].required = False

    class Meta:
        model = Activity
        fields = [
            "contact",
            "topic",
            "response",
            "direction",
            "datetime",
            "notes",
            "activity_type",
            "status",
        ]
        widgets = {
            "contact": forms.HiddenInput(),
            "status": forms.HiddenInput(),
        }


class UnsubscriptionForm(forms.ModelForm):
    end_date = forms.DateField(
        required=True,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"class": "datepicker form-control", "autocomplete": "off"}),
    )

    class Meta:
        model = Subscription
        fields = (
            "end_date",
            "unsubscription_type",
            "unsubscription_channel",
            "unsubscription_reason",
            "unsubscription_addendum",
        )
        widgets = {
            "unsubscription_type": forms.Select(attrs={"class": "form-control"}),
            "unsubscription_channel": forms.Select(attrs={"class": "form-control"}),
            "unsubscription_reason": forms.Select(attrs={"class": "form-control"}),
            "unsubscription_addendum": forms.Textarea(attrs={"class": "form-control"}),
        }


class AdditionalProductForm(forms.ModelForm):
    end_date = forms.DateField(
        required=True,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"class": "datepicker form-control", "autocomplete": "off"}),
    )

    class Meta:
        model = Subscription
        fields = (
            "end_date",
            "unsubscription_addendum",
        )
        widgets = {
            "unsubscription_addendum": forms.Textarea(attrs={"class": "form-control"}),
        }


class RetentionDiscountForm(forms.ModelForm):
    """Form for adding retention discounts to a subscription"""

    start_date = forms.DateField(
        required=True,
        label=_("Start date for new subscription"),
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"class": "datepicker form-control", "autocomplete": "off"}),
    )

    class Meta:
        model = Subscription
        fields = (
            "unsubscription_channel",
            "unsubscription_addendum",
        )
        labels = {
            "unsubscription_channel": _("Petition channel"),
        }
        widgets = {
            "unsubscription_channel": forms.Select(attrs={"class": "form-control"}),
            "unsubscription_addendum": forms.Textarea(attrs={"class": "form-control"}),
        }


class ContactCampaignStatusByDateForm(forms.Form):
    date_gte = forms.DateField(
        required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"class": "datepicker form-control", "autocomplete": "off"}),
    )
    date_lte = forms.DateField(
        required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"class": "datepicker form-control", "autocomplete": "off"}),
    )


class ContactCampaignStatusEditForm(forms.ModelForm):
    class Meta:
        model = ContactCampaignStatus
        fields = ("status", "campaign_resolution", "resolution_reason")
        widgets = {
            "status": forms.Select(attrs={"class": "form-control"}),
            "campaign_resolution": forms.Select(attrs={"class": "form-control"}),
            "resolution_reason": forms.Select(attrs={"class": "form-control"}),
        }


class SubscriptionPaymentCertificateForm(forms.ModelForm):
    class Meta:
        model = Subscription
        fields = ("payment_certificate",)


class AddressComplementaryInformationForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = ("picture", "google_maps_url")


class SugerenciaGeorefForm(forms.ModelForm):
    address_1 = forms.CharField(max_length=255, required=True, label=_("Address 1"))
    address_2 = forms.CharField(max_length=255, required=True, label=_("Address 2"))

    class Meta:
        model = Address
        # No "default", "contact" or "verified": no screen draws them, and a field missing from the POST is not left
        # alone. An unchecked checkbox reads as False, so editing a default address took the mark away. The views
        # set the contact themselves, and "verified" comes from the georeferencing (Address.save(), reset_georef()).
        fields = [
            "address_1",
            "address_2",
            "city",
            "state",
            "state_georef_id",
            "city_georef_id",
            "latitude",
            "longitude",
            "address_type",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # A hidden field: thousands of old addresses have it empty, and requiring it made their edit screen bounce
        # with an error nobody could fix. These screens are for physical addresses.
        self.fields["address_type"].required = False

    def clean_address_type(self):
        return self.cleaned_data.get("address_type") or "physical"


class ValidateSubscriptionForm(forms.ModelForm):
    override_commission_value = forms.IntegerField(
        required=False,
        widget=forms.NumberInput(attrs={"class": "form-control", "placeholder": _("Override amount"), "min": 0}),
    )
    seller = forms.ModelChoiceField(
        queryset=Seller.objects.filter(internal=True).order_by('name'),
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    campaign = forms.ModelChoiceField(
        queryset=Campaign.objects.filter(active=True),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    class Meta:
        model = SalesRecord
        fields = ("can_be_commissioned", "override_commission_value", "seller", "campaign")
        widgets = {
            "can_be_commissioned": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.is_free_subscription():
            # A gift or staff subscription has no money behind it, so there is nothing to commission.
            # The fields are locked rather than merely hidden: `disabled` makes Django ignore whatever
            # arrives in the POST and keep the initial value, so a hand-made request cannot set them
            # either. The initial has to be overridden on `self.initial` — for a ModelForm that is
            # where the instance's own value (`can_be_commissioned` defaults to True) lives.
            self.initial["can_be_commissioned"] = False
            self.fields["can_be_commissioned"].disabled = True
            self.fields["override_commission_value"].disabled = True


class SalesRecordCreateForm(forms.ModelForm):
    override_commission_value = forms.IntegerField(
        required=False,
        widget=forms.NumberInput(attrs={"class": "form-control", "placeholder": _("Override amount"), "min": 0}),
    )

    class Meta:
        model = SalesRecord
        fields = ("total_commission_value", "can_be_commissioned", "seller", "subscription")
        widgets = {
            "can_be_commissioned": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "subscription": forms.HiddenInput(),
        }

    def __init__(self, *args, **kwargs):
        subscription = kwargs.pop('subscription', None)
        super().__init__(*args, **kwargs)
        self.fields['seller'].queryset = Seller.objects.filter(internal=True)
        # Use subscription_id to initialize fields or set initial values
        if subscription:
            # Assuming you have a field named 'subscription' to hold the subscription_id
            self.fields['subscription'].initial = subscription


class CorporateSubscriptionForm(NewSubscriptionForm):
    class Meta(NewSubscriptionForm.Meta):
        fields = NewSubscriptionForm.Meta.fields + ('number_of_subscriptions', 'override_price')


class ImportContactsForm(forms.Form):
    file = forms.FileField(
        label=_('CSV File'), help_text=_('Please upload a CSV file'), widget=forms.FileInput(attrs={'accept': '.csv'})
    )
    use_headers = forms.BooleanField(
        label=_('CSV file has headers'),
        initial=True,
        required=False,
        help_text=_('Check this if your CSV file has column headers in the first row'),
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
    )
    tags = forms.CharField(
        label=_('Tags for new contacts'),
        widget=forms.TextInput(attrs={'placeholder': _('Comma-separated tags'), 'class': 'form-control'}),
    )
    tags_existing = forms.CharField(
        label=_('Tags for existing inactive contacts'),
        required=False,
        widget=forms.TextInput(attrs={'placeholder': _('Tags for existing contacts'), 'class': 'form-control'}),
    )
    tags_active = forms.CharField(
        label=_('Tags for existing active contacts'),
        required=False,
        widget=forms.TextInput(attrs={'placeholder': _('Tags for active contacts'), 'class': 'form-control'}),
    )
    tags_in_campaign = forms.CharField(
        label=_('Tags for contacts in campaigns'),
        required=False,
        widget=forms.TextInput(attrs={'placeholder': _('Tags for contacts in campaign'), 'class': 'form-control'}),
    )


class CheckForExistingContactsForm(forms.Form):
    file = forms.FileField(
        label=_('CSV File'), help_text=_('Please upload a CSV file'), widget=forms.FileInput(attrs={'accept': '.csv'})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['file'].widget.attrs['class'] = 'form-control'
        self.fields['file'].widget.attrs['accept'] = '.csv'
        self.fields['file'].widget.attrs['placeholder'] = _('Upload CSV file')
        self.fields['file'].widget.attrs['required'] = True

    def clean_file(self):
        file = self.cleaned_data['file']
        if not file.name.endswith('.csv'):
            raise forms.ValidationError(_('File must be a CSV file'))
        return file


class FreeSubscriptionForm(EmailValidationForm):
    """Form for creating and updating free subscriptions."""

    name = forms.CharField(label=_("Name"), widget=forms.TextInput(attrs={"class": "form-control"}))
    last_name = forms.CharField(
        label=_("Last name"), widget=forms.TextInput(attrs={"class": "form-control"}), required=False
    )
    phone = PhoneNumberField(
        label=_("Phone"),
        empty_value="",
        required=False,
        widget=RegionalPhoneNumberWidget(attrs={"class": "form-control"}),
    )
    mobile = PhoneNumberField(
        label=_("Mobile"),
        empty_value="",
        required=False,
        widget=RegionalPhoneNumberWidget(attrs={"class": "form-control"}),
    )
    notes = forms.CharField(
        label=_("Notes"),
        empty_value=None,
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": "4"}),
    )
    email = forms.EmailField(
        label=_("Email"), empty_value=None, required=False, widget=forms.EmailInput(attrs={"class": "form-control"})
    )
    start_date = forms.DateField(
        label=_("Start date"),
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"class": "datepicker form-control", "autocomplete": "off"}),
    )
    end_date = forms.DateField(
        label=_("End date"),
        required=True,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"class": "datepicker form-control", "autocomplete": "off"}),
    )
    default_address = forms.ModelChoiceField(
        label=_("Default address"),
        queryset=Address.objects.all(),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    free_subscription_requested_by = forms.ChoiceField(
        label=_("Free subscription requested by"),
        required=True,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    def __init__(self, *args, **kwargs):
        self.contact = kwargs.pop("contact", None)
        super().__init__(*args, **kwargs)

        # Import here to avoid circular imports
        from core.choices import FreeSubscriptionRequestedBy

        self.fields["free_subscription_requested_by"].choices = [("", "---------")] + list(
            FreeSubscriptionRequestedBy.choices
        )

    def clean_email(self):
        """Validate that email is unique, excluding the current contact."""
        email = self.cleaned_data.get("email")

        if email:
            # Check if another contact already has this email
            existing_contact = (
                Contact.objects.filter(email=email).exclude(pk=self.contact.pk if self.contact else None).first()
            )
            if existing_contact:
                raise forms.ValidationError(
                    _("This email is already registered to another contact (ID: %(contact_id)s)."),
                    params={"contact_id": existing_contact.id},
                    code="duplicate_email",
                )

        return email

    def clean(self):
        self.email_extra_clean(super().clean())


class BulkDeleteCampaignStatusForm(forms.Form):
    """
    Form for bulk deleting ContactCampaignStatus records.
    Allows uploading a CSV file with contact IDs and selecting a campaign. Submitting it only shows a summary: the
    records are deleted by BulkDeleteCampaignStatusConfirmForm.
    """

    csv_file = forms.FileField(
        label=_('CSV File'),
        help_text=_('Upload a CSV file with contact IDs. Expected column: contact_id, id, or similar.'),
        widget=forms.FileInput(attrs={'accept': '.csv', 'class': 'form-control'}),
    )
    campaign = forms.ModelChoiceField(
        label=_('Campaign'),
        queryset=Campaign.objects.filter(active=True).order_by('-id'),
        widget=forms.Select(attrs={'class': 'form-control select2', 'style': 'width: 100%;'}),
        help_text=_('Select the campaign to delete status records from'),
    )
    scope = forms.ChoiceField(
        label=_('Which contacts to remove from the campaign'),
        choices=BULK_DELETE_CAMPAIGN_STATUS_SCOPE.choices,
        initial=BULK_DELETE_CAMPAIGN_STATUS_SCOPE.NOT_WORKED,
        widget=forms.RadioSelect(attrs={'class': 'custom-control-input'}),
    )

    def clean_csv_file(self):
        """Validate that the uploaded file is a CSV."""
        file = self.cleaned_data['csv_file']
        if not file.name.endswith('.csv'):
            raise forms.ValidationError(_('File must be a CSV file'))
        return file


class AddContactsToCampaignForm(forms.Form):
    """Adds to a campaign the contacts of a CSV, by contact ID, and tags them. The IDs are read into `contact_ids`."""

    MAX_CONTACT_ID = 2**31 - 1

    csv_file = forms.FileField(
        label=_("CSV File"),
        widget=forms.FileInput(attrs={"accept": ".csv,.txt", "class": "form-control"}),
    )
    campaign = forms.ModelChoiceField(
        label=_("Campaign"),
        queryset=Campaign.objects.filter(active=True).order_by("-id"),
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    tag = forms.CharField(
        label=_("Tag for these contacts"),
        max_length=100,
        help_text=_("It is added to the contacts that end up in the campaign. It is saved in lowercase."),
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "off"}),
    )
    ignore_in_active_campaign = forms.BooleanField(
        label=_("Leave out the ones that are in another active campaign"),
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )
    ignore_debtors = forms.BooleanField(
        label=_("Leave out debtors (people with any expired invoice)"),
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )

    def clean_tag(self):
        tag = self.cleaned_data["tag"].lower()
        if "," in tag:
            raise forms.ValidationError(_("Write only one tag, without commas."))
        return tag

    def clean_csv_file(self):
        file = self.cleaned_data["csv_file"]
        self.contact_ids, self.unreadable_rows = [], 0
        rows = (row for row in read_uploaded_csv_rows(file) if any(value.strip() for value in row))
        for number, row in enumerate(rows):
            value = row[0].strip()
            if value.isdecimal() and int(value) <= self.MAX_CONTACT_ID:
                self.contact_ids.append(int(value))
            elif number:  # the first row can be a header
                self.unreadable_rows += 1
        if not self.contact_ids:
            raise forms.ValidationError(_("No valid contact IDs found in the CSV file."))
        return file


class BulkDeleteCampaignStatusConfirmForm(forms.Form):
    """Second step of the bulk delete: carries what the first step read, as hidden fields, to delete it."""

    campaign = forms.ModelChoiceField(queryset=Campaign.objects.filter(active=True), widget=forms.HiddenInput)
    scope = forms.ChoiceField(choices=BULK_DELETE_CAMPAIGN_STATUS_SCOPE.choices, widget=forms.HiddenInput)
    contact_ids = forms.CharField(widget=forms.HiddenInput)

    def clean_contact_ids(self):
        try:
            return [int(contact_id) for contact_id in self.cleaned_data['contact_ids'].split(',')]
        except ValueError:
            raise forms.ValidationError(_('Invalid contact IDs'))


class AffiliateSubscriptionForm(forms.ModelForm):
    contact = forms.CharField(widget=forms.TextInput(attrs={'class': 'form-control'}))
    start_date = forms.DateField(
        widget=forms.DateInput(
            format="%Y-%m-%d", attrs={'class': 'form-control', 'type': 'date', 'autocomplete': 'off'}
        ),
    )

    class Meta:
        model = Subscription
        # No end date: an affiliate lasts as long as its corporate subscription, and ends with it
        fields = ['contact', 'start_date']

    def clean_contact(self):
        contact_id = self.cleaned_data['contact']
        try:
            return Contact.objects.get(id=contact_id)
        except Contact.DoesNotExist:
            raise forms.ValidationError("Invalid contact ID")

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.type = "A"  # Affiliate
        instance.renewal_type = "M"  # Manual
        if commit:
            instance.save()
        return instance


# Settings that name a status the CRM moves issues to in order to close them: it must stay terminal.
TERMINAL_STATUS_SETTINGS = ("ISSUE_STATUS_SOLVED", "ISSUE_STATUS_AUTO_CLOSE_UNCOLLECTIBLE")
# Settings that name a status the CRM gives to issues that are still open: it cannot be terminal.
OPEN_STATUS_SETTINGS = ("ISSUE_STATUS_NEW", "ISSUE_STATUS_ASSIGNED", "ISSUE_STATUS_UNASSIGNED", "ISSUE_STATUS_PENDING")


def status_slugs_from_settings(setting_names):
    return {getattr(settings, name, None) for name in setting_names} - {None, ""}


class UniqueNameAdminFormMixin:
    """
    Statuses and subcategories are looked up by slug, and AutoSlugField does not make it unique: a second "Resuelto"
    would get the same slug and break every IssueStatus.objects.get(slug=...). Rejects a new or changed name that is
    already in use, or that only differs from one in use in case, accents or punctuation (that is, same slug).
    """

    def clean_name(self):
        name = self.cleaned_data["name"]
        if self.instance.pk and "name" not in self.changed_data:
            return name
        model = self._meta.model
        others = model.objects.exclude(pk=self.instance.pk) if self.instance.pk else model.objects.all()
        slug = model._meta.get_field("slug").slugify(name)
        if others.filter(Q(name__iexact=name) | Q(slug=slug)).exists():
            raise ValidationError(
                _("This name is already in use, or only differs from one in use in case, accents or punctuation.")
            )
        return name


class IssueSubcategoryAdminForm(UniqueNameAdminFormMixin, forms.ModelForm):
    class Meta:
        model = IssueSubcategory
        fields = "__all__"


class IssueStatusAdminForm(UniqueNameAdminFormMixin, forms.ModelForm):
    """
    Guards is_terminal in the admin: the statuses that settings rely on cannot change sides, a status that has issues
    cannot be unmarked, because that would reopen all of them and lose their closing dates, and marking one with issues
    without a closing date asks for confirmation, because saving closes them (IssueStatus.close_issues).
    """

    confirm_terminal_change = forms.BooleanField(
        label=_("Confirm the change on its issues"),
        required=False,
        help_text=_(
            "Marking this status as terminal closes today its issues without a closing date. If it has any, you are "
            "asked to confirm."
        ),
    )

    class Meta:
        model = IssueStatus
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.affected_issues_count = 0

    def get_slug(self):
        """The status' slug, or the one it will get when it is created."""
        if self.instance.pk:
            return self.instance.slug
        name = self.cleaned_data.get("name")
        return IssueStatus._meta.get_field("slug").slugify(name) if name else None

    def clean(self):
        cleaned_data = super().clean()
        if "is_terminal" not in self.fields or "is_terminal" not in self.changed_data:
            return cleaned_data

        is_terminal = cleaned_data.get("is_terminal")
        slug = self.get_slug()
        if not is_terminal and slug in status_slugs_from_settings(TERMINAL_STATUS_SETTINGS):
            self.add_error(
                "is_terminal",
                _("This status must be terminal: the CRM moves issues to it to close them automatically."),
            )
        if is_terminal and slug in status_slugs_from_settings(OPEN_STATUS_SETTINGS):
            self.add_error(
                "is_terminal",
                _("This status cannot be terminal: the CRM gives it to issues that are still open."),
            )
        if self.errors or not self.instance.pk:
            return cleaned_data

        if not is_terminal:
            if self.instance.issue_set.exists():
                self.add_error(
                    "is_terminal",
                    _("This status cannot stop being terminal while it has issues. Move them to another status first."),
                )
            return cleaned_data

        count = self.instance.issues_to_close().count()
        if count and not cleaned_data.get("confirm_terminal_change"):
            msg = ngettext(
                "This closes today %(count)d issue in this status. Check the box to confirm.",
                "This closes today %(count)d issues in this status. Check the box to confirm.",
                count,
            )
            self.add_error("confirm_terminal_change", msg % {"count": count})
        self.affected_issues_count = count
        return cleaned_data


class SellerOffboardingForm(forms.Form):
    agenda_seller = forms.ModelChoiceField(
        queryset=Seller.objects.none(),
        required=False,
        label=_("Seller who receives pending agendas"),
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    def __init__(self, *args, seller, require_agenda_seller=False, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields["agenda_seller"]
        field.queryset = Seller.objects.filter(internal=True).exclude(pk=seller.pk).order_by("name")
        field.required = require_agenda_seller
        field.empty_label = _("Select a seller...")


def _report_date_field(label):
    return forms.DateField(
        label=label,
        required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date", "class": "form-control"}),
    )


def _check_date_range(form, field_from, field_to):
    date_from, date_to = form.cleaned_data.get(field_from), form.cleaned_data.get(field_to)
    if date_from and date_to and date_from > date_to:
        form.add_error(field_to, _("The end date must not be before the start date."))


class ClosedIssuesReportForm(forms.Form):
    """Filters of the community manager's report of closed issues."""

    closed_from = _report_date_field(_("Closed from"))
    closed_to = _report_date_field(_("Closed to"))
    category = forms.ChoiceField(
        label=_("Category"), required=False, widget=forms.Select(attrs={"class": "form-control"})
    )
    sub_category = forms.ModelChoiceField(
        IssueSubcategory.objects.order_by("name"),
        label=_("Subcategory"),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    assigned_to = UserFullNameChoiceField(
        User.objects.filter(is_staff=True).order_by("username"),
        label=_("Operator"),
        required=False,
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].choices = [("", "---------"), *get_issue_categories()]
        self.fields["closed_from"].required = True
        self.fields["closed_to"].required = True

    def clean(self):
        cleaned_data = super().clean()
        _check_date_range(self, "closed_from", "closed_to")
        return cleaned_data


class LatePaymentsReportForm(forms.Form):
    """Filters of the community manager's report of invoices paid after their expiration date."""

    issued_from = _report_date_field(_("Issued from"))
    issued_to = _report_date_field(_("Issued to"))
    paid_from = _report_date_field(_("Paid from"))
    paid_to = _report_date_field(_("Paid to"))
    payment_type = forms.ChoiceField(
        label=_("Payment method"), required=False, widget=forms.Select(attrs={"class": "form-control"})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["payment_type"].choices = [("", "---------"), *settings.INVOICE_PAYMENT_METHODS]

    def clean(self):
        cleaned_data = super().clean()
        _check_date_range(self, "issued_from", "issued_to")
        _check_date_range(self, "paid_from", "paid_to")
        if not self.errors and not (cleaned_data.get("issued_from") or cleaned_data.get("paid_from")):
            raise forms.ValidationError(_("Choose from which issue date or from which payment date."))
        return cleaned_data
