def integration(group):
    def mark(method):
        method.integration = group
        return method
    return mark
