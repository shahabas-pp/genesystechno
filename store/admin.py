from django.contrib import admin
from django.utils.html import format_html
from django.db.models import Sum
from .models import (
    Category, Product, ProductImage, Review, Order, OrderItem,
    Cart, CartItem, Wishlist, Contact, Newsletter, PromoCode
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'icon', 'product_count']
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ['name']

    def product_count(self, obj):
        return obj.products.count()
    product_count.short_description = 'Products'


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 2


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'brand', 'price', 'sale_price', 'stock', 'is_active', 'is_featured', 'preview_image']
    list_filter = ['category', 'brand', 'is_active', 'is_featured']
    search_fields = ['name', 'description']
    prepopulated_fields = {'slug': ('name',)}
    list_editable = ['is_active', 'is_featured', 'stock', 'price']
    readonly_fields = ['discount_percent']

    fieldsets = (
        ('Basic Info', {'fields': ('name', 'slug', 'category', 'brand', 'short_description', 'description')}),
        ('Pricing', {'fields': ('price', 'sale_price', 'discount_percent')}),
        ('Media', {'fields': ('image', 'image_url')}),
        ('Inventory', {'fields': ('stock', 'is_active', 'is_featured')}),
    )

    def preview_image(self, obj):
        url = obj.get_image
        if url:
            return format_html('<img src="{}" style="width:50px;height:50px;object-fit:cover;border-radius:6px;">', url)
        return '—'
    preview_image.short_description = 'Image'

    def discount_percent(self, obj):
        return f'{obj.discount_percent}%'
    discount_percent.short_description = 'Discount'


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['product', 'user', 'rating', 'created_at']
    list_filter = ['rating']
    search_fields = ['product__name', 'user__username']


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ['product_name', 'product_image', 'price', 'quantity', 'line_total']
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['order_number', 'user', 'full_name', 'total', 'status', 'payment_done', 'created_at']
    list_filter = ['status', 'payment_done', 'created_at']
    search_fields = ['order_number', 'user__username', 'full_name', 'email']
    readonly_fields = ['order_number', 'razorpay_order_id', 'razorpay_payment_id', 'razorpay_signature', 'created_at']
    list_editable = ['status']
    inlines = [OrderItemInline]

    fieldsets = (
        ('Order Info', {'fields': ('order_number', 'user', 'status', 'payment_done')}),
        ('Customer', {'fields': ('full_name', 'email', 'phone')}),
        ('Shipping Address', {'fields': ('address_line1', 'address_line2', 'city', 'state', 'pincode')}),
        ('Financials', {'fields': ('subtotal', 'shipping', 'discount', 'total', 'promo_code')}),
        ('Razorpay', {'fields': ('razorpay_order_id', 'razorpay_payment_id', 'razorpay_signature')}),
        ('Timestamps', {'fields': ('created_at',)}),
    )


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ['name', 'email', 'subject', 'is_read', 'created_at']
    list_filter = ['is_read']
    search_fields = ['name', 'email', 'subject']
    list_editable = ['is_read']
    readonly_fields = ['name', 'email', 'phone', 'subject', 'message', 'created_at']


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    list_display = ['email', 'subscribed_at', 'is_active']
    list_filter = ['is_active']
    search_fields = ['email']


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ['code', 'discount_percent', 'is_active', 'min_order_amount', 'uses', 'max_uses', 'valid_until']
    list_editable = ['is_active', 'discount_percent']


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ['user', 'product_count', 'created_at']

    def product_count(self, obj):
        return obj.products.count()
    product_count.short_description = 'Items'
