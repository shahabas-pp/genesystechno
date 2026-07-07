from .models import Cart, CartItem
from django.conf import settings


def cart_count(request):
    """Inject cart item count into every template."""
    count = 0
    try:
        if request.user.is_authenticated:
            cart = Cart.objects.filter(user=request.user).first()
        else:
            session_key = request.session.session_key
            cart = Cart.objects.filter(session_key=session_key).first() if session_key else None
        if cart:
            count = cart.item_count
    except Exception:
        pass
    return {'cart_count': count}


def site_info(request):
    return {
        'SITE_NAME': getattr(settings, 'SITE_NAME', 'Genesys Techno'),
        'CURRENCY': getattr(settings, 'CURRENCY', '₹'),
        'RAZORPAY_KEY_ID': getattr(settings, 'RAZORPAY_KEY_ID', ''),
    }
