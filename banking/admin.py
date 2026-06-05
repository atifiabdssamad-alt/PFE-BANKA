"""
Banking Application — Admin Configuration
===========================================
"""

from django.contrib import admin
from .models import Client, Employe, Compte, Transaction, Virement


# ---------------------------------------------------------------------------
# Inlines
# ---------------------------------------------------------------------------

class CompteInline(admin.TabularInline):
    model = Compte
    extra = 0
    readonly_fields = ("numeroCompte", "solde", "dateCreation")
    fields = ("numeroCompte", "solde", "statut", "dateCreation")


class TransactionInline(admin.TabularInline):
    model = Transaction
    extra = 0
    readonly_fields = ("date", "montant", "type")
    fields = ("date", "type", "montant")


# ---------------------------------------------------------------------------
# Model Admins
# ---------------------------------------------------------------------------

@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ("numeroClient", "nom", "prenom", "email", "user")
    list_filter = ("nom",)
    search_fields = ("nom", "prenom", "email", "numeroClient")
    readonly_fields = ("numeroClient",)
    inlines = [CompteInline]


@admin.register(Employe)
class EmployeAdmin(admin.ModelAdmin):
    list_display = ("matricule", "nom", "prenom", "role", "niveauAcces", "email")
    list_filter = ("role", "niveauAcces")
    search_fields = ("nom", "prenom", "email", "matricule")


@admin.register(Compte)
class CompteAdmin(admin.ModelAdmin):
    list_display = ("numeroCompte", "client", "solde", "statut", "dateCreation")
    list_filter = ("statut",)
    search_fields = ("numeroCompte", "client__nom", "client__prenom")
    readonly_fields = ("numeroCompte", "solde", "dateCreation")
    inlines = [TransactionInline]


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("id", "date", "type", "montant", "compte")
    list_filter = ("type", "date")
    search_fields = ("compte__numeroCompte",)
    readonly_fields = ("date",)


@admin.register(Virement)
class VirementAdmin(admin.ModelAdmin):
    list_display = ("id", "date", "montant", "compteSource", "compteDestination", "motif")
    list_filter = ("date",)
    search_fields = (
        "compteSource__numeroCompte",
        "compteDestination__numeroCompte",
        "motif",
    )
    readonly_fields = ("date",)


# ---------------------------------------------------------------------------
# Admin Site Customization
# ---------------------------------------------------------------------------

admin.site.site_header = "BANKA — Administration"
admin.site.site_title = "BANKA Admin"
admin.site.index_title = "Gestion Bancaire"
