from decimal import Decimal

from pydantic import Field

from ...core.schemas import Id, Input, Money, PositiveMoney, SaneDate
from .models import PaymentMethod


class FeeTypeIn(Input):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field("", max_length=1000)


class FeeStructureIn(Input):
    fee_type_id: Id
    year_id: Id
    classroom_id: Id
    amount: PositiveMoney
    due_date: SaneDate
    late_fee_amount: Money = Decimal(0)
    late_fee_after_days: int = Field(0, ge=0, le=3650)


class FeeAssignIn(Input):
    fee_structure_id: Id
    section_id: Id | None = None


class StudentFeeIn(Input):
    amount_due: Money
    due_date: SaneDate


class PaymentIn(Input):
    amount: PositiveMoney
    payment_date: SaneDate
    method: PaymentMethod = PaymentMethod.CASH
    reference: str = Field("", max_length=100)
    notes: str = Field("", max_length=1000)
