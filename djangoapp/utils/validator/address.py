from account.models import Address

def get_user_default_address(user):
    """Busca o endereço padrão vinculado ao perfil do usuário logado."""
    return (
        Address.objects.select_related("profile")
        .filter(profile__user=user, is_default=True)
        .first()
    )


def get_user_addresses(user):
    """Busca todos os endereços vinculados ao perfil do usuário logado."""
    return (
        Address.objects.select_related("profile")
        .filter(profile__user=user)
        .order_by("-is_default", "-id")
    )
