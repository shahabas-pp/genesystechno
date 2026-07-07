import json
import razorpay
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from django.db.models import Q, Sum
from django.utils import timezone
from .models import (
    Category, Product, Cart, CartItem, Order, OrderItem,
    Wishlist, Contact, Newsletter, PromoCode, Review
)
from .forms import UserRegisterForm, UserLoginForm, ContactForm, ReviewForm, CheckoutForm


# ──────────────────────── HELPERS ────────────────────────

def get_or_create_cart(request):
    if request.user.is_authenticated:
        cart, _ = Cart.objects.get_or_create(user=request.user)
    else:
        if not request.session.session_key:
            request.session.create()
        cart, _ = Cart.objects.get_or_create(session_key=request.session.session_key)
    return cart


# ──────────────────────── HOME ────────────────────────

def home(request):
    featured_products = Product.objects.filter(is_active=True, is_featured=True)[:5]
    trending = Product.objects.filter(is_active=True).order_by('-created_at')[:8]
    categories = Category.objects.all()[:8]
    sale_products = Product.objects.filter(is_active=True, sale_price__isnull=False)[:4]
    return render(request, 'store/index.html', {
        'featured_products': featured_products,
        'trending': trending,
        'categories': categories,
        'sale_products': sale_products,
    })


# ──────────────────────── SHOP ────────────────────────

def shop(request):
    products = Product.objects.filter(is_active=True)
    categories = Category.objects.all()

    # Filters
    category_slug = request.GET.get('category')
    brand = request.GET.get('brand')
    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')
    sort = request.GET.get('sort', 'newest')
    q = request.GET.get('q', '')

    if category_slug:
        products = products.filter(category__slug=category_slug)
    if brand:
        products = products.filter(brand=brand)
    if min_price:
        products = products.filter(price__gte=min_price)
    if max_price:
        products = products.filter(price__lte=max_price)
    if q:
        products = products.filter(Q(name__icontains=q) | Q(description__icontains=q) | Q(brand__icontains=q))

    if sort == 'price_asc':
        products = products.order_by('price')
    elif sort == 'price_desc':
        products = products.order_by('-price')
    elif sort == 'oldest':
        products = products.order_by('created_at')
    else:
        products = products.order_by('-created_at')

    selected_category = None
    if category_slug:
        selected_category = Category.objects.filter(slug=category_slug).first()

    return render(request, 'store/shop.html', {
        'products': products,
        'categories': categories,
        'selected_category': selected_category,
        'brands': Product.BRAND_CHOICES,
        'current_filters': {
            'category': category_slug,
            'brand': brand,
            'min_price': min_price,
            'max_price': max_price,
            'sort': sort,
            'q': q,
        }
    })


# ──────────────────────── PRODUCT DETAIL ────────────────────────

def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    related = Product.objects.filter(category=product.category, is_active=True).exclude(pk=product.pk)[:4]
    reviews = product.reviews.all()
    review_form = ReviewForm()

    # Wishlist check
    in_wishlist = False
    if request.user.is_authenticated:
        wishlist = Wishlist.objects.filter(user=request.user).first()
        if wishlist and wishlist.products.filter(pk=product.pk).exists():
            in_wishlist = True

    if request.method == 'POST' and request.user.is_authenticated:
        review_form = ReviewForm(request.POST)
        if review_form.is_valid():
            existing = Review.objects.filter(product=product, user=request.user).first()
            if existing:
                messages.warning(request, 'You have already reviewed this product.')
            else:
                rev = review_form.save(commit=False)
                rev.product = product
                rev.user = request.user
                rev.save()
                messages.success(request, 'Review added successfully!')
                return redirect('product_detail', slug=slug)

    return render(request, 'store/product_detail.html', {
        'product': product,
        'related': related,
        'reviews': reviews,
        'review_form': review_form,
        'in_wishlist': in_wishlist,
    })


