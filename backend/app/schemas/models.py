from typing import Annotated
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    StrictInt,
    StrictBool,
)

Email = Annotated[str, StringConstraints(max_length=254, min_length=1)]
Password = Annotated[str, StringConstraints(min_length=1, max_length=1024)]
Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
Id = Annotated[StrictInt, Field(ge=1, le=2147483647)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Login(Input):
    email: Email
    password: Password


class Registration(Login):
    full_name: Name


class ResetRequest(Input):
    email: Email


class Reset(ResetRequest):
    otp_code: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]
    new_password: Password


class Profile(Input):
    full_name: Name


class PasswordChange(Input):
    current_password: Password
    new_password: Password


class Quantity(Input):
    quantity: Annotated[StrictInt, Field(ge=1, le=1000)]


class Wishlist(Input):
    saved: StrictBool


class Compare(Input):
    product_ids: Annotated[list[Id], Field(min_length=2, max_length=4)]


class Address(Input):
    label: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
    ]
    line1: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)
    ]
    city: Name
    state: Name
    pincode: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]
    is_default: StrictBool = False


class Quote(Input):
    address_id: Id
    coupon_code: Annotated[str, StringConstraints(max_length=80)] | None = None


class Confirm(Input):
    token: Annotated[str, StringConstraints(min_length=32, max_length=128)]


class OTPConfirm(ResetRequest):
    otp_code: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]


class VerifyEmail(Input):
    otp_code: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]


class GuestLine(Quantity):
    product_id: Id


class GuestMerge(Input):
    merge_id: Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{20,80}$")]
    items: Annotated[list[GuestLine], Field(max_length=40)]
    wishlist: Annotated[list[Id], Field(max_length=40)]


class ChatMessage(Input):
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]


class ReviewItem(BaseModel):
    id: int
    rating: int
    title: str | None
    body: str | None
    created_at: str | None


class ReviewPage(BaseModel):
    items: list[ReviewItem]
    total: int
    limit: int
    offset: int


class CouponOffer(BaseModel):
    code: str
    discount_percent: float
    min_order_value: str
    max_discount: str
    valid_until: str


class ReviewInput(Input):
    rating: Annotated[StrictInt, Field(ge=1, le=5)]
    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
    ]
    body: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]


class ReviewEligibility(BaseModel):
    eligible: bool
    review: ReviewItem | None


class ReviewSubmission(BaseModel):
    review: ReviewItem
    rating_count: int
    rating_avg: float
