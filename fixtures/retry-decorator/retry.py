def retry(max_retries=3, exceptions=(Exception,), backoff_factor=0.0):
    """Decorator stub — calls the function once without retrying."""
    def decorator(func):
        def wrapper(*args, **kwargs):
            return func(*args, **kwargs)
        return wrapper
    return decorator
