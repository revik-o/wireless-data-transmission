class VectorMismatch(Exception):
    pass


def require_same(label, declared, computed):
    if declared != computed:
        raise VectorMismatch(f"{label}: declared {declared!r}, the reference classifier says {computed!r}")
