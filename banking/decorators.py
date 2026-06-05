"""
Banking Application — Access‑Control Decorators
=================================================
"""

from functools import wraps

from django.shortcuts import redirect, render


def _has_profile(user, attr):
    """Return True if *user* has the given related‑profile attribute."""
    return hasattr(user, attr)


def _forbidden(request, message):
    """Render the branded 403 page with a contextual message."""
    return render(request, "banking/403.html", {"message": message}, status=403)


def client_required(view_func):
    """Allow access only to authenticated users with a Client profile."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("banking:login")
        if not _has_profile(request.user, "client_profile"):
            return _forbidden(request, "Accès réservé aux clients.")
        return view_func(request, *args, **kwargs)
    return wrapper


def employe_required(view_func):
    """Allow access only to authenticated users with an Employe profile."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("banking:login")
        if not (_has_profile(request.user, "employe_profile") or request.user.is_staff):
            return _forbidden(request, "Accès réservé aux employés.")
        return view_func(request, *args, **kwargs)
    return wrapper


def staff_required(view_func):
    """Allow access only to staff / admin users."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("banking:login")
        if not request.user.is_staff:
            return _forbidden(request, "Accès réservé à l'administration.")
        return view_func(request, *args, **kwargs)
    return wrapper
