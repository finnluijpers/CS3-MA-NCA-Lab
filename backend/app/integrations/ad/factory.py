from app.core.config import Settings
from app.integrations.ad.base import ADProvisioner
from app.integrations.ad.mock import MockADProvisioner
from app.integrations.ad.winrm import WinRMADProvisioner


def build_provisioner(settings: Settings) -> ADProvisioner:
    if settings.ad_mode == "mock":
        return MockADProvisioner()
    if settings.ad_mode == "real":
        return WinRMADProvisioner(settings)
    raise ValueError(f"Unsupported AD_MODE: {settings.ad_mode}")
