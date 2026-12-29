"""Who is acting in a community: a patient profile or a psychologist profile.

Their primary keys overlap, so every comparison and filter names the column for
the right kind. A psychologist is always shown by real name; a patient is only
ever a community nickname to a psychologist.
"""

from django.db.models import Q

from apps.accounts.models import ApprovalStatus
from apps.psychologists.models import PsychologistProfile


def is_psychologist(profile):
    return isinstance(profile, PsychologistProfile)


def kind(profile):
    return "psychologist" if is_psychologist(profile) else "patient"


def own(profile, prefix=""):
    """Filter kwargs for rows that belong to this person: `{prefix}patient=...`
    or `{prefix}psychologist=...`."""
    return {f"{prefix}{kind(profile)}": profile}


def created_by(profile, prefix=""):
    """Filter kwargs for communities this person created."""
    field = "creator_psychologist" if is_psychologist(profile) else "creator"
    return {f"{prefix}{field}": profile}


def usable_psychologist(path):
    """An approved, active psychologist at `path` (e.g. "author__psychologist")."""
    return Q(
        **{
            f"{path}__user__is_active": True,
            f"{path}__user__approval_status": ApprovalStatus.APPROVED,
        }
    )


def active_person(path=""):
    """A row whose person is still around: an active patient, or an approved and
    active psychologist. `path` ends in "__" (e.g. "author__")."""
    return Q(**{f"{path}patient__user__is_active": True}) | usable_psychologist(
        f"{path}psychologist"
    )


def active_creator(path=""):
    return Q(**{f"{path}creator__user__is_active": True}) | usable_psychologist(
        f"{path}creator_psychologist"
    )
