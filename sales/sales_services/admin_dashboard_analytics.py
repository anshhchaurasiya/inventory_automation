from authentication.models import CustomUser

def count_total_user():
    return CustomUser.objects.filter(role__in=["Sales","Manager"],outlet_id=2)

