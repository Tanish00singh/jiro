from slowapi import Limiter
from slowapi.util import get_remote_address

# Global rate limiter setup with 100 requests per minute default
limiter = Limiter(key_func=get_remote_address, default_limits=["100/minute"])