# ──────────────────────── LIVE SEARCH ────────────────────────

def search_suggestions(request):
    q = request.GET.get('q', '')
    results = []
    if q and len(q) >= 2:
        products = Product.objects.filter(is_active=True, name__icontains=q)[:6]
        for p in products:
            results.append({
                'name': p.name,
                'price': str(p.current_price),
                'url': p.get_absolute_url(),
                'image': p.get_image,
            })
    return JsonResponse({'results': results})


# ──────────────────────── CART ────────────────────────

def cart_view(request):
    cart = get_or_create_cart(request)
    items = cart.cart_items.select_related('product').all()
    return render(request, 'store/cart.html', {'cart': cart, 'items': items})


def add_to_cart(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    cart = get_or_create_cart(request)
    qty = int(request.POST.get('quantity', 1))

    cart_item, created = CartItem.objects.get_or_create(cart=cart, product=product)
    if not created:
        cart_item.quantity += qty
    else:
        cart_item.quantity = qty
    cart_item.save()

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'cart_count': cart.item_count,
            'message': f'"{product.name}" added to cart!',
        })
    messages.success(request, f'"{product.name}" added to cart!')
    return redirect('cart')


def remove_from_cart(request, item_id):
    item = get_object_or_404(CartItem, pk=item_id)
    cart = get_or_create_cart(request)
    if item.cart == cart:
        item.delete()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'success': True, 'cart_total': str(cart.total), 'cart_count': cart.item_count})
    return redirect('cart')


def update_cart(request, item_id):
    item = get_object_or_404(CartItem, pk=item_id)
    cart = get_or_create_cart(request)
    qty = int(request.POST.get('quantity', 1))
    if item.cart == cart:
        if qty > 0:
            item.quantity = qty
            item.save()
        else:
            item.delete()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'line_total': str(item.line_total) if qty > 0 else '0',
            'cart_total': str(cart.total),
            'cart_count': cart.item_count,
        })
    return redirect('cart')


def apply_promo(request):
    code = request.POST.get('promo_code', '').strip().upper()
    response = {'success': False, 'message': 'Invalid promo code.', 'discount': 0, 'discount_percent': 0}
    if code:
        from django.utils import timezone
        promo = PromoCode.objects.filter(code=code, is_active=True).first()
        if promo:
            if promo.valid_until and promo.valid_until < timezone.now().date():
                response['message'] = 'This promo code has expired.'
            elif promo.uses >= promo.max_uses:
                response['message'] = 'This promo code has reached its usage limit.'
            else:
                cart = get_or_create_cart(request)
                if cart.total < promo.min_order_amount:
                    response['message'] = f'Minimum order amount ₹{promo.min_order_amount} required.'
                else:
                    discount = (cart.total * promo.discount_percent) / 100
                    request.session['promo_code'] = code
                    request.session['promo_discount'] = float(discount)
                    response = {
                        'success': True,
                        'message': f'{promo.discount_percent}% discount applied!',
                        'discount': float(discount),
                        'discount_percent': promo.discount_percent,
                    }
    return JsonResponse(response)


# ──────────────────────── WISHLIST ────────────────────────

