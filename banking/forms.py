"""
Banking Application — Forms
============================
"""

from decimal import Decimal

from django import forms
from django.contrib.auth.models import User

from .models import Compte, Client, Employe


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

class LoginForm(forms.Form):
    username = forms.CharField(
        label="Nom d'utilisateur",
        max_length=150,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Nom d'utilisateur",
            "autocomplete": "username",
        }),
    )
    password = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Mot de passe",
            "autocomplete": "current-password",
        }),
    )


# ---------------------------------------------------------------------------
# Banking Operations (Employee)
# ---------------------------------------------------------------------------

class OperationForm(forms.Form):
    """Used by employees to process deposits / withdrawals."""

    compte = forms.ModelChoiceField(
        queryset=Compte.objects.filter(statut="actif"),
        label="Compte",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    type_operation = forms.ChoiceField(
        choices=[("depot", "Dépôt"), ("retrait", "Retrait")],
        label="Type d'opération",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    montant = forms.DecimalField(
        label="Montant (MAD)",
        max_digits=15,
        decimal_places=2,
        min_value=Decimal("0.01"),
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "placeholder": "0.00",
            "step": "0.01",
        }),
    )


# ---------------------------------------------------------------------------
# Virement (Client)
# ---------------------------------------------------------------------------

class VirementForm(forms.Form):
    """Used by clients to transfer funds between accounts."""

    compteSource = forms.ModelChoiceField(
        queryset=Compte.objects.none(),  # overridden in __init__
        label="Compte Source",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    compteDestination = forms.CharField(
        label="N° Compte Destination",
        max_length=20,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "CPT-XXXXXXXXXX",
        }),
    )
    montant = forms.DecimalField(
        label="Montant (MAD)",
        max_digits=15,
        decimal_places=2,
        min_value=Decimal("0.01"),
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "placeholder": "0.00",
            "step": "0.01",
        }),
    )
    motif = forms.CharField(
        label="Motif",
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Motif du virement (optionnel)",
        }),
    )

    def __init__(self, *args, client=None, **kwargs):
        super().__init__(*args, **kwargs)
        if client is not None:
            self.fields["compteSource"].queryset = Compte.objects.filter(
                client=client, statut="actif",
            )

    def clean_compteDestination(self):
        numero = self.cleaned_data["compteDestination"].strip()
        try:
            compte = Compte.objects.get(numeroCompte=numero, statut="actif")
        except Compte.DoesNotExist:
            raise forms.ValidationError("Compte destination introuvable ou inactif.")
        return compte


# ---------------------------------------------------------------------------
# User / Client creation (Staff)
# ---------------------------------------------------------------------------

class CreateClientForm(forms.Form):
    """Staff form to create a new User + Client profile + initial account."""

    username = forms.CharField(
        label="Nom d'utilisateur",
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={"class": "form-control"}),
    )
    nom = forms.CharField(
        label="Nom",
        max_length=100,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    prenom = forms.CharField(
        label="Prénom",
        max_length=100,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    password = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
    )
    solde_initial = forms.DecimalField(
        label="Solde initial (MAD)",
        max_digits=15,
        decimal_places=2,
        min_value=Decimal("0.00"),
        initial=Decimal("0.00"),
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
    )

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Ce nom d'utilisateur est déjà pris.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"]
        if Client.objects.filter(email=email).exists():
            raise forms.ValidationError("Un client avec cet email existe déjà.")
        return email
