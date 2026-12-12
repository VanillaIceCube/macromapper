"""Recheck the actual local OAuth grant and active account on every invocation."""

from django.db.models import F

from apps.mcp.framework.errors import ConnectionPermissionDenied

READ = "macromapper:read"
WRITE = "macromapper:write"
ESTIMATE = "macromapper:estimate"
SETTINGS = "macromapper:settings"
REPORT_SCOPES = [READ, "macromapper:spending-report"]


def lock_actor(user):
    from .models import ActorLock

    actor, _ = ActorLock.objects.get_or_create(owner=user)
    ActorLock.objects.filter(pk=actor.pk).update(revision=F("revision"))
    ActorLock.objects.select_for_update().get(pk=actor.pk)
    type(user).objects.select_for_update().get(pk=user.pk)


def scopes_for(*, write=False, paid=False, account_settings=False):
    if account_settings:
        return [READ, SETTINGS]
    return [READ] + ([WRITE] if write else []) + ([ESTIMATE] if paid else [])


def require_scopes(token, required):
    if not set(required) <= set(token.scope.split()):
        raise ConnectionPermissionDenied(
            "This connection lacks required permissions.",
            "insufficient_scope",
            required_scopes=required,
        )


def principal(raw, *, write=False, paid=False, required=None, lock=False):
    # Lazy import keeps the normal MCP-disabled Django profile discoverable.
    from apps.mcp.framework.oauth import resolve_token

    required = required or scopes_for(write=write, paid=paid)

    def resolve():
        try:
            if not isinstance(raw, str) or not raw or len(raw) > 4096:
                raise ConnectionPermissionDenied("Connect your MacroMapper account.")
            token = resolve_token(raw, READ)
            require_scopes(token, required)
            return token
        except ConnectionPermissionDenied as error:
            error.required_scopes = required
            raise

    token = resolve()
    if lock:
        lock_actor(token.user)
        type(token).objects.select_for_update().get(pk=token.pk)
        token = resolve()
    return token
