from django.db import transaction
from django.contrib.auth import get_user_model

User = get_user_model()


@transaction.atomic
def register_staff_member(*, actor, data, password=None):
    """
    Creates a new staff member.
    Only sets fields that exist on the User model.
    """
    # Determine the company
    target_company = data.get("company_id") or data.get("company")
    if not getattr(actor, 'is_superuser', False):
        target_company = getattr(actor, 'company', None)

    # Determine foreign keys
    department = data.get("department") or data.get("department_id")
    role = data.get("role") or data.get("role_id")

    # Extract the company_id safely
    company_id = None
    if target_company:
        if hasattr(target_company, 'id'):
            company_id = target_company.id
        else:
            company_id = target_company  # already a UUID

    user = User.objects.create_user(
        username=data.get("username"),
        email=data.get("email"),
        password=password,
        first_name=data.get("first_name", ""),
        last_name=data.get("last_name", ""),
        phone_number=data.get("phone_number", ""),
        employee_id=data.get("employee_id"),
        department_id=department.pk if department else None,
        role_id=role.pk if role else None,
        company_id=company_id,
        is_active_staff=True,
    )

    return user
