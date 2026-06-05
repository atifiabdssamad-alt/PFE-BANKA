"""
Banking Application — Domain Models
=====================================
Implements the full relational schema with integrity constraints
and automated business logic inside overridden save() methods.
"""

import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.db.models import CheckConstraint, Q


# ---------------------------------------------------------------------------
# Abstract base — Personne
# ---------------------------------------------------------------------------

class Personne(models.Model):
    """
    Abstract base class shared by Client and Employe profiles.
    The actual authentication credentials live on Django's User model;
    this class stores the *banking‑domain* identity fields.
    """
    nom = models.CharField("Nom", max_length=100)
    prenom = models.CharField("Prénom", max_length=100)
    email = models.EmailField("Email", unique=True)

    class Meta:
        abstract = True

    def __str__(self):
        return f"{self.prenom} {self.nom}"


# ---------------------------------------------------------------------------
# Concrete profiles
# ---------------------------------------------------------------------------

class Client(Personne):
    """Client profile linked 1‑to‑1 with a Django user."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="client_profile",
    )
    numeroClient = models.CharField(
        "Numéro Client",
        max_length=20,
        unique=True,
        editable=False,
    )

    class Meta:
        verbose_name = "Client"
        verbose_name_plural = "Clients"
        ordering = ["nom", "prenom"]

    def save(self, *args, **kwargs):
        if not self.numeroClient:
            self.numeroClient = f"CLI-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.prenom} {self.nom} ({self.numeroClient})"


class Employe(Personne):
    """Employee profile with role and access‑level metadata."""

    ROLE_CHOICES = [
        ("guichetier", "Guichetier"),
        ("gestionnaire", "Gestionnaire"),
        ("directeur", "Directeur"),
    ]
    NIVEAU_ACCES_CHOICES = [(i, str(i)) for i in range(1, 6)]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="employe_profile",
    )
    matricule = models.CharField("Matricule", max_length=20, unique=True)
    role = models.CharField("Rôle", max_length=30, choices=ROLE_CHOICES, default="guichetier")
    niveauAcces = models.IntegerField(
        "Niveau d'accès",
        choices=NIVEAU_ACCES_CHOICES,
        default=1,
    )

    class Meta:
        verbose_name = "Employé"
        verbose_name_plural = "Employés"
        ordering = ["matricule"]

    def __str__(self):
        return f"{self.prenom} {self.nom} — {self.matricule}"


# ---------------------------------------------------------------------------
# Compte (Account)
# ---------------------------------------------------------------------------

class Compte(models.Model):
    """Bank account with a database‑enforced non‑negative balance."""

    STATUT_CHOICES = [
        ("actif", "Actif"),
        ("bloque", "Bloqué"),
        ("cloture", "Clôturé"),
    ]

    numeroCompte = models.CharField(
        "Numéro de Compte",
        max_length=20,
        primary_key=True,
        unique=True,
        editable=False,
    )
    solde = models.DecimalField(
        "Solde",
        max_digits=15,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    statut = models.CharField(
        "Statut",
        max_length=10,
        choices=STATUT_CHOICES,
        default="actif",
    )
    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name="comptes",
        verbose_name="Titulaire",
    )
    dateCreation = models.DateTimeField("Date de création", auto_now_add=True)

    class Meta:
        verbose_name = "Compte"
        verbose_name_plural = "Comptes"
        ordering = ["numeroCompte"]
        constraints = [
            CheckConstraint(
                check=Q(solde__gte=Decimal("0.00")),
                name="solde_non_negatif",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.numeroCompte:
            self.numeroCompte = f"CPT-{uuid.uuid4().hex[:10].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.numeroCompte} — {self.solde} MAD"


# ---------------------------------------------------------------------------
# Transaction (Deposit / Withdrawal)
# ---------------------------------------------------------------------------

class Transaction(models.Model):
    """
    Single‑account banking operation.

    The overridden save() method automatically adjusts the account
    balance and enforces the "sufficient funds" business rule for
    withdrawals.
    """

    TYPE_CHOICES = [
        ("depot", "Dépôt"),
        ("retrait", "Retrait"),
    ]

    date = models.DateTimeField("Date", auto_now_add=True)
    montant = models.DecimalField(
        "Montant",
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    type = models.CharField("Type", max_length=10, choices=TYPE_CHOICES)
    compte = models.ForeignKey(
        Compte,
        on_delete=models.CASCADE,
        related_name="transactions",
        verbose_name="Compte",
    )

    class Meta:
        verbose_name = "Transaction"
        verbose_name_plural = "Transactions"
        ordering = ["-date"]
        constraints = [
            CheckConstraint(
                check=Q(montant__gt=Decimal("0.00")),
                name="montant_positif",
            ),
        ]

    # ── Business logic ────────────────────────────────────────────
    def save(self, *args, **kwargs):
        with transaction.atomic():
            compte = Compte.objects.select_for_update().get(
                pk=self.compte_id or self.compte.pk,
            )

            if compte.statut != "actif":
                raise ValueError("Opération refusée : le compte n'est pas actif.")

            if self.type == "depot":
                compte.solde += self.montant
            elif self.type == "retrait":
                if compte.solde < self.montant:
                    raise ValueError("Solde insuffisant")
                compte.solde -= self.montant

            compte.save()
            super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_type_display()} — {self.montant} MAD ({self.date:%Y-%m-%d})"


# ---------------------------------------------------------------------------
# Virement (Transfer)
# ---------------------------------------------------------------------------

class Virement(models.Model):
    """
    Inter‑account transfer.

    The save() override atomically debits the source and credits the
    destination while enforcing identity and balance constraints.
    """

    date = models.DateTimeField("Date", auto_now_add=True)
    montant = models.DecimalField(
        "Montant",
        max_digits=15,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    compteSource = models.ForeignKey(
        Compte,
        on_delete=models.CASCADE,
        related_name="virements_emis",
        verbose_name="Compte Source",
    )
    compteDestination = models.ForeignKey(
        Compte,
        on_delete=models.CASCADE,
        related_name="virements_recus",
        verbose_name="Compte Destination",
    )
    motif = models.CharField("Motif", max_length=255, blank=True, default="")

    class Meta:
        verbose_name = "Virement"
        verbose_name_plural = "Virements"
        ordering = ["-date"]
        constraints = [
            CheckConstraint(
                check=Q(montant__gt=Decimal("0.00")),
                name="virement_montant_positif",
            ),
        ]

    # ── Business logic ────────────────────────────────────────────
    def save(self, *args, **kwargs):
        # Prevent self‑transfer
        src_pk = self.compteSource_id or self.compteSource.pk
        dst_pk = self.compteDestination_id or self.compteDestination.pk
        if src_pk == dst_pk:
            raise ValueError("Le compte source et le compte destination doivent être différents.")

        with transaction.atomic():
            # Lock both accounts in a deterministic order to avoid deadlocks
            pks = sorted([src_pk, dst_pk])
            locked = {
                c.pk: c
                for c in Compte.objects.select_for_update().filter(pk__in=pks)
            }
            source = locked[src_pk]
            destination = locked[dst_pk]

            if source.statut != "actif":
                raise ValueError("Le compte source n'est pas actif.")
            if destination.statut != "actif":
                raise ValueError("Le compte destination n'est pas actif.")
            if source.solde < self.montant:
                raise ValueError("Solde insuffisant")

            source.solde -= self.montant
            destination.solde += self.montant
            source.save()
            destination.save()

            super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"Virement {self.montant} MAD : "
            f"{self.compteSource_id} → {self.compteDestination_id}"
        )
