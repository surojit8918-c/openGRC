import hashlib
import secrets

from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone

from accounts.models import Invitation, Membership, Organization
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
    organization = Organization.objects.select_for_update().get(
        pk=organization.pk
    )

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

@transaction.atomic
def accept_invitation(raw_token, user):
    """
    Accept a valid organization invitation.

    The invited user's email must match the invitation email.
    Existing inactive/leaver memberships are reactivated.
    """

    if not isinstance(raw_token, str) or not raw_token.strip():
        raise ValidationError("A valid invitation token is required.")

    if not user.is_authenticated:
        raise PermissionDenied("You must be logged in to accept an invitation.")

    token_hash = hash_invitation_token(raw_token.strip())

    try:
        invitation = Invitation.objects.select_for_update().get(
            token_hash=token_hash
        )
    except Invitation.DoesNotExist:
        raise ValidationError("Invalid invitation token.")

    if invitation.revoked_at is not None:
        raise ValidationError("This invitation has been revoked.")

    if invitation.accepted_at is not None:
        raise ValidationError("This invitation has already been accepted.")

    if invitation.expires_at <= timezone.now():
        raise ValidationError("This invitation has expired.")

    user_email = getattr(user, "email", None)

    if not isinstance(user_email, str) or not user_email.strip():
        raise PermissionDenied(
            "Your account must have a valid email address."
        )

    if user_email.strip().lower() != invitation.email.lower():
        raise PermissionDenied(
            "This invitation belongs to a different email address."
        )

    membership = Membership.objects.filter(
        user=user,
        organization=invitation.organization
    ).first()

    if membership is not None:
        if membership.status == Membership.Status.ACTIVE:
            raise ValidationError(
                "You are already an active member of this organization."
            )

        membership.role = invitation.role
        membership.status = Membership.Status.ACTIVE
        membership.save(update_fields=["role", "status"])
    else:
        membership = Membership.objects.create(
            user=user,
            organization=invitation.organization,
            role=invitation.role,
            status=Membership.Status.ACTIVE
        )

    invitation.accepted_at = timezone.now()
    invitation.save(update_fields=["accepted_at"])

    return membership
