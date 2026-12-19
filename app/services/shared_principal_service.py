"""Verified provider resolution and the single intentional learner writer."""
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.db.models.shared_principal import SharedPrincipal, PrincipalProvider
from app.db.models.user import User
from app.db.models.user_identity import UserIdentity
from app.repositories.user_repo import UserRepository
from app.services.desktop_auth_service import DesktopAuthService
from app.services.user_access_state_service import UserAccessState, UserAccessStateService

SHOP_PURPOSE = "shop_customer_signin"
LEARNER_PURPOSE = "learner_login"


class PrincipalError(RuntimeError):
    def __init__(self, code, status_code=409):
        self.code, self.status_code = code, status_code
        super().__init__(code)


class SharedPrincipalService:
    def __init__(self, session, settings):
        self.session = session
        self.auth = DesktopAuthService(session, settings)

    async def _lock(self, namespace):
        if self.session.get_bind().dialect.name == "postgresql":
            key = int(self.auth._hash("shared-principal-lock", namespace)[:15], 16)
            await self.session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})

    async def lock_provider_subject(self, provider, subject_hash):
        await self._lock(provider + ":" + subject_hash)

    async def lock_learner(self, user_id):
        await self._lock("learner:" + str(user_id))

    async def require_active(self, principal_id, *, lock=False):
        query = select(SharedPrincipal).where(SharedPrincipal.id == principal_id)
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        principal = (await self.session.execute(query)).scalar_one_or_none()
        if principal is None or principal.status != "active":
            raise PrincipalError("account_deleted" if principal is None or principal.status == "deleted" else "revoked_epoch", 403)
        if principal.learner_user_id is not None:
            user = await self.session.get(User, principal.learner_user_id)
            if user is None or UserAccessStateService.classify(user) == UserAccessState.BLOCKED:
                raise PrincipalError("revoked_epoch", 403)
        return principal

    async def for_learner(self, user_id):
        await self.lock_learner(user_id)
        principal = await self.session.scalar(select(SharedPrincipal).where(
            SharedPrincipal.legacy_user_id == user_id))
        if principal is None:
            principal = await self.session.scalar(select(SharedPrincipal).where(
                SharedPrincipal.learner_user_id == user_id))
        if principal is None:
            principal = SharedPrincipal(learner_user_id=user_id, legacy_user_id=user_id)
            self.session.add(principal)
            await self.session.flush()
        return await self.require_active(principal.id)

    async def resolve(self, verified, *, purpose, allow_create=True):
        if purpose not in {SHOP_PURPOSE, LEARNER_PURPOSE} or verified.provider not in {"google", "apple", "telegram"}:
            raise PrincipalError("invalid_purpose", 403)
        # Shop has no direct Apple adapter in v1.
        if purpose == SHOP_PURPOSE and verified.provider == "apple":
            raise PrincipalError("invalid_purpose", 403)
        subject_hash = self.auth.identity_subject_hash(verified.provider, verified.subject)
        await self.lock_provider_subject(verified.provider, subject_hash)
        binding = await self.session.scalar(select(PrincipalProvider).where(
            PrincipalProvider.provider == verified.provider,
            PrincipalProvider.subject_hash == subject_hash).with_for_update())
        if binding:
            if binding.status != "active" or not binding.principal_id:
                raise PrincipalError("owner_collision" if binding.status == "quarantined" else "revoked_epoch", 403)
            return await self.require_active(binding.principal_id)
        if verified.provider == "telegram":
            if not verified.subject.isdecimal() or int(verified.subject) <= 0:
                raise PrincipalError("missing_subject", 403)
            owners = list((await self.session.scalars(select(User.id).where(
                User.telegram_id == int(verified.subject)))).all())
        else:
            owners = list((await self.session.scalars(select(UserIdentity.user_id).where(
                UserIdentity.provider == verified.provider,
                UserIdentity.subject_hash == subject_hash))).all())
        if len(set(owners)) > 1:
            raise PrincipalError("owner_collision", 403)
        if owners:
            principal = await self.for_learner(owners[0])
        elif allow_create:
            principal = SharedPrincipal()
            self.session.add(principal)
            await self.session.flush()
        else:
            raise PrincipalError("missing_subject", 409)
        try:
            async with self.session.begin_nested():
                self.session.add(PrincipalProvider(principal_id=principal.id,
                    provider=verified.provider, subject_hash=subject_hash))
                await self.session.flush()
        except IntegrityError as exc:
            # Never return an unbound or conflicting freshly allocated principal.
            raise PrincipalError("owner_collision", 409) from exc
        return await self.require_active(principal.id)

    async def enroll(self, principal_id, *, purpose, verified=None, language=None, referral_code=None):
        if purpose != LEARNER_PURPOSE:
            raise PrincipalError("invalid_purpose", 403)
        if verified:
            await self.lock_provider_subject(
                verified.provider, self.auth.identity_subject_hash(verified.provider, verified.subject)
            )
        principal = await self.require_active(principal_id, lock=True)
        if principal.learner_user_id is not None:
            return await self.session.get(User, principal.learner_user_id), False
        user = await UserRepository(self.session).create_provider_account(
            full_name=verified.display_name if verified else None, language=language)
        principal.learner_user_id = user.id
        principal.legacy_user_id = user.id
        if verified:
            from app.services.identity_link_service import IdentityLinkService
            if verified.provider == "telegram":
                user.telegram_id = int(verified.subject)
            else:
                await IdentityLinkService(self.session, self.auth.settings).link_to_user(verified, user_id=user.id)
        if referral_code:
            from app.services.referral_service import ReferralService
            await ReferralService(self.session).attach_referral_if_needed(user, referral_code, commit=False)
        await self.session.flush()
        return user, True