@login_required
def toggle_wishlist(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    wishlist, _ = Wishlist.objects.get_or_create(user=request.user)
    if wishlist.products.filter(pk=product.pk).exists():
        wishlist.products.remove(product)
        in_wishlist = False
    else:
        wishlist.products.add(product)
        in_wishlist = True
    return JsonResponse({'success': True, 'in_wishlist': in_wishlist})


@login_required
def wishlist_view(request):
    wishlist, _ = Wishlist.objects.get_or_create(user=request.user)
    return render(request, 'store/wishlist.html', {'wishlist': wishlist})


# ──────────────────────── CHECKOUT ────────────────────────

@login_required
def checkout(request):
    cart = get_or_create_cart(request)
    items = cart.cart_items.select_related('product').all()

    if not items:
        messages.warning(request, 'Your cart is empty.')
        return redirect('cart')

    promo_code = request.session.get('promo_code', '')
    promo_discount = request.session.get('promo_discount', 0)
    shipping = 0 if cart.total >= 999 else 99
    total = float(cart.total) - promo_discount + shipping

    form = CheckoutForm(initial={
        'email': request.user.email,
        'full_name': request.user.get_full_name(),
    })

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            # Create Razorpay order
            client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
            amount_paise = int(total * 100)  # Razorpay needs paise

            razorpay_order = client.order.create({
                'amount': amount_paise,
                'currency': 'INR',
                'payment_capture': 1,
            })

            # Save order to DB (payment_done=False until confirmed)
            order = form.save(commit=False)
            order.user = request.user
            order.subtotal = cart.total
            order.shipping = shipping
            order.discount = promo_discount
            order.total = total
            order.promo_code = promo_code
            order.razorpay_order_id = razorpay_order['id']
            order.save()

            # Save order items
            for item in items:
                OrderItem.objects.create(
                    order=order,
                    product=item.product,
                    product_name=item.product.name,
                    product_image=item.product.get_image,
                    price=item.product.current_price,
                    quantity=item.quantity,
                )

            return render(request, 'store/payment.html', {
                'order': order,
                'items': items,
                'razorpay_key': settings.RAZORPAY_KEY_ID,
                'razorpay_order_id': razorpay_order['id'],
                'amount': amount_paise,
                'total': total,
            })

    return render(request, 'store/checkout.html', {
        'cart': cart,
        'items': items,
        'form': form,
        'promo_code': promo_code,
        'promo_discount': promo_discount,
        'shipping': shipping,
        'total': total,
    })


# ──────────────────────── PAYMENT VERIFY ────────────────────────

@csrf_exempt
def payment_verify(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            razorpay_payment_id = data.get('razorpay_payment_id')
            razorpay_order_id = data.get('razorpay_order_id')
            razorpay_signature = data.get('razorpay_signature')

            client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))

            # Verify signature
            params = {
                'razorpay_order_id': razorpay_order_id,
                'razorpay_payment_id': razorpay_payment_id,
                'razorpay_signature': razorpay_signature,
            }
            client.utility.verify_payment_signature(params)

            # Update order
            order = Order.objects.get(razorpay_order_id=razorpay_order_id)
            order.razorpay_payment_id = razorpay_payment_id
            order.razorpay_signature = razorpay_signature
            order.payment_done = True
            order.status = 'processing'
            order.save()

            # Reduce stock
            for item in order.items.all():
                if item.product:
                    item.product.stock = max(0, item.product.stock - item.quantity)
                    item.product.save()

            # Clear cart
            cart = Cart.objects.filter(user=order.user).first()
            if cart:
                cart.cart_items.all().delete()

            # Clear session promo
            request.session.pop('promo_code', None)
            request.session.pop('promo_discount', None)

            return JsonResponse({'success': True, 'order_number': order.order_number})

        except razorpay.errors.SignatureVerificationError:
            return JsonResponse({'success': False, 'error': 'Payment verification failed.'}, status=400)
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=500)

    return JsonResponse({'error': 'Invalid request'}, status=400)


