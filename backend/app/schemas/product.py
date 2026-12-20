from datetime import datetime
from typing import Optional, Any
from uuid import UUID
from decimal import Decimal
from pydantic import BaseModel, Field, field_validator, model_validator

from slugify import slugify


class ProductImageResponse(BaseModel):
    id: UUID
    product_id: UUID
    variant_id: Optional[UUID] = None
    imagekit_file_id: str
    imagekit_file_path: str
    image_url: str
    alt_text: Optional[str] = None
    is_primary: bool
    display_order: int
    created_at: datetime

    model_config = {"from_attributes": True}


class PublicProductImageResponse(BaseModel):
    id: UUID
    product_id: UUID
    variant_id: Optional[UUID] = None
    image_url: str
    alt_text: Optional[str] = None
    is_primary: bool
    display_order: int
    created_at: datetime

    model_config = {"from_attributes": True}


class VariantBase(BaseModel):

    variant_name: str = Field(..., min_length=1, max_length=120)
    size_label: Optional[str] = Field(None, max_length=80)
    color_name: Optional[str] = Field(None, max_length=80)
    sku: Optional[str] = Field(None, max_length=100)
    price: Optional[Decimal] = Field(None, ge=0)
    sale_price: Optional[Decimal] = Field(None, ge=0)
    stock_quantity: int = Field(0, ge=0)
    low_stock_threshold: int = Field(5, ge=0)
    is_active: bool = True

    @field_validator("variant_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Variant name is required")
        return v

    @field_validator("sku", "size_label", "color_name")
    @classmethod
    def clean_optional(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        return v or None


class VariantCreate(VariantBase):
    pass


class VariantUpdate(BaseModel):
    variant_name: Optional[str] = Field(None, min_length=1, max_length=120)
    size_label: Optional[str] = Field(None, max_length=80)
    color_name: Optional[str] = Field(None, max_length=80)
    sku: Optional[str] = Field(None, max_length=100)
    price: Optional[Decimal] = Field(None, ge=0)
    sale_price: Optional[Decimal] = Field(None, ge=0)
    stock_quantity: Optional[int] = Field(None, ge=0)
    low_stock_threshold: Optional[int] = Field(None, ge=0)
    is_active: Optional[bool] = None

    @field_validator("variant_name")
    @classmethod
    def clean_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = " ".join(v.split())
        if not v:
            raise ValueError("Variant name is required")
        return v

    @field_validator("sku", "size_label", "color_name")
    @classmethod
    def clean_optional(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        return v or None

    @model_validator(mode="after")
    def reject_null_required_fields(self):
        for field in ("variant_name", "stock_quantity", "low_stock_threshold", "is_active"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class VariantResponse(BaseModel):

    id: UUID
    product_id: UUID
    variant_name: str
    size_label: Optional[str] = None
    color_name: Optional[str] = None
    sku: Optional[str] = None
    price: Optional[Decimal] = None
    sale_price: Optional[Decimal] = None
    stock_quantity: int
    low_stock_threshold: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class VariantStockUpdate(BaseModel):
    stock_quantity: int = Field(..., ge=0)
    reason: Optional[str] = Field(None, max_length=500)


class VariantStatusUpdate(BaseModel):
    is_active: bool


class ProductBase(BaseModel):
    category_id: UUID
    product_name: str = Field(..., min_length=2, max_length=200)
    slug: Optional[str] = Field(None, min_length=2, max_length=220)
    short_description: Optional[str] = Field(None, max_length=500)
    full_description: Optional[str] = None
    material: Optional[str] = Field(None, max_length=150)
    care_instructions: Optional[str] = None
    base_price: Decimal = Field(..., ge=0)
    sale_price: Optional[Decimal] = Field(None, ge=0)
    attributes: dict[str, Any] = Field(default_factory=dict)
    best_seller: bool = False
    new_arrival: bool = False
    is_featured: bool = False
    status: str = Field("draft", pattern="^(draft|published|archived)$")

    @field_validator("product_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Product name is required")
        return v

    @field_validator("slug")
    @classmethod
    def clean_slug(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        s = slugify(v)
        if not s:
            raise ValueError("Invalid slug")
        return s

    @field_validator("short_description", "material")
    @classmethod
    def clean_optional(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        return v or None


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    category_id: Optional[UUID] = None
    product_name: Optional[str] = Field(None, min_length=2, max_length=200)
    slug: Optional[str] = Field(None, min_length=2, max_length=220)
    short_description: Optional[str] = Field(None, max_length=500)
    full_description: Optional[str] = None
    material: Optional[str] = Field(None, max_length=150)
    care_instructions: Optional[str] = None
    base_price: Optional[Decimal] = Field(None, ge=0)
    sale_price: Optional[Decimal] = Field(None, ge=0)
    attributes: Optional[dict[str, Any]] = None
    best_seller: Optional[bool] = None
    new_arrival: Optional[bool] = None
    is_featured: Optional[bool] = None
    status: Optional[str] = Field(None, pattern="^(draft|published|archived)$")

    @field_validator("product_name")
    @classmethod
    def clean_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = " ".join(v.split())
        if not v:
            raise ValueError("Product name is required")
        return v

    @field_validator("slug")
    @classmethod
    def clean_slug(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        s = slugify(v)
        if not s:
            raise ValueError("Invalid slug")
        return s

    @field_validator("short_description", "material")
    @classmethod
    def clean_optional(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        return v or None

    @model_validator(mode="after")
    def reject_null_required_fields(self):
        for field in ("base_price", "attributes", "best_seller", "new_arrival", "is_featured", "status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ProductResponse(BaseModel):

    id: UUID
    category_id: UUID
    product_name: str
    slug: str
    short_description: Optional[str] = None
    full_description: Optional[str] = None
    material: Optional[str] = None
    care_instructions: Optional[str] = None
    base_price: Decimal
    sale_price: Optional[Decimal] = None
    attributes: dict[str, Any]
    best_seller: bool
    new_arrival: bool
    is_featured: bool
    status: str
    created_at: datetime
    updated_at: datetime
    images: list[ProductImageResponse] = Field(default_factory=list)
    variants: list[VariantResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class PublicProductResponse(ProductResponse):
    images: list[PublicProductImageResponse] = Field(default_factory=list)


class ProductListResponse(BaseModel):

    id: UUID
    category_id: UUID
    product_name: str
    slug: str
    short_description: Optional[str] = None
    base_price: Decimal
    sale_price: Optional[Decimal] = None
    best_seller: bool
    new_arrival: bool
    is_featured: bool
    status: str
    created_at: datetime
    updated_at: datetime
    primary_image_url: Optional[str] = None

    model_config = {"from_attributes": True}


class ProductPublishUpdate(BaseModel):
    status: str = Field(..., pattern="^(draft|published|archived)$")
