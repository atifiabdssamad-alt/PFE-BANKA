"""
Banking Application — Views
=============================
"""

from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Count
from django.shortcuts import redirect, render, get_object_or_404

from .decorators import client_required, employe_required, staff_required
from .forms import LoginForm, OperationForm, VirementForm, CreateClientForm
from .models import Client, Compte, Employe, Transaction, Virement


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

def login_view(request):
    """E‑Banking login portal."""
    if request.user.is_authenticated:
        return redirect("banking:dashboard")

    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = authenticate(
            request,
            username=form.cleaned_data["username"],
            password=form.cleaned_data["password"],
        )
        if user is not None:
            login(request, user)
            messages.success(request, f"Bienvenue, {user.get_full_name() or user.username} !")
            return redirect("banking:dashboard")
        else:
            messages.error(request, "Identifiants invalides.")

    return render(request, "banking/login.html", {"form": form})


def logout_view(request):
    logout(request)
    messages.info(request, "Vous avez été déconnecté.")
    return redirect("banking:login")


# ---------------------------------------------------------------------------
# Dashboard router
# ---------------------------------------------------------------------------

@login_required(login_url="banking:login")
def dashboard(request):
    """Route to the correct dashboard based on the user's profile."""
    if request.user.is_staff:
        return redirect("banking:dashboard_staff")
    if hasattr(request.user, "employe_profile"):
        return redirect("banking:operation")
    if hasattr(request.user, "client_profile"):
        return redirect("banking:dashboard_client")
    # Fallback — user has no profile yet
    messages.warning(request, "Aucun profil associé à votre compte.")
    return redirect("banking:login")


# ---------------------------------------------------------------------------
# Client Dashboard
# ---------------------------------------------------------------------------

@client_required
def dashboard_client(request):
    client = request.user.client_profile
    comptes = Compte.objects.filter(client=client)
    
    # Gather recent transactions across all client accounts
    transactions = Transaction.objects.filter(
        compte__in=comptes
    ).select_related("compte").order_by("-date")[:20]
    
    # Gather recent virements (sent and received)
    virements_emis = Virement.objects.filter(
        compteSource__in=comptes
    ).select_related("compteSource", "compteDestination").order_by("-date")[:10]
    
    virements_recus = Virement.objects.filter(
        compteDestination__in=comptes
    ).select_related("compteSource", "compteDestination").order_by("-date")[:10]

    total_solde = comptes.aggregate(total=Sum("solde"))["total"] or Decimal("0.00")

    context = {
        "client": client,
        "comptes": comptes,
        "transactions": transactions,
        "virements_emis": virements_emis,
        "virements_recus": virements_recus,
        "total_solde": total_solde,
    }
    return render(request, "banking/dashboard_client.html", context)


# ---------------------------------------------------------------------------
# Staff / Admin Dashboard
# ---------------------------------------------------------------------------

@staff_required
def dashboard_staff(request):
    total_clients = Client.objects.count()
    total_comptes = Compte.objects.filter(statut="actif").count()
    total_fonds = Compte.objects.filter(statut="actif").aggregate(
        total=Sum("solde")
    )["total"] or Decimal("0.00")
    total_employes = Employe.objects.count()
    total_transactions = Transaction.objects.count()
    total_virements = Virement.objects.count()

    # Data for Chart.js — fund distribution per account (top 10)
    top_comptes = (
        Compte.objects.filter(statut="actif")
        .order_by("-solde")[:10]
    )
    chart_labels = [c.numeroCompte for c in top_comptes]
    chart_data = [float(c.solde) for c in top_comptes]

    # Status distribution for pie chart
    statut_counts = (
        Compte.objects.values("statut")
        .annotate(count=Count("numeroCompte"))
        .order_by("statut")
    )
    statut_labels = [s["statut"].capitalize() for s in statut_counts]
    statut_data = [s["count"] for s in statut_counts]

    context = {
        "total_clients": total_clients,
        "total_comptes": total_comptes,
        "total_fonds": total_fonds,
        "total_employes": total_employes,
        "total_transactions": total_transactions,
        "total_virements": total_virements,
        "chart_labels": chart_labels,
        "chart_data": chart_data,
        "statut_labels": statut_labels,
        "statut_data": statut_data,
    }
    return render(request, "banking/dashboard_staff.html", context)


# ---------------------------------------------------------------------------
# Banking Operations (Employee)
# ---------------------------------------------------------------------------

@employe_required
def faire_operation(request):
    form = OperationForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        compte = form.cleaned_data["compte"]
        type_op = form.cleaned_data["type_operation"]
        montant = form.cleaned_data["montant"]

        try:
            Transaction.objects.create(
                compte=compte,
                type=type_op,
                montant=montant,
            )
            label = "Dépôt" if type_op == "depot" else "Retrait"
            messages.success(
                request,
                f"{label} de {montant} MAD effectué sur le compte {compte.numeroCompte}.",
            )
        except ValueError as exc:
            messages.error(request, str(exc))
        except Exception:
            messages.error(request, "Montant Invalide")

        return redirect("banking:operation")

    # Recent operations for the sidebar
    recent = Transaction.objects.select_related("compte").order_by("-date")[:15]
    return render(request, "banking/operation.html", {"form": form, "recent": recent})


# ---------------------------------------------------------------------------
# Virement (Client)
# ---------------------------------------------------------------------------

@client_required
def faire_virement(request):
    client = request.user.client_profile
    form = VirementForm(request.POST or None, client=client)

    if request.method == "POST" and form.is_valid():
        source = form.cleaned_data["compteSource"]
        destination = form.cleaned_data["compteDestination"]
        montant = form.cleaned_data["montant"]
        motif = form.cleaned_data.get("motif", "")

        try:
            Virement.objects.create(
                compteSource=source,
                compteDestination=destination,
                montant=montant,
                motif=motif,
            )
            messages.success(
                request,
                f"Virement de {montant} MAD effectué de {source.numeroCompte} "
                f"vers {destination.numeroCompte}.",
            )
        except ValueError as exc:
            messages.error(request, str(exc))
        except Exception:
            messages.error(request, "Montant Invalide")

        return redirect("banking:virement")

    return render(request, "banking/virement.html", {"form": form})


# ---------------------------------------------------------------------------
# User / Client Creation (Staff)
# ---------------------------------------------------------------------------

@staff_required
def create_client(request):
    form = CreateClientForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        from django.contrib.auth.models import User

        user = User.objects.create_user(
            username=form.cleaned_data["username"],
            email=form.cleaned_data["email"],
            password=form.cleaned_data["password"],
            first_name=form.cleaned_data["prenom"],
            last_name=form.cleaned_data["nom"],
        )
        client = Client.objects.create(
            user=user,
            nom=form.cleaned_data["nom"],
            prenom=form.cleaned_data["prenom"],
            email=form.cleaned_data["email"],
        )
        Compte.objects.create(
            client=client,
            solde=form.cleaned_data["solde_initial"],
        )
        messages.success(
            request,
            f"Client {client} créé avec succès. "
            f"Numéro client : {client.numeroClient}",
        )
        return redirect("banking:create_client")

    clients = Client.objects.all().order_by("-id")[:10]
    return render(request, "banking/create_user.html", {"form": form, "clients": clients})
