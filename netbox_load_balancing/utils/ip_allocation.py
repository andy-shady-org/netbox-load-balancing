def _find_free_ip(virtual_pool):
    """Return (address, assigned_object) for the first free IP, by weight."""
    q = virtual_pool.virtualippoolassignment_related.filter(disabled=False).order_by(
        "weight"
    )
    for item in q:
        obj = item.assigned_object
        if hasattr(obj, "first_available_ip"):  # Prefix
            ip = obj.first_available_ip
        elif hasattr(obj, "get_first_available_ip"):  # IPRange
            ip = obj.get_first_available_ip()
        else:
            continue
        if ip:
            return ip, obj
    return None, None
