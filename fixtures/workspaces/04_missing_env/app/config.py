import os


def service_url():
    return os.environ.get("SERVICE_URL", "")
