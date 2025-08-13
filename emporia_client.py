import os
import time
import logging
from typing import Optional, Tuple
from dotenv import load_dotenv
from pyemvue import PyEmVue
from pyemvue.enums import Scale, Unit

logger = logging.getLogger(__name__)

class EmporiaClient:
    def __init__(self):
        load_dotenv()
        self.username = os.getenv('EMPORIA_USERNAME')
        self.password = os.getenv('EMPORIA_PASSWORD')
        if not self.username or not self.password:
            raise ValueError('EMPORIA_USERNAME et EMPORIA_PASSWORD doivent être définis dans .env')
        self.vue = PyEmVue()
        self._last_login = 0.0
        self._token_ttl = 55 * 60  # relog toutes les ~55 min

    def ensure_login(self):
        now = time.time()
        if now - self._last_login > self._token_ttl:
            logger.debug('Connexion (ou renouvellement) Emporia...')
            self.vue.login(username=self.username, password=self.password)
            self._last_login = now

    def list_devices(self):
        self.ensure_login()
        devices = self.vue.get_devices()
        return devices

    def read_instant_watts(self, gid: int, channel: int = 1) -> Optional[float]:
        """Lit la puissance instantanée en Watts pour un device/channel. Retourne None si indisponible."""
        self.ensure_login()
        try:
            channels = self.vue.get_device_list_usage(devices=None, instant=None, scale=Scale.SECOND.value, unit=Unit.KWH.value)
            # channels est un dict { gid: { channelNum: usageData } }
            device_data = channels.get(str(gid)) or channels.get(gid)
            if not device_data:
                return None
            channel_data = device_data.get(str(channel)) or device_data.get(channel)
            if not channel_data:
                return None
            # usage en kWh sur la période (1s) => W = kWh * 3600
            kwh = channel_data.usage
            if kwh is None:
                return None
            watts = kwh * 3600.0
            return watts
        except Exception as e:
            logger.warning(f"Erreur lecture puissance: {e}")
            return None

    def simple_poll(self, gid: int, channel: int = 1) -> Tuple[Optional[float], float]:
        watts = self.read_instant_watts(gid, channel)
        return watts, time.time()
