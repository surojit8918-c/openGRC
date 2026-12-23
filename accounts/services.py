import hashlib
import secrets

from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone

from accounts.models import Invitation, Membership
from accounts.permissions import can_invite_role

def generate_invitation_token():
    """
    Generate a secure random invitation token.
    Returns the raw token and its SHA-256 hash.
    """

    raw_token = secrets.token_urlsafe(32)

    token_hash = hashlib.sha256(
        raw_token.encode("utf-8")
    ).hexdigest()

    return raw_token, token_hash


def hash_invitation_token(raw_token):
    """
    Convert a raw invitation token into its SHA-256 hash.
    """

    return hashlib.sha256(
        raw_token.encode("utf-8")
    ).hexdigest()


def get_invitation_expiry():
    """
    Return invitation expiry time (72 hours from now).
    """

    return timezone.now() + timedelta(hours=72)


@transaction.atomic
def create_invitation(
    organization,
    inviter,
    email,
    invited_role
):
    email = email.strip().lower()

    if not email:
        raise ValidationError("Email address is required.")

    try:
        validate_email(email)
    except ValidationError:
        raise ValidationError("Enter a valid email address.")

    inviter_membership = Membership.objects.filter(
        organization=organization,
        user=inviter,
        status=Membership.Status.ACTIVE
    ).first()

    if inviter_membership is None:
        raise PermissionDenied(
            "You are not an active member of this organization."
        )

    existing_membership = Membership.objects.filter(
        organization=organization,
        user__email=email,
        status=Membership.Status.ACTIVE
    ).exists()

    if existing_membership:
        raise ValidationError(
            "This user is already an active member of the organization."
        )

    if invited_role not in Membership.Role.values:
        raise ValidationError("Invalid organization role.")

    if not can_invite_role(
        inviter_membership.role,
        invited_role
    ):
        raise PermissionDenied(
            "You do not have permission to invite this role."
        )

    Invitation.objects.filter(
        organization=organization,
        email=email,
        accepted_at__isnull=True,
        revoked_at__isnull=True
    ).update(revoked_at=timezone.now())

    raw_token, token_hash = generate_invitation_token()

    invitation = Invitation.objects.create(
        organization=organization,
        email=email,
        role=invited_role,
        token_hash=token_hash,
        invited_by=inviter,
        expires_at=get_invitation_expiry()
    )

    return invitation, raw_token