def payment_success(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    return render(request, 'store/payment_success.html', {'order': order})


def payment_failed(request):
    return render(request, 'store/payment_failed.html')


# ──────────────────────── CONTACT ────────────────────────

def contact(request):
    form = ContactForm()
    faqs = [
        ('How long does delivery take?', 'Standard delivery takes 3–7 business days. Express delivery 1–2 days.'),
        ('What is your return policy?', 'We offer a 30-day hassle-free return on all products in original condition.'),
        ('Are products genuine?', 'Yes, all products are 100% genuine with manufacturer warranty.'),
        ('How do I track my order?', 'Login to your account and visit the "My Orders" section to track in real-time.'),
        ('Which payment methods do you accept?', 'We accept UPI, credit/debit cards, net banking, wallets, and EMI via Razorpay.'),
        ('Do you offer warranty?', 'All products come with 1-year manufacturer warranty. We handle claims within 48 hours.'),
    ]
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({'success': True, 'message': 'Message sent successfully!'})
            messages.success(request, 'Your message has been sent! We\'ll get back to you soon.')
            return redirect('contact')
    return render(request, 'store/contact.html', {'form': form, 'faqs': faqs})


# ──────────────────────── NEWSLETTER ────────────────────────

def newsletter_subscribe(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        if email:
            obj, created = Newsletter.objects.get_or_create(email=email)
            if created:
                return JsonResponse({'success': True, 'message': 'Subscribed! Check your inbox for 20% off.'})
            return JsonResponse({'success': False, 'message': 'You\'re already subscribed!'})
    return JsonResponse({'success': False, 'message': 'Invalid request.'})


# ──────────────────────── AUTH ────────────────────────

def register_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    form = UserRegisterForm()
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Welcome to Genesys Techno, {user.first_name}!')
            return redirect('home')
    return render(request, 'store/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    form = UserLoginForm(request)
    if request.method == 'POST':
        form = UserLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)

            # Merge session cart with user cart
            session_key = request.session.session_key
            if session_key:
                session_cart = Cart.objects.filter(session_key=session_key).first()
                if session_cart:
                    user_cart, _ = Cart.objects.get_or_create(user=user)
                    for s_item in session_cart.cart_items.all():
                        u_item, created = CartItem.objects.get_or_create(cart=user_cart, product=s_item.product)
                        if not created:
                            u_item.quantity += s_item.quantity
                            u_item.save()
                    session_cart.delete()

            messages.success(request, f'Welcome back, {user.first_name or user.username}!')
            return redirect(request.GET.get('next', 'home'))
    return render(request, 'store/login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('home')


# ──────────────────────── USER DASHBOARD ────────────────────────

@login_required
def dashboard(request):
    orders = Order.objects.filter(user=request.user)
    total_orders = orders.count()
    total_spent = orders.filter(payment_done=True).aggregate(total=Sum('total'))['total'] or 0
    wishlist_count = 0
    try:
        wishlist = Wishlist.objects.get(user=request.user)
        wishlist_count = wishlist.products.count()
    except Wishlist.DoesNotExist:
        pass
    recent_orders = orders[:5]

    return render(request, 'store/dashboard.html', {
        'total_orders': total_orders,
        'total_spent': total_spent,
        'wishlist_count': wishlist_count,
        'recent_orders': recent_orders,
    })


@login_required
def order_list(request):
    orders = Order.objects.filter(user=request.user)
    return render(request, 'store/orders.html', {'orders': orders})


@login_required
def order_detail(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    statuses = ['pending', 'processing', 'shipped', 'delivered']
    status_idx = statuses.index(order.status) if order.status in statuses else 0
    timeline = [
        (True, 'Order Placed', order.created_at.strftime('%b %d, %Y')),
        (order.payment_done, 'Payment Confirmed', f'₹{order.total} via Razorpay' if order.payment_done else 'Awaiting payment'),
        (status_idx >= 1, 'Processing', 'Your order is being prepared'),
        (status_idx >= 2, 'Shipped', 'On the way to you'),
        (status_idx >= 3, 'Delivered', 'Successfully delivered'),
    ]
    return render(request, 'store/order_detail.html', {'order': order, 'timeline': timeline})


@login_required
def profile_update(request):
    if request.method == 'POST':
        user = request.user
        user.first_name = request.POST.get('first_name', user.first_name)
        user.last_name = request.POST.get('last_name', user.last_name)
        user.email = request.POST.get('email', user.email)
        user.save()
        messages.success(request, 'Profile updated successfully!')
        return redirect('dashboard')
    return redirect('dashboard')
